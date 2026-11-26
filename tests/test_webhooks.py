import uuid
from datetime import datetime
from backend.models.invoice import Invoice
from backend.models.payment import Payment
from backend.models.webhook import WebhookEvent
from backend.models.audit import AuditLog

def test_webhook_success(client, auth_headers, db):
    """
    Test webhook success:
    1. Create an invoice (PENDING) and an initiated payment (INITIATED).
    2. Dispatch SUCCESS webhook event for the payment.
    3. Verify HTTP 200 response with status 'processed'.
    4. Verify payment status transitioned to SUCCESS and invoice status to PAID.
    5. Verify WebhookEvent recorded in database with processing_status 'PROCESSED'.
    """
    invoice_id = str(uuid.uuid4())
    payment_id = str(uuid.uuid4())
    event_id = f"evt_success_{uuid.uuid4().hex[:8]}"

    inv = Invoice(
        id=invoice_id,
        patient_id="PAT-TEST-SUCCESS",
        patient_name="Clark Kent",
        service_description="General Consultation",
        amount=350.00,
        status="PENDING"
    )
    pay = Payment(
        id=payment_id,
        invoice_id=invoice_id,
        amount=350.00,
        status="INITIATED",
        provider="stripe",
        external_reference_id=f"tx_succ_{uuid.uuid4().hex[:8]}"
    )
    db.add_all([inv, pay])
    db.commit()

    wh_payload = {
        "event_id": event_id,
        "payment_id": payment_id,
        "status": "SUCCESS"
    }
    res = client.post("/webhook/payment", json=wh_payload, headers=auth_headers)
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "processed"
    assert data["event_id"] == event_id
    assert data["payment_id"] == payment_id
    assert data["invoice_id"] == invoice_id
    assert data["invoice_status"] == "PAID"
    assert "Webhook processed successfully" in data["message"]

    # Verify database state
    db.expire_all()
    updated_pay = db.query(Payment).filter(Payment.id == payment_id).first()
    assert updated_pay.status == "SUCCESS"

    updated_inv = db.query(Invoice).filter(Invoice.id == invoice_id).first()
    assert updated_inv.status == "PAID"

    wh_event = db.query(WebhookEvent).filter(WebhookEvent.event_id == event_id).first()
    assert wh_event is not None
    assert wh_event.processing_status == "PROCESSED"
    assert wh_event.payment_id == payment_id

    # Verify audit log recorded WEBHOOK_PROCESSED
    audit = db.query(AuditLog).filter(
        AuditLog.entity_id == event_id,
        AuditLog.event_type == "WEBHOOK_PROCESSED"
    ).first()
    assert audit is not None


def test_webhook_idempotency_duplicate_ignored(client, auth_headers, db):
    """
    Test duplicate event_id (DUPLICATE_IGNORED):
    1. First event processes and transitions payment to SUCCESS.
    2. Second event with identical event_id is safely ignored (DUPLICATE_IGNORED).
    3. Payment remains SUCCESS and duplicate is logged in AuditLog as WEBHOOK_DUPLICATE_IGNORED.
    """
    invoice_id = str(uuid.uuid4())
    payment_id = str(uuid.uuid4())
    event_id = f"evt_idem_{uuid.uuid4().hex[:8]}"

    inv = Invoice(
        id=invoice_id,
        patient_id="PAT-TEST-IDEM",
        patient_name="Diana Prince",
        service_description="Cardiology Checkup",
        amount=500.00,
        status="PENDING"
    )
    pay = Payment(
        id=payment_id,
        invoice_id=invoice_id,
        amount=500.00,
        status="INITIATED",
        provider="razorpay",
        external_reference_id=f"tx_idem_{uuid.uuid4().hex[:8]}"
    )
    db.add_all([inv, pay])
    db.commit()

    wh_payload = {
        "event_id": event_id,
        "payment_id": payment_id,
        "status": "SUCCESS"
    }

    # First event
    wh_res_1 = client.post("/webhook/payment", json=wh_payload, headers=auth_headers)
    assert wh_res_1.status_code == 200
    assert wh_res_1.json()["status"] == "processed"

    # Second event (identical event_id)
    wh_res_2 = client.post("/webhook/payment", json=wh_payload, headers=auth_headers)
    assert wh_res_2.status_code == 200
    res_2_data = wh_res_2.json()
    assert res_2_data["status"] == "ignored"
    assert f"Duplicate event_id '{event_id}' ignored for idempotency." in res_2_data["message"]

    # Verify payment detail reflects original webhook event and status is SUCCESS
    detail_res = client.get(f"/payments/{payment_id}", headers=auth_headers)
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert detail["status"] == "SUCCESS"
    assert "PROCESSED" in detail["webhook_event_statuses"]

    # Verify audit log contains WEBHOOK_DUPLICATE_IGNORED
    db.expire_all()
    dup_audit = db.query(AuditLog).filter(
        AuditLog.entity_id == event_id,
        AuditLog.event_type == "WEBHOOK_DUPLICATE_IGNORED"
    ).first()
    assert dup_audit is not None


def test_webhook_delayed_failed_after_success_ignored(client, auth_headers, db):
    """
    Test delayed FAILED after SUCCESS (DELAYED_IGNORED):
    1. Payment is already in SUCCESS status (via prior webhook or process).
    2. An out-of-order/delayed FAILED webhook arrives.
    3. The service must ignore the delayed FAILED event to preserve SUCCESS status.
    4. WebhookEvent record has processing_status 'DELAYED_IGNORED'.
    5. Payment status remains SUCCESS and Invoice status remains PAID.
    """
    invoice_id = str(uuid.uuid4())
    payment_id = str(uuid.uuid4())
    event_id_success = f"evt_succ_{uuid.uuid4().hex[:8]}"
    event_id_delayed = f"evt_delayed_{uuid.uuid4().hex[:8]}"

    inv = Invoice(
        id=invoice_id,
        patient_id="PAT-TEST-DELAYED",
        patient_name="Bruce Wayne",
        service_description="Neurology Diagnostics",
        amount=1200.00,
        status="PENDING"
    )
    pay = Payment(
        id=payment_id,
        invoice_id=invoice_id,
        amount=1200.00,
        status="INITIATED",
        provider="stripe",
        external_reference_id=f"tx_delayed_{uuid.uuid4().hex[:8]}"
    )
    db.add_all([inv, pay])
    db.commit()

    # Step 1: Send SUCCESS webhook
    wh_succ_payload = {
        "event_id": event_id_success,
        "payment_id": payment_id,
        "status": "SUCCESS"
    }
    res_succ = client.post("/webhook/payment", json=wh_succ_payload, headers=auth_headers)
    assert res_succ.status_code == 200
    assert res_succ.json()["status"] == "processed"

    # Step 2: Send delayed FAILED webhook for the same payment
    wh_delayed_payload = {
        "event_id": event_id_delayed,
        "payment_id": payment_id,
        "status": "FAILED",
        "failure_reason": "Delayed bank network timeout"
    }
    res_delayed = client.post("/webhook/payment", json=wh_delayed_payload, headers=auth_headers)
    assert res_delayed.status_code == 200
    data = res_delayed.json()
    assert data["status"] == "delayed_ignored"
    assert data["event_id"] == event_id_delayed
    assert data["payment_id"] == payment_id
    assert "Out-of-order FAILED event ignored" in data["message"]

    # Step 3: Verify in database that payment status was preserved as SUCCESS
    db.expire_all()
    preserved_pay = db.query(Payment).filter(Payment.id == payment_id).first()
    assert preserved_pay.status == "SUCCESS"

    preserved_inv = db.query(Invoice).filter(Invoice.id == invoice_id).first()
    assert preserved_inv.status == "PAID"

    delayed_wh_event = db.query(WebhookEvent).filter(WebhookEvent.event_id == event_id_delayed).first()
    assert delayed_wh_event is not None
    assert delayed_wh_event.processing_status == "DELAYED_IGNORED"

    # Step 4: Verify payment detail API endpoint reflects DELAYED_IGNORED in webhook_event_statuses
    detail_res = client.get(f"/payments/{payment_id}", headers=auth_headers)
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert detail["status"] == "SUCCESS"
    assert "PROCESSED" in detail["webhook_event_statuses"]
    assert "DELAYED_IGNORED" in detail["webhook_event_statuses"]

    # Step 5: Verify audit log entry
    audit = db.query(AuditLog).filter(
        AuditLog.entity_id == event_id_delayed,
        AuditLog.event_type == "WEBHOOK_DELAYED_IGNORED"
    ).first()
    assert audit is not None


def test_webhook_unknown_payment_id_not_found(client, auth_headers, db):
    """
    Test unknown payment_id (PAYMENT_NOT_FOUND):
    1. Send webhook referencing a non-existent payment_id.
    2. Endpoint handles it gracefully (HTTP 200, status 'payment_not_found') without server crash.
    3. WebhookEvent record is saved with processing_status 'PAYMENT_NOT_FOUND'.
    4. AuditLog records WEBHOOK_UNKNOWN_PAYMENT event.
    """
    fake_payment_id = str(uuid.uuid4())
    event_id = f"evt_unknown_{uuid.uuid4().hex[:8]}"

    wh_payload = {
        "event_id": event_id,
        "payment_id": fake_payment_id,
        "status": "SUCCESS"
    }

    res = client.post("/webhook/payment", json=wh_payload, headers=auth_headers)
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "payment_not_found"
    assert data["event_id"] == event_id
    assert data["payment_id"] == fake_payment_id
    assert f"Payment ID '{fake_payment_id}' does not exist" in data["message"]

    # Verify WebhookEvent recorded in DB with PAYMENT_NOT_FOUND
    db.expire_all()
    wh_event = db.query(WebhookEvent).filter(WebhookEvent.event_id == event_id).first()
    assert wh_event is not None
    assert wh_event.processing_status == "PAYMENT_NOT_FOUND"
    assert wh_event.payment_id == fake_payment_id

    # Verify audit log entry
    audit = db.query(AuditLog).filter(
        AuditLog.entity_id == event_id,
        AuditLog.event_type == "WEBHOOK_UNKNOWN_PAYMENT"
    ).first()
    assert audit is not None
