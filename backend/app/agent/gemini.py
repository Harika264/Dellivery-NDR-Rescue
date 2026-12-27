from __future__ import annotations

import hashlib
import json
import logging
import time
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import AIUsageLog
from app.pii import mask_pii_for_llm

logger = logging.getLogger("app.agent.gemini")


def _estimate_cost_inr(input_tokens: int, output_tokens: int) -> float:
    settings = get_settings()
    return round(
        (input_tokens / 1_000_000) * settings.GEMINI_INPUT_COST_INR_PER_1M
        + (output_tokens / 1_000_000) * settings.GEMINI_OUTPUT_COST_INR_PER_1M,
        6,
    )


def log_ai_usage(
    db: Session | None,
    *,
    conversation_id: str | None,
    provider: str,
    model: str,
    input_tokens: int,
    output_tokens: int,
    latency_ms: int,
    masked_prompt: str,
) -> None:
    if db is None:
        return
    prompt_sha = hashlib.sha256(masked_prompt.encode("utf-8")).hexdigest()
    entry = AIUsageLog(
        conversation_id=conversation_id,
        provider=provider,
        model=model,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        estimated_cost_inr=_estimate_cost_inr(input_tokens, output_tokens),
        latency_ms=latency_ms,
        prompt_sha256=prompt_sha,
        pii_masked=True,
    )
    db.add(entry)
    db.commit()


async def classify_with_gemini(
    *,
    customer_text: str,
    reason_code: str,
    language: str,
    conversation_id: str | None = None,
    known_phones: tuple[str, ...] = (),
    known_addresses: tuple[str, ...] = (),
    db: Session | None = None,
) -> dict[str, Any] | None:
    """
    Call Gemini REST API with PII-masked text to extract structured intent & polite phrasing.
    Returns None cleanly if GEMINI_API_KEY is unset or call fails (caller falls back to
    deterministic parser & templates).
    """
    settings = get_settings()
    if not settings.GEMINI_API_KEY:
        return None

    masked_text = mask_pii_for_llm(
        customer_text,
        known_phones=known_phones,
        known_addresses=known_addresses,
    )

    system_prompt = (
        "You are a delivery rescue classifier for Dellivery (Indian D2C COD orders). "
        "NEVER promise refunds, discounts, or free delivery. "
        "Respect STOP opt-out immediately. Respond strictly with valid JSON matching: "
        '{"intent":"reattempt|address_update|prepaid|rto|opt_out|abuse|no_promise|off_topic|confirm_yes|confirm_no|unclear",'
        '"language":"en|hi|hinglish|ta",'
        '"day_offset":null_or_0_to_3,'
        '"slot":null_or_morning_afternoon_evening,'
        '"rto_reason":null_or_string}. '
        "Note: Do NOT include phone numbers or addresses."
    )
    user_prompt = f"NDR reason: {reason_code}\nCurrent language: {language}\nCustomer message (PII masked): {masked_text}"
    prompt_for_hash = f"{system_prompt}\n{user_prompt}"

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.GEMINI_MODEL}:generateContent"
    payload = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {
            "temperature": 0.1,
            "responseMimeType": "application/json",
            "maxOutputTokens": 200,
        },
    }

    t0 = time.monotonic()
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(
                url,
                params={"key": settings.GEMINI_API_KEY},
                json=payload,
            )
        latency_ms = int((time.monotonic() - t0) * 1000)
        if resp.status_code != 200:
            logger.warning("Gemini API returned HTTP %d; falling back to deterministic parser", resp.status_code)
            return None
        data = resp.json()
        usage = data.get("usageMetadata") or {}
        in_tok = int(usage.get("promptTokenCount") or 0)
        out_tok = int(usage.get("candidatesTokenCount") or 0) + int(usage.get("thoughtsTokenCount") or 0)
        log_ai_usage(
            db,
            conversation_id=conversation_id,
            provider="gemini",
            model=settings.GEMINI_MODEL,
            input_tokens=in_tok,
            output_tokens=out_tok,
            latency_ms=latency_ms,
            masked_prompt=prompt_for_hash,
        )
        text = (
            data.get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [{}])[0]
            .get("text", "{}")
        )
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except Exception as exc:
        logger.warning("Gemini call skipped due to %s; falling back to deterministic engine", type(exc).__name__)
        return None
