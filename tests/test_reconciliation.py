import uuid
from backend.models.invoice import Invoice
from backend.models.payment import Payment
from backend.models.audit import AuditLog

def test_reconciliation_rule_1_paid_without_success_payment(client, auth_headers, db):
    """
    Test Rule 1: PAID_WITHOUT_SUCCESS_PAYMENT (HIGH severity)
    An invoice is marked PAID, but no SUCCESS gateway payment record exists.
    """
    invoice_id = str(uuid.uuid4())
    inv = Invoice(
        id=invoice_id,
        patient_id="PAT-REC-R1",
        patient_name="Barry Allen",
        service_description="Orthopedic Consultation",
        amount=600.00,
        status="PAID"
    )
    db.add(inv)
    db.commit()

    res = client.get("/reconcile", headers=auth_headers)
    assert res.status_code == 200
    report = res.json()

    assert report["total_invoices_scanned"] == 1
    assert report["total_payments_scanned"] == 0
    assert report["clean_invoices"] == 0
    assert report["total_mismatches_found"] == 1
    assert report["mismatches_by_type"]["PAID_WITHOUT_SUCCESS_PAYMENT"] == 1

    mismatch = report["mismatches"][0]
    assert mismatch["mismatch_type"] == "PAID_WITHOUT_SUCCESS_PAYMENT"
    assert mismatch["severity"] == "HIGH"
    assert mismatch["invoice_id"] == invoice_id
    assert mismatch["patient_id"] == "PAT-REC-R1"
    assert mismatch["invoice_status"] == "PAID"
    assert "no gateway SUCCESS payment record exists" in mismatch["description"]

    # Verify audit log entry
    db.expire_all()
    audit = db.query(AuditLog).filter(AuditLog.event_type == "RECONCILIATION_EXECUTION").first()
    assert audit is not None


def test_reconciliation_rule_2_success_payment_invoice_pending(client, auth_headers, db):
    """
    Test Rule 2: SUCCESS_PAYMENT_INVOICE_PENDING (HIGH severity)
    A gateway payment succeeded, but the invoice status is still PENDING.
    """
    invoice_id = str(uuid.uuid4())
    payment_id = str(uuid.uuid4())
    ext_ref = f"tx_rec_r2_{uuid.uuid4().hex[:8]}"

    inv = Invoice(
        id=invoice_id,
        patient_id="PAT-REC-R2",
        patient_name="Hal Jordan",
        service_description="Ophthalmology Exam",
        amount=450.00,
        status="PENDING"
    )
    pay = Payment(
        id=payment_id,
        invoice_id=invoice_id,
        amount=450.00,
        status="SUCCESS",
        provider="stripe",
        external_reference_id=ext_ref
    )
    db.add_all([inv, pay])
    db.commit()

    res = client.get("/reconcile", headers=auth_headers)
    assert res.status_code == 200
    report = res.json()

    assert report["total_invoices_scanned"] == 1
    assert report["total_payments_scanned"] == 1
    assert report["clean_invoices"] == 0
    assert report["total_mismatches_found"] == 1
    assert report["mismatches_by_type"]["SUCCESS_PAYMENT_INVOICE_PENDING"] == 1

    mismatch = report["mismatches"][0]
    assert mismatch["mismatch_type"] == "SUCCESS_PAYMENT_INVOICE_PENDING"
    assert mismatch["severity"] == "HIGH"
    assert mismatch["invoice_id"] == invoice_id
    assert mismatch["patient_id"] == "PAT-REC-R2"
    assert mismatch["invoice_status"] == "PENDING"
    assert ext_ref in mismatch["description"]
    assert payment_id in mismatch["details"]["successful_payment_ids"]


def test_reconciliation_rule_3_multiple_success_payments(client, auth_headers, db):
    """
    Test Rule 3: MULTIPLE_SUCCESS_PAYMENTS (CRITICAL severity)
    Multiple SUCCESS payments exist for a single invoice (Double Charge / Overpayment).
    """
    invoice_id = str(uuid.uuid4())
    pay1_id = str(uuid.uuid4())
    pay2_id = str(uuid.uuid4())

    inv = Invoice(
        id=invoice_id,
        patient_id="PAT-REC-R3",
        patient_name="Oliver Queen",
        service_description="Physical Therapy Session",
        amount=300.00,
        status="PAID"
    )
    pay1 = Payment(
        id=pay1_id,
        invoice_id=invoice_id,
        amount=300.00,
        status="SUCCESS",
        provider="stripe",
        external_reference_id=f"tx_rec_r3_1_{uuid.uuid4().hex[:8]}"
    )
    pay2 = Payment(
        id=pay2_id,
        invoice_id=invoice_id,
        amount=300.00,
        status="SUCCESS",
        provider="razorpay",
        external_reference_id=f"tx_rec_r3_2_{uuid.uuid4().hex[:8]}"
    )
    db.add_all([inv, pay1, pay2])
    db.commit()

    res = client.get("/reconcile", headers=auth_headers)
    assert res.status_code == 200
    report = res.json()

    assert report["total_invoices_scanned"] == 1
    assert report["total_payments_scanned"] == 2
    assert report["clean_invoices"] == 0
    assert report["total_mismatches_found"] == 1
    assert report["mismatches_by_type"]["MULTIPLE_SUCCESS_PAYMENTS"] == 1

    mismatch = report["mismatches"][0]
    assert mismatch["mismatch_type"] == "MULTIPLE_SUCCESS_PAYMENTS"
    assert mismatch["severity"] == "CRITICAL"
    assert mismatch["invoice_id"] == invoice_id
    assert mismatch["patient_id"] == "PAT-REC-R3"
    assert mismatch["details"]["total_paid"] == 600.00
    assert mismatch["details"]["overpayment"] == 300.00
    assert set(mismatch["details"]["payment_ids"]) == {pay1_id, pay2_id}


def test_reconciliation_rule_4_unretried_failed_payment(client, auth_headers, db):
    """
    Test Rule 4: UNRETRIED_FAILED_PAYMENT (MEDIUM severity)
    An invoice in PENDING/FAILED status has failed payment attempts with no subsequent successful payment.
    """
    invoice_id = str(uuid.uuid4())
    pay_failed_id = str(uuid.uuid4())

    inv = Invoice(
        id=invoice_id,
        patient_id="PAT-REC-R4",
        patient_name="Arthur Curry",
        service_description="Dermatology Treatment",
        amount=250.00,
        status="FAILED"
    )
    pay_failed = Payment(
        id=pay_failed_id,
        invoice_id=invoice_id,
        amount=250.00,
        status="FAILED",
        provider="stripe",
        external_reference_id=f"tx_rec_r4_{uuid.uuid4().hex[:8]}",
        failure_reason="Insufficient funds"
    )
    db.add_all([inv, pay_failed])
    db.commit()

    res = client.get("/reconcile", headers=auth_headers)
    assert res.status_code == 200
    report = res.json()

    assert report["total_invoices_scanned"] == 1
    assert report["total_payments_scanned"] == 1
    assert report["clean_invoices"] == 0
    assert report["total_mismatches_found"] == 1
    assert report["mismatches_by_type"]["UNRETRIED_FAILED_PAYMENT"] == 1

    mismatch = report["mismatches"][0]
    assert mismatch["mismatch_type"] == "UNRETRIED_FAILED_PAYMENT"
    assert mismatch["severity"] == "MEDIUM"
    assert mismatch["invoice_id"] == invoice_id
    assert mismatch["patient_id"] == "PAT-REC-R4"
    assert pay_failed_id in mismatch["details"]["failed_payment_ids"]


def test_reconciliation_rule_5_amount_discrepancy(client, auth_headers, db):
    """
    Test Rule 5: AMOUNT_DISCREPANCY (MEDIUM severity)
    Exactly one SUCCESS payment exists, but the payment amount does not match the invoice target amount.
    """
    invoice_id = str(uuid.uuid4())
    pay_id = str(uuid.uuid4())

    inv = Invoice(
        id=invoice_id,
        patient_id="PAT-REC-R5",
        patient_name="Victor Stone",
        service_description="Prosthetics Adjustment",
        amount=1000.00,
        status="PAID"
    )
    # Payment is for 850.00 instead of 1000.00 (underpayment / partial payment)
    pay = Payment(
        id=pay_id,
        invoice_id=invoice_id,
        amount=850.00,
        status="SUCCESS",
        provider="stripe",
        external_reference_id=f"tx_rec_r5_{uuid.uuid4().hex[:8]}"
    )
    db.add_all([inv, pay])
    db.commit()

    res = client.get("/reconcile", headers=auth_headers)
    assert res.status_code == 200
    report = res.json()

    assert report["total_invoices_scanned"] == 1
    assert report["total_payments_scanned"] == 1
    assert report["clean_invoices"] == 0
    assert report["total_mismatches_found"] == 1
    assert report["mismatches_by_type"]["AMOUNT_DISCREPANCY"] == 1

    mismatch = report["mismatches"][0]
    assert mismatch["mismatch_type"] == "AMOUNT_DISCREPANCY"
    assert mismatch["severity"] == "MEDIUM"
    assert mismatch["invoice_id"] == invoice_id
    assert mismatch["patient_id"] == "PAT-REC-R5"
    assert mismatch["details"]["payment_amount"] == 850.00
    assert round(mismatch["details"]["difference"], 2) == -150.00


def test_reconciliation_clean_data_zero_mismatches(client, auth_headers, db):
    """
    Test clean-data scenario with zero mismatches:
    Invoices each have exactly one matching SUCCESS payment with the identical amount,
    and their status is marked PAID. The reconciliation report must show 0 mismatches.
    """
    inv1_id = str(uuid.uuid4())
    pay1_id = str(uuid.uuid4())
    inv2_id = str(uuid.uuid4())
    pay2_id = str(uuid.uuid4())

    inv1 = Invoice(
        id=inv1_id,
        patient_id="PAT-CLEAN-1",
        patient_name="Kara Zor-El",
        service_description="Annual Health Screening",
        amount=400.00,
        status="PAID"
    )
    pay1 = Payment(
        id=pay1_id,
        invoice_id=inv1_id,
        amount=400.00,
        status="SUCCESS",
        provider="stripe",
        external_reference_id=f"tx_clean_1_{uuid.uuid4().hex[:8]}"
    )

    inv2 = Invoice(
        id=inv2_id,
        patient_id="PAT-CLEAN-2",
        patient_name="J'onn J'onzz",
        service_description="Laboratory Blood Panel",
        amount=150.00,
        status="PAID"
    )
    pay2 = Payment(
        id=pay2_id,
        invoice_id=inv2_id,
        amount=150.00,
        status="SUCCESS",
        provider="razorpay",
        external_reference_id=f"tx_clean_2_{uuid.uuid4().hex[:8]}"
    )

    db.add_all([inv1, pay1, inv2, pay2])
    db.commit()

    res = client.get("/reconcile", headers=auth_headers)
    assert res.status_code == 200
    report = res.json()

    assert report["total_invoices_scanned"] == 2
    assert report["total_payments_scanned"] == 2
    assert report["clean_invoices"] == 2
    assert report["total_mismatches_found"] == 0
    assert len(report["mismatches"]) == 0

    for mismatch_type, count in report["mismatches_by_type"].items():
        assert count == 0, f"Expected 0 for {mismatch_type}, got {count}"
