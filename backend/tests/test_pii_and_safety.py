from __future__ import annotations

import logging
from app.pii import PIIRedactingLogFilter, mask_pii_for_llm, mask_phone_display, sanitize_log_text
from app.agent.policy import is_abusive, is_discount_or_refund_request, is_stop_request, sanitize_outbound_reply


def test_mask_pii_redacts_phones_emails_addresses_pincodes_and_keys():
    raw = (
        "Call me on +91 98765 43210 or 9167021521, email raj.k@example.com. "
        "Address is Flat 302, Shanti Apartments, Sector 21, pincode 560038. "
        "Bearer tms_1234567890abcdef"
    )
    masked = mask_pii_for_llm(raw, known_phones=("9167021521",), known_addresses=("Shanti Apartments",))
    assert "98765" not in masked
    assert "9167021521" not in masked
    assert "raj.k@example.com" not in masked
    assert "Flat 302" not in masked
    assert "560038" not in masked
    assert "tms_1234567890abcdef" not in masked
    assert "[PHONE]" in masked
    assert "[EMAIL]" in masked
    assert "[ADDRESS]" in masked
    assert "[PINCODE]" in masked


def test_phone_display_masking():
    assert mask_phone_display("9876543210") == "******3210"
    assert mask_phone_display(None) == "******"


def test_log_filter_scrubs_phone_and_secrets():
    f = PIIRedactingLogFilter()
    rec = logging.LogRecord("app", logging.INFO, "", 0, "Contacted 9876543210 with key tms_abcdef123456", (), None)
    assert f.filter(rec) is True
    assert "9876543210" not in rec.msg
    assert "tms_abcdef123456" not in rec.msg


def test_log_filter_preserves_uvicorn_access_formatting_and_redacts_pii():
    from uvicorn.logging import AccessFormatter

    f = PIIRedactingLogFilter()
    formatter = AccessFormatter(fmt='%(client_addr)s - "%(request_line)s" %(status_code)s', use_colors=False)
    rec = logging.LogRecord(
        "uvicorn.access",
        logging.INFO,
        "",
        0,
        '%s - "%s %s HTTP/%s" %d',
        ("127.0.0.1:55584", "GET", "/api/health?phone=9876543210&key=tms_abcdef123456&email=a@b.com", "1.1", 200),
        None,
    )
    assert f.filter(rec) is True
    assert isinstance(rec.args, tuple) and len(rec.args) == 5
    formatted = formatter.formatMessage(rec)
    assert "200" in formatted
    assert "/api/health" in formatted
    assert "9876543210" not in formatted
    assert "tms_abcdef123456" not in formatted
    assert "a@b.com" not in formatted


def test_stop_and_abuse_and_discount_detection():
    assert is_stop_request("STOP")
    assert is_stop_request("stop messaging me")
    assert is_stop_request("நிறுத்து")
    assert is_abusive("You people are useless idiots, stop wasting my time")
    assert is_abusive("Pagal ho kya, baar baar message kyun")
    assert is_discount_or_refund_request("Discount do toh le lunga")
    assert is_discount_or_refund_request("Give me a refund first")


def test_outbound_sanitizer_blocks_discount_and_refund_promises():
    bad = "Sure, we will give you a 10% discount and a guaranteed refund!"
    clean = sanitize_outbound_reply(bad, "en")
    assert "10%" not in clean
    assert "cannot promise" in clean.lower()
