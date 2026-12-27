from __future__ import annotations

import datetime as dt
import re
import logging
from typing import Iterable

# Matches Indian phone numbers with optional +91 / 91 / 0 prefix and separators
_PHONE_RE = re.compile(
    r"(?<!\d)(?:\+?91[\s\-]?)?[6-9]\d{4}[\s\-]?\d{5}(?!\d)"
    r"|(?<!\d)\+?\d{10,13}(?!\d)"
)

_EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")

# Matches explicit TMS / Bearer tokens so secrets can never leak into logs
_SECRET_RE = re.compile(
    r"(Bearer\s+)[A-Za-z0-9._\-]+|\b(tms_[A-Za-z0-9]{8,})\b|\b(AIza[A-Za-z0-9_\-]{20,})\b",
    re.IGNORECASE,
)

# Heuristic street/house address patterns for masking free-text messages before Gemini
_ADDRESS_PREFIX_RE = re.compile(
    r"\b(?:flat|house|h\.?\s*no\.?|plot|door|apt|apartment|building|bldg|floor|street|st\.?|road|rd\.?|lane|sector|cross|block|colony|nagar|extension|ext\.?|society|enclave|villa|phase)\b[^,\n]{0,60}",
    re.IGNORECASE,
)

_PINCODE_6_RE = re.compile(r"(?<!\d)[1-9]\d{5}(?!\d)")


def mask_phone_display(phone: str | None) -> str:
    if not phone:
        return "******"
    digits = re.sub(r"\D", "", phone)
    if len(digits) < 4:
        return "******"
    return f"{'*' * (len(digits) - 4)}{digits[-4:]}"


def mask_address_display(line1: str | None, city: str | None = None, pincode: str | None = None) -> str:
    parts = []
    if line1:
        parts.append("[REDACTED ADDRESS]")
    if city:
        parts.append(city)
    if pincode:
        parts.append(f"***{pincode[-3:]}" if len(pincode) >= 3 else "***")
    return ", ".join(parts) if parts else "[REDACTED]"


def mask_pii_for_llm(
    text: str,
    known_phones: Iterable[str] = (),
    known_addresses: Iterable[str] = (),
) -> str:
    """Mask PII before sending any prompt to Gemini or external AI providers."""
    if not text:
        return text

    masked = text

    # Exact redaction for known customer values first
    for ph in known_phones:
        if not ph:
            continue
        digits = re.sub(r"\D", "", ph)
        if ph in masked:
            masked = masked.replace(ph, "[PHONE]")
        if len(digits) >= 10 and digits[-10:] in masked:
            masked = masked.replace(digits[-10:], "[PHONE]")

    for addr in known_addresses:
        if addr and len(addr.strip()) >= 6:
            masked = re.sub(re.escape(addr.strip()), "[ADDRESS]", masked, flags=re.IGNORECASE)

    # General regex redaction
    masked = _SECRET_RE.sub(lambda m: f"{m.group(1)}[SECRET]" if m.group(1) else "[SECRET]", masked)
    masked = _EMAIL_RE.sub("[EMAIL]", masked)
    masked = _PHONE_RE.sub("[PHONE]", masked)
    masked = _ADDRESS_PREFIX_RE.sub("[ADDRESS]", masked)
    # Keep 6-digit pincode ONLY when NOT part of a phone (phone already masked above)
    # Mask pincode when building Gemini prompt so full location is not exposed in AI logs
    masked = _PINCODE_6_RE.sub("[PINCODE]", masked)
    return masked


_QUERY_SECRET_RE = re.compile(r"([?&](?:token|key)=)[^&\s\"]+")


def sanitize_log_text(text: str) -> str:
    """Scrub phones, emails, tokens, and explicit address patterns from log messages."""
    if not text:
        return text
    text = _QUERY_SECRET_RE.sub(r"\1[REDACTED]", text)
    cleaned = _SECRET_RE.sub(lambda m: f"{m.group(1)}[REDACTED]" if m.group(1) else "[REDACTED]", text)
    cleaned = _EMAIL_RE.sub("[EMAIL]", cleaned)
    cleaned = _PHONE_RE.sub("[PHONE]", cleaned)
    cleaned = _ADDRESS_PREFIX_RE.sub("[ADDRESS]", cleaned)
    return cleaned


class PIIRedactingLogFilter(logging.Filter):
    """Logging filter that ensures customer phone numbers, addresses, and API keys never hit logs."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            # Preserve uvicorn.access 5-tuple args so AccessFormatter can unpack cleanly,
            # while still redacting PII/secrets in every string argument and message template.
            if (
                record.name == "uvicorn.access"
                and isinstance(record.args, tuple)
                and len(record.args) == 5
            ):
                if isinstance(record.msg, str):
                    record.msg = sanitize_log_text(record.msg)
                record.args = tuple(
                    sanitize_log_text(arg) if isinstance(arg, str) else arg
                    for arg in record.args
                )
                return True

            if record.name == "uvicorn.access" and isinstance(record.args, dict):
                if isinstance(record.msg, str):
                    record.msg = sanitize_log_text(record.msg)
                record.args = {
                    k: (sanitize_log_text(v) if isinstance(v, str) else v)
                    for k, v in record.args.items()
                }
                return True

            msg = record.getMessage()
            record.msg = sanitize_log_text(msg)
            record.args = ()
        except Exception:
            pass
        return True


def install_pii_log_filter() -> None:
    root = logging.getLogger()
    if not any(isinstance(f, PIIRedactingLogFilter) for f in root.filters):
        root.addFilter(PIIRedactingLogFilter())
    for name in ("uvicorn", "uvicorn.access", "uvicorn.error", "httpx", "app"):
        lg = logging.getLogger(name)
        if not any(isinstance(f, PIIRedactingLogFilter) for f in lg.filters):
            lg.addFilter(PIIRedactingLogFilter())


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)
