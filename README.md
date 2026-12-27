# Dellivery NDR Rescue

AI-powered multilingual COD Non-Delivery Report (NDR) rescue platform built for **India AI Open Round 2 (Forward Deployed Engineer Build)**.

Reaches customers through a WhatsApp-style web chat (without using WhatsApp branding or pretending to use the real WhatsApp service), understands and resolves delivery issues in **English, Hindi, Hinglish, and Tamil**, enforces strict legal and brand guardrails, writes outcomes idempotently back to the **Dellivery TMS API**, and gives the operations desk a live SaaS console with human takeover and per-shipment timelines.

---

## Live deployment

- Console: https://dellivery-ndr-rescue-amber-seven.vercel.app
- API health: https://dellivery-ndr-backend-yhmq.onrender.com/api/health

## Key Features

- **Reusable TMS Client (`backend/app/tms_client.py`)**
  - Sliding-window rate limiter respecting **30 requests/minute per API key**
  - Exponential backoff with jitter for intermittent HTTP `5xx` and transient network failures
  - Honors HTTP `429 Retry-After` headers
  - Paginated ingestion across `GET /v1/ndr?status=open&page=N&per_page=50` until `next_page` is `null`
  - **Persistent `Idempotency-Key` protection**: stores `pending` record in SQLite *before* POSTing so retries after a dropped HTTP response replay the exact same key (preventing duplicate re-attempts), and cached `succeeded` records prevent redundant POST calls
- **Multilingual Hybrid AI Agent (`backend/app/agent/`)**
  - Supports **English, Hindi (Devanagari), Hinglish (Roman), and Tamil**
  - Handles unreachable, future delivery, address correction (with 6-digit + TMS `/v1/pincodes/{pincode}` check), COD-to-prepaid switch, not ordered / delivery refusal (RTO), abusive/angry messages (polite close, no write-back), off-topic redirection, discount/refund requests (never promises), and `STOP` opt-out (immediate TMS opt-out + permanent mute)
  - IST date validation: **today to +3 days ahead, excluding Sundays**
  - Confirmation step before every mutating TMS action (except immediate legal `STOP`)
  - Strictly **one reminder** if the customer does not reply, then escalates to Ops
  - Optional PII-masked **Gemini REST API** integration with automatic deterministic fallback when `GEMINI_API_KEY` is unset
- **Operations Console (`frontend/`)**
  - Clean light SaaS interface with navy/indigo accents, responsive layout, KPI cards, and Recharts analytics
  - Live shipment queue with AWB search, NDR reason filter, status filter, and explicit **`TMS Live` vs `Demo`** badges
  - Shipment detail page with conversation transcript, human takeover / release, ops messaging, single-reminder control, and per-shipment event timeline
  - Metrics: contacted, resolved, rescued %, average/median time to resolve, AI cost per rescued shipment (₹)
- **Customer Rescue Chat (`/chat`)**
  - Standalone mobile-style web chat resembling a messaging app **without WhatsApp branding**
  - Quick multilingual test prompt chips and active guardrail summary
- **Automated Evaluation Endpoints (`backend/app/routers/eval.py`)**
  - `POST /api/eval/conversations` — `{"awb":"...","tms_api_key":"..."}` → `{"conversation_id":"...","messages":[{"text":"..."}]}`
  - `POST /api/eval/conversations/{id}/messages` — `{"text":"..."}` → `{"messages":[{"text":"..."}]}`
  - Waits synchronously until agent processing **and** TMS write-back finish
  - Gated by `ENABLE_EVAL_ENDPOINTS=true`
  - Eval-supplied `tms_api_key` is held strictly in volatile memory and never persisted to SQLite or logged

---

## Documentation

- [docs/discovery.md](docs/discovery.md) — Users, current vs. target workflow, pilot dataset analysis, success metrics, scope, non-scope, and risks
- [ARCHITECTURE.md](ARCHITECTURE.md) — System diagram, data model, API surface, and key architectural decisions for the 20-minute walkthrough
- [docs/ai_usage_log.md](docs/ai_usage_log.md) — AI tooling & model usage disclosure
- [docs/checklist.md](docs/checklist.md) — Requirement-to-test completion checklist

---

## Official TMS API Endpoints Integrated

Base URL: `https://d2fx6o52qv8n2b.cloudfront.net`

- `GET /v1/ndr?status=open&page=1&per_page=50` (and `?awb=`)
- `GET /v1/shipments/{awb}`
- `GET /v1/pincodes/{pincode}`
- `POST /v1/shipments/{awb}/reattempt`
- `POST /v1/shipments/{awb}/address`
- `POST /v1/shipments/{awb}/payment-mode`
- `POST /v1/shipments/{awb}/rto`
- `POST /v1/shipments/{awb}/opt-out`
- `POST /v1/webhooks` (register the receiver as `/api/webhooks/tms?token=<WEBHOOK_SECRET>`; it is disabled while the secret is unset)

Never commit API keys! Generate your own sandbox tenant key with `POST /v1/sandbox/tenants {"name":"your-team"}` and store it only in `.env` / environment variables.

---

## Setup Instructions

### 1. Environment Variables

Copy `.env.example` to `.env` at the repo root (already gitignored) and configure:

```bash
cp .env.example .env
```

Key variables:
- `TMS_BASE_URL=https://d2fx6o52qv8n2b.cloudfront.net`
- `TMS_API_KEY=` (leave blank to explore clearly labeled demo data; set a fresh sandbox key to sync live TMS NDRs)
- `GEMINI_API_KEY=` (optional; PII-masked Gemini classification is enabled when set)
- `ENABLE_EVAL_ENDPOINTS=true` (required on evaluation deployment)
- `APP_SECRET_KEY=` (set a long random string in deployment)

### 2. Backend Setup (FastAPI + SQLite)

```bash
cd backend
python -m pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Health check: `http://localhost:8000/api/health`  
API docs (Swagger): `http://localhost:8000/docs`

### 3. Frontend Setup (React + Vite + TypeScript + Tailwind)

```bash
cd frontend
npm install
npm run dev
```

*(On Windows PowerShell with script execution restricted, use `npm.cmd` instead of `npm`.)*

Open:
- Operations Console: `http://localhost:5173`
- Standalone Customer Rescue Chat: `http://localhost:5173/chat`

### 4. Production Build

```bash
cd frontend
npm run build
```

---

## Dataset

Put `ndr_events.jsonl` and `sample_conversations.jsonl` from the pilot pack in `data/` (ignored by Git). The console seeds from `backend/app/data/demo_seed.json`; rebuild it with `python backend/scripts/build_demo_data.py`. Evaluation results are in [docs/evaluation_report.md](docs/evaluation_report.md).

## Test Logins (Demo Operations Console)

| Role | Name | Email | Password (default in `.env.example`) |
| :--- | :--- | :--- | :--- |
| Admin (Ops Head) | Ritu Malhotra | `ops@dellivery.demo` | `ChangeMeOps!2026` |
| Agent (Desk Lead) | Fatima Khan | `desk@dellivery.demo` | `ChangeMeDesk!2026` |

Change these via `DEMO_ADMIN_*` / `DEMO_AGENT_*` environment variables before public deployment.

---

## Running Tests & Evaluation Harness

From the repository root:

```bash
# Run full pytest suite (TMS client, rate limit, idempotency, PII masking, safety, agent, eval API, ops API)
python -m pytest backend -v

# Run 300-conversation official pilot pack evaluation harness (offline, no TMS mutations)
python backend/scripts/run_eval_harness.py
```

---

## Safety & Privacy Guarantees

- Phone numbers, emails, street address patterns, pincodes, and API tokens are masked by `app/pii.py` **before** calling Gemini.
- A custom `PIIRedactingLogFilter` is attached to application, `uvicorn`, and `httpx` loggers.
- Refund, discount, and free-delivery promises are blocked both pre-LLM and post-LLM.
- `STOP` immediately triggers opt-out and permanently suppresses all further outbound messages and reminders.
- Demo records (`data_source="demo"`) are strictly separated from real TMS records (`data_source="tms"`).
