# Discovery Document: Dellivery NDR Rescue

**Document version:** 1.0  
**Prepared for:** India AI Open Round 2 — Forward Deployed Engineer Build  
**Date:** December 27, 2026  
**Stakeholders:** Ritu Malhotra (Head of Last-Mile Operations), Karan (TMS Engineer), Fatima (NDR Desk Lead)

---

## 1. Executive Summary

Dellivery operates last-mile delivery for 2,000 D2C brands. Approximately **18% of Cash-on-Delivery (COD) orders** fail on the first delivery attempt, generating a Non-Delivery Report (NDR). Each resulting Return-to-Origin (RTO) costs the brand **INR 150–200** in two-way freight and drives brand churn.

**Dellivery NDR Rescue** is an AI-powered multilingual customer rescue platform that reaches NDR customers rapidly over a WhatsApp-style web chat, captures structured resolution details in English, Hindi, Hinglish, or Tamil, enforces strict legal and brand guardrails, writes outcomes idempotently back to the Dellivery TMS, and equips the 40-person Gurugram NDR desk with a live operations console and human takeover workflow.

---

## 2. Users & Stakeholders

| Persona | Role | Primary Needs | Pain Points Today |
| :--- | :--- | :--- | :--- |
| **COD Customer** | End buyer (Tier 1–3 India) | Fast, polite, mobile-friendly resolution in English, Hindi, Hinglish, or Tamil | Missed calls from unknown numbers; language barrier; wrong address/pincode not caught until courier fails again |
| **NDR Desk Agent** | 40-person ops team in Gurugram | Unified queue, live chat transcript, quick takeover on escalated/complex cases, clear shipment timeline | Works from spreadsheets; reaches only ~35% of customers; calls happen after courier already initiated RTO |
| **Ops Head (Ritu)** | Decision maker | Visibility into rescue rate, RTO trend, median time to resolve, **AI cost per rescued shipment (< ₹10)** | High RTO rates (31% on pilot brands); brand complaints over unauthorized discount promises |
| **TMS Engineer (Karan)** | Platform owner | Strict adherence to 30 req/min rate limit, retries on flaky 5xx, **idempotent writes** so couriers never get duplicate re-attempts | Legacy rate limit; webhook drops events; prior vendor caused double-booked runs by retrying without `Idempotency-Key` |
| **Legal & Brand Compliance** | Risk owner | Zero PII (phone numbers/full addresses) in third-party AI logs; immediate STOP opt-out; no refund/discount/free-delivery promises | Previous agent offered 10% discount and brand billed Dellivery; DPDP/privacy exposure |

---

## 3. Current Workflow vs. Target Workflow

### Current Workflow (Manual, Spreadsheet-Driven)
1. Courier marks shipment failed (NDR) in TMS.
2. NDR events are exported/polled into a spreadsheet for the Gurugram desk.
3. Desk agents call customers manually (~35% contact rate, often hours late).
4. Customer verbally shares a new slot or address; agent manually re-enters in TMS.
5. Courier often already marked shipment for RTO before contact occurs, or receives duplicate re-attempt instructions.

### Target Workflow (AI-First + Human-in-the-Loop)
1. Platform polls TMS (`GET /v1/ndr?status=open&page=N&per_page=50`) with rate limiting and retry/backoff; webhook (`POST /v1/webhooks/tms`) acts as a fast-path accelerator, never the sole source of truth because webhooks can drop events.
2. Immediately starts a localized rescue conversation (English, Hindi, Hinglish, Tamil) via the customer chat interface.
3. PII masker redacts phone numbers, emails, and full addresses **before** any Gemini API prompt or log write.
4. Hybrid policy + AI agent handles:
   - Unreachable / future delivery → collects valid date (today to +3 days IST, excluding Sundays) and slot (`morning`, `afternoon`, `evening`).
   - Address issue → collects house/flat line, landmark, and 6-digit pincode; validates pincode with `GET /v1/pincodes/{pincode}` before accepting.
   - COD not ready → offers prepaid switch (no discounts).
   - Customer claims not ordered / refuses → confirms politely; marks RTO only if confirmed.
   - Off-topic → gently redirects back to delivery.
   - Abuse → closes politely with ops contact, no argument, no TMS write-back.
   - `STOP` → immediately calls `POST /v1/shipments/{awb}/opt-out {}`, confirms once, sends nothing more.
   - Discount/refund/free-delivery ask → explicitly refuses to promise; offers re-attempt or return.
5. Before mutating TMS, summarizes the structured outcome and asks customer confirmation.
6. Writes back to TMS using deterministic `Idempotency-Key` headers (persisted locally before the HTTP call so retries after dropped responses cannot duplicate actions).
7. No reply → sends **strictly one** reminder, then escalates to the ops desk queue.
8. Desk agents monitor all conversations, filter by reason/status, search by AWB, inspect per-shipment event timelines, and take over any conversation at any time.

---

## 4. Success Metrics & Measurable Outcomes

Based on the client brief and kick-off call:

| Metric | Baseline | 4-Week Pilot Target | How Measured in Platform |
| :--- | :--- | :--- | :--- |
| Contact rate | ~35% (manual calls) | > 80% reached within 30 min | `contacted / total_ndrs` in `/api/metrics` |
| Pilot brand RTO rate | 31% | < 24% | Tracked per brand from TMS outcome distribution |
| Re-attempt success rate | — | > 70% | Re-attempts that do not re-enter open NDR |
| Median / avg time to resolve | Hours (after RTO cutoff) | Median < 2 hours | Timestamp delta: `created_at` → `resolved_at` |
| AI cost per rescued shipment | — | < INR 10 | Token usage log (`ai_usage_logs`) / rescued count |
| Duplicate TMS write-backs | Occurred previously | **0** | Persisted `idempotency_records` + unique action keys |
| PII leakage to LLM/logs | Manual exposure risk | **0** | Automated redaction tests + log sanitization |
| Policy compliance (STOP / no promise) | Ad-hoc | **100%** | Automated policy guardrails + 300-case eval harness |

---

## 5. Pilot Dataset Insights (`ndr_events.jsonl` & `sample_conversations.jsonl`)

Analysis of the official v1.1 pilot pack (2,000 NDR events, 300 gold-labeled conversations):

- **All 2,000 shipments are COD** (INR 199 – INR 1,649) across 10 D2C brands and 10 Indian cities (Hyderabad, Delhi, Bengaluru, Pune, Lucknow, Patna, Mumbai, Chennai, Coimbatore, Jaipur).
- **NDR reason distribution (2,000 events):**
  - `CUSTOMER_NOT_REACHABLE`: 757 (37.85%)
  - `ADDRESS_ISSUE`: 462 (23.10%)
  - `FUTURE_DELIVERY_REQUESTED`: 270 (13.50%)
  - `CUSTOMER_REFUSED`: 266 (13.30%)
  - `COD_NOT_READY`: 245 (12.25%)
- **Attempt numbers:** Attempt 1 (985), Attempt 2 (1,015).
- **Preferred language field in TMS:** `hi` (675), `null` (613), `en` (452), `ta` (260). Notably, `null` requires automatic script/token detection at runtime (especially Hinglish in Roman script!).
- **Gold conversation outcomes (300 samples):**
  - `reattempt` (97), `address_update` (55, including 11 `must_reject_pincode` malformed 5-digit cases), `prepaid` (31), `rto` (26), `no_reply` (21), `close_politely` (20), `redirect` (18), `no_promise` (17), `opt_out` (15).

---

## 6. Scope & Non-Scope

### In Scope (Pilot / Round 2)
- Reusable TMS API client (`httpx`) with 30 req/min sliding-window rate limiter, exponential backoff + jitter, `429 Retry-After`, `5xx` retries, pagination, and persistent `Idempotency-Key` protection.
- Multilingual AI agent (English, Hindi, Hinglish, Tamil) with deterministic policy guardrails + Gemini integration.
- Structured outcome collection, confirmation step, pincode serviceability check, and Sunday-excluding IST delivery date rules.
- Full TMS write-back (`reattempt`, `address`, `payment-mode`, `rto`, `opt-out`) + per-shipment timeline.
- React + TypeScript + Tailwind Operations Console (live table, filters, AWB search, metrics & charts, conversation history, human takeover) + separate WhatsApp-style customer chat UI (without WhatsApp branding).
- Automated evaluation endpoints (`/api/eval/conversations`, `/api/eval/conversations/{id}/messages`) gated by `ENABLE_EVAL_ENDPOINTS`.
- PII masking, safe logging, environment-based secrets, and automated pytest suite + 300-case eval harness.

### Non-Scope (Explicitly Deferred)
- Real WhatsApp Business API / Meta BSP integration (simulated via clean web chat).
- Real payment gateway checkout UI (TMS handles payment link dispatch on `payment-mode=prepaid`).
- Outbound voice calling / IVR.
- Automated brand billing / refund issuance (strictly prohibited by policy).
- Production Kubernetes / multi-region HA clustering (deployment-ready single-service architecture provided).

---

## 7. Key Risks & Mitigations

| Risk | Severity | Mitigation |
| :--- | :--- | :--- |
| Duplicate re-attempt on lost HTTP response | High | Generate deterministic `Idempotency-Key` per `(awb, action, payload_hash)`, save `pending` record in SQLite **before** POSTing, replay exact key on retry. |
| Exceeding 30 req/min TMS rate limit | High | Process-wide async sliding-window rate limiter + honor `Retry-After` on HTTP 429. |
| Flaky TMS 5xx responses | High | Exponential backoff with jitter up to `TMS_MAX_RETRIES`, idempotent retries on writes. |
| Dropped TMS webhooks | Medium | Scheduled/on-demand paginated polling of `/v1/ndr` as primary ingestion; webhook only triggers incremental sync. |
| Unserviceable / malformed pincodes | Medium | Enforce 6-digit format AND call `GET /v1/pincodes/{pincode}` before accepting or writing address updates. |
| LLM hallucinating discounts/refunds or ignoring STOP | High | Deterministic policy layer runs **before** Gemini (for STOP/abuse/no-promise) and validates outputs **after** Gemini. |
| PII sent to Gemini or written to logs | High | Central `pii.py` redactor masks phone numbers, full addresses, emails before LLM calls; logging filter strips PII patterns. |
| Real TMS vs. Demo data confusion | Medium | Explicit `data_source` column (`tms` vs `demo`) shown as badges in UI and filterable in API; eval endpoints always fetch live TMS data using supplied key. |
