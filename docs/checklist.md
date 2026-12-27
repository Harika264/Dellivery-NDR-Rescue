# Feature Completion & Requirement-to-Test Checklist

Honest status tracker for India AI Open Round 2 — Dellivery NDR Rescue.

**Open gaps (27 Dec 2026):** automatic polling and contact; TMS contract not checked against the live docs; Gemini path never run with a real key; time to resolve is empty for demo data; persistent database for hosting; deployment and production checks; demo script. "Complete" rows below describe code with offline tests only. Brand settings (`app/brand.py`), analytics and settings pages, and the 300-conversation report are now in.

| ID | Requirement | Status | Implementation | Verification |
| :--- | :--- | :--- | :--- | :--- |
| M1 | Discovery document (`docs/discovery.md`) | **Complete** | `docs/discovery.md` | Verified against `client_brief.md`, `kickoff_transcript.md`, and 2,000-event pilot pack analysis |
| M2 | TMS client: exponential backoff + retries | **Complete** | `backend/app/tms_client.py` | `test_retry_on_intermittent_500_with_backoff`, `test_permanent_400_is_not_retried` |
| M2 | TMS client: 30 req/min rate limiting + `429 Retry-After` | **Complete** | `TMSRateLimiter`, `_parse_retry_after` | `test_respects_429_retry_after_header`, `test_rate_limiter_enforces_window` |
| M2 | TMS client: pagination | **Complete** | `TMSClient.list_all_ndrs` | `test_pagination_fetches_all_pages_until_next_page_null` |
| M2 | TMS client: idempotent write-backs & lost-response dedupe | **Complete** | `IdempotencyRecord` persisted before POST + `Idempotency-Key` header | `test_lost_response_retries_same_idempotency_key_and_prevents_duplicates` |
| M3 | Multilingual AI agent (English, Hindi, Hinglish, Tamil) | **Complete** | `backend/app/agent/{policy,parser,templates,gemini,orchestrator}.py` | `test_agent.py` + 300-case official pilot pack eval harness |
| M3 | Handle unreachable, wrong address, not ordered, refusal, reschedule, abuse, off-topic | **Complete** | `orchestrator.py` | `test_agent.py` + `run_eval_harness.py` |
| M3 | Collect slot, address, pincode validation, landmark, prepaid switch | **Complete** | `parser.py` + `_validate_pincode_with_tms` | `test_address_update_rejects_invalid_pincode_then_accepts_valid`, `test_prepaid_switch_hindi` |
| M3 | Sunday-excluding IST re-attempt window (today to +3 days) | **Complete** | `backend/app/dates.py` | `test_reattempt_hinglish_skips_sunday_and_confirms` |
| M3 | Confirm in customer language, single reminder only, polite close, STOP opt-out | **Complete** | `orchestrator.py` + `templates.py` | `test_stop_opts_out_once_and_blocks_all_future_messages`, `test_abuse_closes_politely_with_no_writeback`, `test_off_topic_redirects_and_no_reply_sends_only_one_reminder` |
| M4 | Persist every shipment event, TMS write-back, prevent duplicates, per-shipment timeline | **Complete** | `ShipmentEvent`, `IdempotencyRecord`, `orchestrator.py` | `test_ops_auth_and_shipments_filters_and_takeover`, `test_eval_endpoints_exact_schema_and_writeback` |
| M5 | Operations console: live list, NDR/status filters, AWB search, chat history, takeover, metrics | **Complete** | `frontend/src/pages/{DashboardPage,ShipmentsPage,ShipmentDetailPage}.tsx` | `npm run build` + `test_api_ops.py` |
| M5 | Separate WhatsApp-style customer chat (no WhatsApp branding) | **Complete** | `frontend/src/pages/CustomerChatPage.tsx` | `npm run build` |
| M6 | Mask PII before Gemini, never log phones/addresses, no refund/discount promises, env secrets | **Complete** | `backend/app/pii.py`, `backend/app/agent/policy.py`, `.gitignore`, `.env.example` | `test_pii_and_safety.py` |
| EVAL | `POST /api/eval/conversations` exact schema + flag gate | **Complete** | `backend/app/routers/eval.py` | `test_eval_endpoints_exact_schema_and_writeback`, `test_eval_endpoints_disabled_when_flag_false` |
| EVAL | `POST /api/eval/conversations/{id}/messages` waits for write-back | **Complete** | `backend/app/routers/eval.py` | `test_eval_endpoints_exact_schema_and_writeback` |
| LIVE | Live Gemini API key end-to-end smoke test | **Pending user key** | Wired in `gemini.py` via `GEMINI_API_KEY` | Requires setting `GEMINI_API_KEY` in `.env` (not committed) |
| LIVE | Live TMS sandbox write-back smoke test on isolated created NDR | **Pending user key** | Wired in `tms_client.py` via `TMS_API_KEY` | Deliberately skipped mutating seeded shipments; test against fresh `POST /v1/sandbox/ndr` shipment using env-var key |
| DOCS | README, ARCHITECTURE, .env.example, discovery, AI log, checklist | **Complete** | Repo root & `docs/` | Present and accurate |
