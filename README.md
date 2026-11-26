<div align="center">

# 🩺 PulsePay — Healthcare Billing, Payments & Reconciliation Engine

### *Healthcare Billing, Payments & Reconciliation Simulation Engine*

[![Live Streamlit App](https://img.shields.io/badge/🌐_Live_App-Streamlit_Cloud-00d2ff?style=for-the-badge&logo=streamlit&logoColor=white)](https://pulsepay-healthcare-reconciliation-fpyr9vynfto549zh8mwwhf.streamlit.app/)
[![Render Backend](https://img.shields.io/badge/⚡_Backend_API-Render-46E3B7?style=for-the-badge&logo=render&logoColor=white)](https://pulsepay-backend-po8g.onrender.com)
[![Swagger API Docs](https://img.shields.io/badge/📖_API_Docs-Swagger_UI-85EA2D?style=for-the-badge&logo=swagger&logoColor=black)](https://pulsepay-backend-po8g.onrender.com/docs)
[![Python 3.13](https://img.shields.io/badge/Python-3.13-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![PostgreSQL](https://img.shields.io/badge/Database-PostgreSQL-336791?style=for-the-badge&logo=postgresql&logoColor=white)](https://neon.tech/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge)](LICENSE)

<br>

| Service | Environment | Live URL |
| :--- | :--- | :--- |
| **🖥️ Executive Console** | Streamlit Cloud | [**Launch Live Dashboard**](https://pulsepay-healthcare-reconciliation-fpyr9vynfto549zh8mwwhf.streamlit.app/) |
| **💻 Web App (Operator UI)** | Next.js (Local: `web/`) | [`./web`](./web) |
| **⚡ REST API Service** | Render | [**https://pulsepay-backend-po8g.onrender.com**](https://pulsepay-backend-po8g.onrender.com) |
| **📑 Interactive API Docs** | Swagger / OpenAPI | [**https://pulsepay-backend-po8g.onrender.com/docs**](https://pulsepay-backend-po8g.onrender.com/docs) |
| **📚 Alternate API Specs** | ReDoc | [**https://pulsepay-backend-po8g.onrender.com/redoc**](https://pulsepay-backend-po8g.onrender.com/redoc) |

---

</div>

## 📌 Project Overview

**PulsePay** is a simulated healthcare billing, payment, and financial reconciliation system. It models the monetary flow between hospital invoices and payment gateway events to demonstrate common failure modes—such as network timeouts, duplicate webhook deliveries, and out-of-order notifications—along with automated reconciliation logic to detect and resolve discrepancies.

The simulation illustrates:
- Invoice creation and status tracking (`PENDING`, `PAID`, `FAILED`)
- Payment processing via simulated gateways (Razorpay and Stripe mock providers)
- Webhook ingestion handling idempotency and out-of-order events
- Rule-based reconciliation scans to flag billing vs. payment mismatches

---

## ✨ Key Features

- 💳 **Healthcare Billing Simulation:** Invoice creation, status tracking (`PENDING`, `PAID`, `FAILED`), and patient billing records.
- 🔄 **Payment Gateway Simulation:** Simulated payment processor (Razorpay and Stripe mock modes) with configurable failure simulation and retry mechanics.
- 🛡️ **Webhook Ingestion Engine:**
  - **Idempotency Checking:** Indexed `event_id` tracking prevents duplicate event re-processing (`DUPLICATE_IGNORED`).
  - **Out-of-Order & Delayed Event Guard:** Discards delayed `FAILED` webhooks for already `SUCCESS` payments to prevent status corruption (`DELAYED_IGNORED`).
  - **Unknown Payment ID Handling:** Graceful fallback logging without throwing uncaught server exceptions (`PAYMENT_NOT_FOUND`).
  - **Atomic Updates:** Database updates managed in isolated transactions via SQLAlchemy.
- 🔍 **5-Rule Financial Reconciliation Engine:** Detects and resolves revenue discrepancies (Overpayments, Unretried Failures, Missing Payments).
- 🛰️ **Observability Middleware:** Computes execution duration in `ms` and attaches `X-Process-Time` tracing headers to requests.
- 🎨 **Streamlit Dashboard:** Interactive UI with KPI cards, Webhook Simulator Lab, and audit logs.
- 💻 **Next.js Web App:** Modern server-rendered operator portal with paginated payments list, detail pages, and webhook timeline tracking.

---

## 💻 Web App (Next.js)

The application includes an operator web portal located in [`web/`](./web), built with Next.js 14 (App Router, TypeScript strict mode) and Tailwind CSS.

### Core Capabilities
- **Paginated Payments Ledger**: Browse payments with server-driven pagination (`?page=...`) and status filtering (`?status=...`).
- **Payment Detail & Audit Timeline**: Deep-link to any transaction (`/payments/[id]`) to inspect payment attributes and chronological webhook events (`PROCESSED`, `DUPLICATE_IGNORED`, `DELAYED_IGNORED`).
- **Secret Isolation**: The backend API key is kept strictly server-side; the client browser never receives or transmits API keys.
- **Strict Headers & Safe Rendering**: Configured with strict Content Security Policy (CSP), anti-clickjacking headers, and plain-text escaping (no `dangerouslySetInnerHTML`).

---

## 🏗️ Architecture & Component Flow

```mermaid
graph TD
    UI["🖥️ Streamlit Cloud Dashboard<br>(Live Web App)"] -->|REST API Calls| API["⚡ FastAPI Backend Service<br>(Render Cloud)"]
    API -->|Latency Middleware| OBS["🛰️ Observability & Tracing Engine<br>(X-Process-Time)"]
    
    subgraph Core Business Services Layer
        API --> INV_S["📋 Invoice Service"]
        API --> PAY_S["💳 Payment Gateway Service"]
        API --> WH_S["🛡️ Webhook Ingestion Engine"]
        API --> REC_S["🔍 Financial Reconciliation Engine"]
        API --> AUD_S["📜 Audit & Telemetry Service"]
    end

    subgraph Webhook Handling & Idempotency Rules
        WH_S -->|Idempotency Check| IDEM["Unique event_id Index<br>(DUPLICATE_IGNORED)"]
        WH_S -->|Out-of-Order Guard| OO["Delayed Event Filter<br>(DELAYED_IGNORED)"]
        WH_S -->|Unknown Payment Guard| UP["Payment Not Found Handler<br>(PAYMENT_NOT_FOUND)"]
    end

    subgraph Cloud Persistence Layer
        INV_S --> ORM["SQLAlchemy ORM (Async-Ready)"]
        PAY_S --> ORM
        WH_S --> ORM
        REC_S --> ORM
        AUD_S --> ORM
        ORM --> DB[("🐘 Neon Serverless PostgreSQL / SQLite")]
    end
```

---

## ⚡ Webhook Edge Cases & Idempotency Rules

Webhooks in financial systems often experience network retries and delays. The simulation implements handling for these scenarios:

| Scenario | Simulated Failure Mode | PulsePay Handling | Gateway Response |
| :--- | :--- | :--- | :--- |
| **Duplicate Event Retries** | Gateway retries same `event_id` multiple times due to timeout | Checked against `WebhookEvent.event_id` index; logged as `DUPLICATE_IGNORED` | `200 OK` (Ignored) |
| **Out-of-Order Events** | Delayed `FAILED` webhook arrives *after* payment achieved `SUCCESS` | Protects success state; logged as `DELAYED_IGNORED` | `200 OK` (Ignored) |
| **Unknown Payment ID** | Webhook payload references non-existent `payment_id` | Catches gracefully; logged as `PAYMENT_NOT_FOUND` without server crash | `200 OK` (Not Found) |
| **Concurrent Updates** | Simultaneous webhooks modifying invoice state | Managed within SQLAlchemy database session | `200 OK` (Processed) |

---

## 🔍 Reconciliation Engine & 5-Mismatch Detection

PulsePay scans all invoices and payment gateway records to flag **5 financial risk categories**:

```
 📊 FINANCIAL RECONCILIATION AUDIT
 ─────────────────────────────────────────────────────────────────────────────
 1. PAID_WITHOUT_SUCCESS_PAYMENT   [HIGH]     Invoice = PAID but no success payment
 2. SUCCESS_PAYMENT_INVOICE_PENDING[HIGH]     Payment = SUCCESS but Invoice = PENDING
 3. MULTIPLE_SUCCESS_PAYMENTS      [CRITICAL] Multiple payments for 1 invoice (Overpayment)
 4. UNRETRIED_FAILED_PAYMENT       [MEDIUM]   Failed payment attempts not retried
 5. AMOUNT_DISCREPANCY             [MEDIUM]   Paid amount != Invoice target amount
 ─────────────────────────────────────────────────────────────────────────────
```

---

## 📁 Repository Structure

```
pulsepay-healthcare-reconciliation/
│
├── app.py                             # Streamlit Executive Dashboard (Cloud & Local)
├── assets/
│   └── logo.png                       # High-res PulsePay brand logo asset
├── requirements.txt                   # Python dependencies
├── README.md                          # Comprehensive documentation & deployment guide
├── .env.example                       # Environment settings template
├── .gitignore                         # Git exclusion rules
│
├── backend/                           # Modular FastAPI Application
│   ├── main.py                        # FastAPI entrypoint, CORS & Observability Middleware
│   ├── config.py                      # Pydantic Settings & DB configuration
│   │
│   ├── database/                      # DB Engine & Session Provider
│   │   ├── base.py                    # SQLAlchemy Base
│   │   └── session.py                 # Engine setup (PostgreSQL / SQLite fallback)
│   │
│   ├── models/                        # SQLAlchemy ORM Models
│   │   ├── invoice.py                 # Invoice Table (id, patient_id, amount, status)
│   │   ├── payment.py                 # Payment Table (id, invoice_id, status, provider)
│   │   ├── webhook.py                 # WebhookEvent Table (event_id UNIQUE index)
│   │   └── audit.py                   # AuditLog Table (event_type, entity_id, timestamp)
│   │
│   ├── schemas/                       # Pydantic Schemas & Data Contracts
│   │   ├── invoice_schema.py
│   │   ├── payment_schema.py
│   │   ├── webhook_schema.py
│   │   ├── reconciliation_schema.py
│   │   └── audit_schema.py
│   │
│   ├── services/                      # Business Logic Layer (Clean Architecture)
│   │   ├── invoice_service.py         # Invoice CRUD & detail builder
│   │   ├── payment_service.py         # Payment gateway initiation & retries
│   │   ├── webhook_service.py         # Idempotent webhook processor
│   │   ├── reconciliation_service.py  # 5-rule financial mismatch scanner & resolver
│   │   └── audit_service.py           # Immutable audit logging & metrics
│   │
│   ├── routes/                        # FastAPI Controllers (Pure Route Handlers)
│   │   ├── invoice_routes.py          # /invoices API
│   │   ├── payment_routes.py          # /payments API
│   │   ├── webhook_routes.py          # /webhook/payment API
│   │   ├── reconciliation_routes.py   # /reconcile API
│   │   └── system_routes.py           # /metrics & /audit-logs API
│   │
│   └── utils/                         # Utilities & Middlewares
│       ├── logger.py                  # Structured console logger
│       ├── middleware.py              # Request latency & tracing middleware
│       └── seed.py                    # Healthcare billing seed dataset
│
├── tests/                             # Automated pytest test suite (in-memory SQLite)
│   ├── conftest.py                    # In-memory SQLite fixtures & dependency overrides
│   ├── test_auth.py                   # API-key authentication tests
│   ├── test_cors.py                   # CORS allowlist & credential tests
│   ├── test_payments.py               # Payment pagination & detail tests
│   ├── test_reconciliation.py         # 5 mismatch detection rules & clean data
│   └── test_webhooks.py               # Webhook idempotency & edge cases
│
└── scripts/
    └── simulate_webhooks.py           # CLI Webhook simulation & stress test script
```

---

## ⚠️ Known Limits

- **Simulated Gateways:** Payment gateway interactions (Stripe, Razorpay) are simulated locally; no external payment gateway APIs or live financial networks are contacted.
- **Not PCI Certified:** This is a simulation project and is not PCI-DSS certified. It is not designed or intended to store or process real credit cards or Protected Health Information (PHI).
- **Authentication:** API-key authentication is required via the `X-Api-Key` header on all endpoints, except for `GET /`, documentation routes (`/docs`, `/redoc`, `/openapi.json`), and `OPTIONS` preflight requests, which are exempt. All other endpoints, including webhooks (`/webhook/payment`), require the key. Inspection of the webhook implementation confirms that incoming webhooks do not verify cryptographic HMAC signatures.
- **Free-Tier Cold Starts:** Deployed demo instances hosted on free cloud tiers (such as Render) experience cold starts and request latency after periods of inactivity.

---

## 🚀 Local Installation & Quick Start

### 1. Clone & Install Dependencies
```bash
git clone https://github.com/Dhanya562004/pulsepay-healthcare-reconciliation.git
cd pulsepay-healthcare-reconciliation
pip install -r requirements.txt
```

### 2. Launch FastAPI Backend Server
```bash
uvicorn backend.main:app --reload --port 8000
```
- **Local Swagger Docs:** [http://localhost:8000/docs](http://localhost:8000/docs)
- **Local ReDoc Specs:** [http://localhost:8000/redoc](http://localhost:8000/redoc)

### 3. Launch Streamlit UI Dashboard
```bash
streamlit run app.py
```
- **Dashboard URL:** [http://localhost:8501](http://localhost:8501)

---

## 🧪 Webhook Simulation Lab

Run the automated test suite to verify idempotency, out-of-order protection, and reconciliation. The simulation script reads `API_KEY` from the environment and sends it as the `X-Api-Key` header on protected requests.

```bash
# Test against local server
python scripts/simulate_webhooks.py

# Or run against live Render backend (Linux / macOS)
API_KEY="YOUR_API_KEY" FASTAPI_BACKEND_URL=https://pulsepay-backend-po8g.onrender.com python scripts/simulate_webhooks.py
```

**Windows PowerShell:**
```powershell
$env:API_KEY = "YOUR_API_KEY"
$env:FASTAPI_BACKEND_URL = "https://pulsepay-backend-po8g.onrender.com"
python scripts/simulate_webhooks.py
Remove-Item Env:API_KEY
Remove-Item Env:FASTAPI_BACKEND_URL
```

**Sample Output:**
```
======================================================================
 [PULSEPAY] PULSEPAY WEBHOOK SIMULATION LAB
======================================================================
[OK] Connected to PulsePay Backend at https://pulsepay-backend-po8g.onrender.com
Created Invoice ID: 7c7a2c5c-b071-40da-bfc1-ec83c381790a | Status: PENDING
Created Payment ID: a707a814-cb32-459d-a6cb-ee1ea5be207d | Status: INITIATED
[OK] Webhook processed successfully. Invoice status updated to 'PAID'.
[OK] IDEMPOTENCY TEST PASSED! Duplicate event was correctly caught & ignored.
[OK] OUT-OF-ORDER PROTECTION PASSED! Successful payment status was preserved.
[OK] UNKNOWN PAYMENT TEST PASSED! Webhook handler did not crash.
======================================================================
 [PULSEPAY] ALL SIMULATION TESTS COMPLETED SUCCESSFULLY!
======================================================================
```

---

## 🧪 Tests

PulsePay includes an automated backend test suite built with **pytest**, running against an isolated in-memory SQLite setup using FastAPI dependency overrides.

- **Command:** `pytest -v`
- **Result:** 25 passed

### Breakdown by File
- `test_auth.py`: 6
- `test_cors.py`: 4
- `test_payments.py`: 5
- `test_reconciliation.py`: 6
- `test_webhooks.py`: 4

### Tested Behavior
- API-key authentication enforcement, rejection of invalid/missing keys, and verification of exempt routes
- CORS allowlist restrictions, blocked origin rejection, and credential safety rules
- Payment pagination (`limit`, `offset`, `hasMore`, input validation) and detail retrieval
- Webhook lifecycle processing, success state transitions, and audit logging
- Webhook idempotency and duplicate event prevention (`DUPLICATE_IGNORED`)
- Out-of-order and delayed event protection (`DELAYED_IGNORED`)
- Unknown payment handling without server crashes (`PAYMENT_NOT_FOUND`)
- All 5 financial reconciliation mismatch rules (`PAID_WITHOUT_SUCCESS_PAYMENT`, `SUCCESS_PAYMENT_INVOICE_PENDING`, `MULTIPLE_SUCCESS_PAYMENTS`, `UNRETRIED_FAILED_PAYMENT`, `AMOUNT_DISCREPANCY`)
- Clean-data reconciliation scenario with zero mismatches

---

## 📡 Live API Endpoints & cURL Examples

The backend is live at: `https://pulsepay-backend-po8g.onrender.com`

### 1. Health & Status Check (`GET /`)
```bash
curl -X GET "https://pulsepay-backend-po8g.onrender.com/"
```

### 2. System Metrics & KPIs (`GET /metrics`)
```bash
curl -X GET "https://pulsepay-backend-po8g.onrender.com/metrics" \
     -H "X-Api-Key: YOUR_API_KEY"
```

### 3. Create Invoice (`POST /invoices`)
```bash
curl -X POST "https://pulsepay-backend-po8g.onrender.com/invoices" \
     -H "Content-Type: application/json" \
     -H "X-Api-Key: YOUR_API_KEY" \
     -d '{
           "patient_id": "PAT-90210",
           "patient_name": "Sarah Connor",
           "service_description": "Brain MRI Scan & Radiology",
           "amount": 1250.00
         }'
```

### 4. Initiate Payment (`POST /payments/create`)
```bash
curl -X POST "https://pulsepay-backend-po8g.onrender.com/payments/create" \
     -H "Content-Type: application/json" \
     -H "X-Api-Key: YOUR_API_KEY" \
     -d '{
           "invoice_id": "<INVOICE_UUID>",
           "amount": 1250.00,
           "provider": "razorpay"
         }'
```

### 5. Dispatch Webhook (`POST /webhook/payment`)
```bash
curl -X POST "https://pulsepay-backend-po8g.onrender.com/webhook/payment" \
     -H "Content-Type: application/json" \
     -H "X-Api-Key: YOUR_API_KEY" \
     -d '{
           "event_id": "evt_live_test_998877",
           "payment_id": "<PAYMENT_UUID>",
           "status": "SUCCESS"
         }'
```

### 6. Run Financial Reconciliation (`GET /reconcile`)
```bash
curl -X GET "https://pulsepay-backend-po8g.onrender.com/reconcile" \
     -H "X-Api-Key: YOUR_API_KEY"
```

### 7. Bulk Retry Failed Payments (`POST /payments/retry-all`)
```bash
curl -X POST "https://pulsepay-backend-po8g.onrender.com/payments/retry-all" \
     -H "X-Api-Key: YOUR_API_KEY"
```

---

## ☁️ Deployment Architecture

- **Frontend:** [Streamlit Community Cloud](https://share.streamlit.io/) connected directly to GitHub repository (`app.py`).
- **Backend API:** [Render Web Service](https://render.com/) running FastAPI with auto-reload and Uvicorn workers.
- **Database:** [Neon Serverless PostgreSQL](https://neon.tech/) with pooled connections and SSL security.
- **CI/CD:** Pushes to `main` automatically trigger continuous deployment across Streamlit and Render.

---

## 🛡️ License

Released under the **MIT License**.
