# AI Usage Log — Dellivery NDR Rescue

This log documents both (a) AI models used inside the application runtime and (b) AI engineering assistance used during development.

## 1. Runtime AI Architecture

- **Primary LLM (optional via `GEMINI_API_KEY`):** Google Gemini API (`gemini-3.5-flash-lite` default, configurable via `GEMINI_MODEL`).
  - Called via HTTPS REST (`httpx`) only on ambiguous free-text turns after deterministic policy gates.
  - **PII protection:** All inputs pass through `backend/app/pii.py:mask_pii_for_llm()` before hitting Gemini (masks phones, emails, street address prefixes, known address lines, pincodes, and secrets/tokens).
  - **Cost tracking:** Every Gemini call writes token counts, latency, SHA-256 hash of masked prompt (never raw PII), and estimated INR cost into the `ai_usage_logs` table so the Operations Console reports real **AI cost per rescued shipment** (target < ₹10).
- **Deterministic Policy & Multilingual Engine (`backend/app/agent/`):**
  - Handles `STOP`, abuse, discount/refund refusal, off-topic redirect, date/Sunday rules, pincode validation, structured slot extraction, and localized English/Hindi/Hinglish/Tamil templates at ₹0 token cost.
  - Guarantees 100% deterministic compliance even when `GEMINI_API_KEY` is unavailable or returns errors.

## 2. Development Assistance Log

- **Assistant:** Antigravity (Google Deepmind agentic coding assistant).
- **Activities:**
  - Inspected the official pilot pack (`client_brief.md`, `kickoff_transcript.md`, `ndr_events.jsonl`, `sample_conversations.jsonl`) and official TMS sandbox docs.
  - Designed and implemented the FastAPI backend, reusable idempotent TMS client, PII masker, hybrid multilingual orchestrator, automated eval endpoints, pytest suite, and 300-case eval harness.
  - Built the React + Vite + TypeScript + Tailwind CSS Operations Console and standalone Customer Rescue Chat UI.
  - Debugged Unicode word-boundary (`\b`) issues affecting Hindi/Tamil combining marks (`ँ`, `்`, `ி`, `ு`) discovered via the 300-case eval harness, and fixed Hinglish opt-out coverage (`CONV242`).
  - Enforced strict security hygiene: avoided executing destructive write probes against seeded sandbox shipments, removed hardcoded sandbox keys from commands/code, and stored all credentials solely in environment variables.

## 3. Review pass (27 Dec 2026)

- **Assistant:** Claude (Anthropic).
- Reviewed the existing code, reproduced and fixed consent parsing, word-matching, access-control, opt-out and retired-model bugs, and added regression tests. No live TMS or Gemini calls were made.
