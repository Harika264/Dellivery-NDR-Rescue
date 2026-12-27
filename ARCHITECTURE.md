# Architecture — Dellivery NDR Rescue

This document explains the system architecture, key engineering decisions, safety boundaries, and trade-offs for the 20-minute competition walkthrough.

---

## 1. High-Level System Diagram

```mermaid
flowchart LR
    subgraph Clients["Frontend (React + Vite + TS + Tailwind)"]
        Ops["Operations Console\n(Dashboard, Shipments, Takeover)"]
        Chat["Customer Rescue Chat\n(WhatsApp-style, no WA branding)"]
    end

    subgraph Eval["Automated Evaluator"]
        Grader["POST /api/eval/conversations\nPOST /api/eval/conversations/{id}/messages"]
    end

    subgraph Backend["FastAPI Backend"]
        API["REST Routers\n(auth, ops, chat, webhooks, eval)"]
        Orch["Conversation Orchestrator\n(State Machine + Write-back)"]
        Policy["Deterministic Policy & Parser\n(en / hi / hinglish / ta)"]
        PII["PII Masker & Safe Log Filter"]
        TMS["TMS Client (httpx)\n30 rpm limiter, Retry, Backoff,\nPagination, Idempotency"]
        DB[("SQLite + SQLAlchemy\n(Shipments, Conversations,\nEvents, Idempotency, AI Costs)")]
    end

    subgraph External["External Services"]
        Gemini["Gemini REST API\n(masked prompts only)"]
        DelliveryTMS["Dellivery TMS Sandbox\n(d2fx6o52qv8n2b.cloudfront.net)"]
    end

    Ops --> API
    Chat --> API
    Grader --> API
    API --> Orch
    Orch --> Policy
    Orch --> PII
    PII --> Gemini
    Orch --> TMS
    TMS --> DelliveryTMS
    API --> DB
    Orch --> DB
    TMS --> DB
```

---

## 2. Core Architectural Decisions (Walkthrough Talking Points)

### Decision 1: Hybrid Deterministic + LLM Agent (Why not pure prompt engineering?)
Pure LLM agents fail silently on compliance rules under adversarial inputs. Our orchestrator sandwiches Gemini between two deterministic layers:
1. **Pre-LLM policy gate (`agent/policy.py`):** Immediately handles `STOP` opt-out (triggers TMS opt-out, zero further messages), abuse/anger (polite close, ops contact, no write-back), and explicit refund/discount requests (firm refusal to promise, pivots to re-attempt or return).
2. **Structured extraction & confirmation (`agent/parser.py` + `agent/gemini.py`):** Uses masked prompts with Gemini when `GEMINI_API_KEY` is present, with a complete deterministic multilingual parser + template engine fallback for English, Hindi (Devanagari), Hinglish (Roman script), and Tamil.
3. **Post-LLM validator & confirmation gate:** Enforces business invariants before any TMS mutation:
   - Re-attempt date must be between **today and +3 days in IST**, and **never Sunday**.
   - Slot must be one of `morning`, `afternoon`, `evening`.
   - Address updates require `line1`, `landmark`, and a 6-digit `pincode` verified via `GET /v1/pincodes/{pincode}`.
   - Every state-changing action asks for **customer confirmation** first (unless `STOP` opt-out, which executes immediately).
   - Output sanitizer strips/blocks any accidental promise of refunds, discounts, or free delivery.

**Benefit:** 100% policy compliance, predictable latency, low token cost (< ₹10/rescued shipment target), and graceful degradation if Gemini is unavailable.

### Decision 2: End-to-End Idempotent TMS Client (`tms_client.py`)
The TMS sandbox enforces **30 requests/minute per API key**, returns **429 + Retry-After**, and injects **intermittent 5xx errors**.
- **Sliding-window rate limiter:** Async lock tracks monotonic timestamps of requests within the last 60s **per API key**, ensuring we stay at or under 30 req/min even across concurrent requests (and isolates evaluator tenant keys cleanly).
- **Exponential backoff with jitter:** Retries `5xx`, connection errors, and read timeouts. Respects `Retry-After` headers on `429`.
- **Lost-response duplicate protection:**
  1. Before sending any POST write (`reattempt`, `address`, `payment-mode`, `rto`, `opt-out`), compute a deterministic `Idempotency-Key` from `(awb, action, canonical_payload_hash)`.
  2. Check SQLite `idempotency_records`. If `status == 'succeeded'`, return the cached response immediately — **zero duplicate HTTP call**.
  3. Insert/lock `status == 'pending'` with the exact key **before** sending the request. If the write succeeds server-side and the HTTP response drops, our retry (and even a process restart!) replays the **exact same `Idempotency-Key`**, allowing the TMS to deduplicate safely.
  4. Never blindly create a new UUID on retry.

### Decision 3: Polling Primary, Webhook Secondary (`services/sync.py`)
Per Karan's kick-off transcript, the TMS webhook can drop events. Therefore:
- Paginated polling (`GET /v1/ndr?status=open&page=N&per_page=50` until `next_page is None`) is the authoritative ingestion mechanism.
- `POST /api/webhooks/tms` triggers immediate single-AWB or incremental refresh as a low-latency accelerator.

### Decision 4: Strict PII Masking & Safe Logging (`pii.py`)
- Regex masker redacts 10-digit Indian phone numbers (including `+91`/spaced formats), email addresses, and full street addresses before constructing any Gemini prompt.
- Note: The customer's raw corrected address IS parsed locally and persisted encrypted/structured in SQLite and sent directly to the authorized TMS `/address` endpoint — it is **never** sent unmasked to Gemini or emitted to application logs.
- Custom Python `logging.Filter` scrubs phone numbers, API keys (`Bearer ...`, `tms_...`), and sensitive markers from all logs.

### Decision 5: Clear Separation of Real TMS Data vs. Demo Data
- Every `Shipment` row carries `data_source`: `"tms"` (fetched from Dellivery TMS API) or `"demo"` (locally seeded for UI showcase when no TMS key is configured).
- Dashboard and Shipments table display clear badges (`TMS Live` vs `Demo`) and allow filtering by source.
- The automated evaluation endpoints (`POST /api/eval/conversations` and `POST /api/eval/conversations/{id}/messages`) **always** read from and write back to the real TMS using the request's `tms_api_key`, and wait synchronously until write-back completes before returning.

---

## 3. Data Model (SQLite via SQLAlchemy)

- `users`: Ops console users (`email`, `password_hash` via PBKDF2-SHA256, `role`, `full_name`).
- `shipments`: `awb` (unique), `ndr_id`, `brand`, `reason_code`, `courier_remark`, `attempt_no`, `attempted_at`, `payment_mode`, `cod_amount`, `customer_name`, `customer_phone_masked` (+ local `customer_phone` never logged), `address_line1`, `address_landmark`, `address_city`, `address_pincode`, `preferred_language`, `status`, `outcome_action`, `data_source`, `human_takeover`, `reminder_sent`, `opt_out`, `created_at`, `resolved_at`, `tms_synced_at`.
- `conversations`: `id` (UUID), `shipment_awb`, `status` (`active`, `awaiting_confirmation`, `awaiting_ops`, `resolved`, `closed_politely`, `opted_out`, `human_takeover`), `language` (`en`, `hi`, `hinglish`, `ta`), `pending_action_json`, `source` (`web`, `eval`, `ops`), `reminder_count`, `created_at`, `updated_at`, `closed_at`. Note: Eval-supplied `tms_api_key` is kept **only in memory** inside a short-lived server map (never persisted to SQLite or logged!).
- `messages`: `id`, `conversation_id`, `sender` (`customer`, `agent`, `ops`, `system`), `text`, `language`, `intent`, `created_at`.
- `shipment_events`: Append-only per-shipment timeline (`id`, `shipment_awb`, `event_type`, `actor`, `summary`, `metadata_json`, `created_at`).
- `idempotency_records`: `idempotency_key` (PK), `awb`, `action`, `endpoint`, `payload_hash`, `status` (`pending`, `succeeded`, `failed_permanent`), `response_status`, `response_body`, `attempts`, `created_at`, `updated_at`.
- `ai_usage_logs`: `id`, `conversation_id`, `provider` (`gemini` or `deterministic`), `model`, `input_tokens`, `output_tokens`, `estimated_cost_inr`, `latency_ms`, `prompt_sha256` (no raw PII!), `created_at`.

---

## 4. API Surface

### Auth
- `POST /api/auth/login` — Exchange email/password for HMAC-signed bearer token.
- `GET /api/auth/me` — Current user profile.

### Operations Console (Protected)
- `GET /api/metrics` — KPIs (contacted, resolved, rescued %, avg/median resolve time, cost/rescued shipment, breakdowns by reason/status/language/source).
- `GET /api/shipments` — Filter by `reason_code`, `status`, `data_source`, `search` (AWB/brand/city), paginated.
- `GET /api/shipments/{awb}` — Shipment detail, active conversation messages, full event timeline.
- `POST /api/shipments/{awb}/start-conversation` — Initiate AI rescue chat for an NDR.
- `POST /api/shipments/{awb}/takeover` — Hand conversation to human ops agent.
- `POST /api/shipments/{awb}/release` — Return conversation to AI agent.
- `POST /api/shipments/{awb}/ops-message` — Send message as ops agent.
- `POST /api/shipments/{awb}/remind` — Send the single allowed reminder (enforces `reminder_count < 1`).
- `POST /api/sync` — Trigger paginated TMS NDR poll (requires configured `TMS_API_KEY`).

### Customer Rescue Chat (Public by conversation ID)
- `GET /api/chat/{conversation_id}` — Safe view of conversation (no unmasked phone/full address exposed beyond confirmation context).
- `POST /api/chat/{conversation_id}/messages` — Customer sends a message; returns agent replies & updated state.
- `POST /api/chat/demo-session` — Pick or create a quick chat session from an open demo/TMS shipment for walkthrough testing.

### Webhooks
- `POST /api/webhooks/tms` — Receive `ndr.created` webhook and trigger incremental sync.

### Automated Evaluation Endpoints (Gated by `ENABLE_EVAL_ENDPOINTS=true`)
- `POST /api/eval/conversations`
  - Request: `{"awb": "...", "tms_api_key": "..."}`
  - Response: `{"conversation_id": "...", "messages": [{"text": "..."}]}`
- `POST /api/eval/conversations/{id}/messages`
  - Request: `{"text": "..."}`
  - Response: `{"messages": [{"text": "..."}]}`
  - Blocks until agent processing **and** TMS write-back finish.

---

## 5. Security & Production Notes
- API keys (`TMS_API_KEY`, `GEMINI_API_KEY`, `APP_SECRET_KEY`) loaded strictly from environment variables.
- Eval-supplied `tms_api_key` is held strictly in volatile memory per active eval conversation, never stored in SQLite, never echoed in responses, and never logged.
- `CORS_ORIGINS` is configurable via env var.
- Password hashing uses stdlib `hashlib.pbkdf2_hmac('sha256', ..., 200_000)` with random per-user salt (zero native wheel fragility).
- Token signing uses HMAC-SHA256 with constant-time comparison.
- Single-reminder invariant and `STOP` opt-out invariant are enforced in the database layer AND orchestrator.

## 6. Brand settings and reminders

`app/brand.py` holds per-brand languages, slots, enabled options, reminder delay, escalation limit and opening messages (`/api/brands`, Admin writes). `services/reminders.py` checks each minute and sends at most one reminder per conversation, then the case sits in the ops queue. Trade-off: an in-process loop is simple but stops while a free host sleeps.
