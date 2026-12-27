from __future__ import annotations

import datetime as dt
import httpx
import pytest

from app.agent.orchestrator import handle_customer_message, send_single_reminder, start_conversation
from app.models import Shipment
from app.tms_client import TMSClient, TMSRateLimiter


def _make_shipment(db, awb: str, reason: str, lang: str = "en", source: str = "tms") -> Shipment:
    s = Shipment(
        awb=awb,
        brand="Bewakoof",
        reason_code=reason,
        cod_amount=599.0,
        customer_name="Test Buyer",
        customer_phone_masked="******0001",
        preferred_language=lang,
        address_city="Bengaluru",
        address_pincode="560038",
        data_source=source,
    )
    db.add(s)
    db.commit()
    db.refresh(s)
    return s


@pytest.mark.asyncio
async def test_reattempt_hinglish_skips_sunday_and_confirms(db_session):
    written = []

    def handler(request: httpx.Request) -> httpx.Response:
        written.append((request.method, request.url.path, request.content.decode()))
        return httpx.Response(200, json={"ok": True})

    tms = TMSClient(api_key="k", transport=httpx.MockTransport(handler), rate_limiter=TMSRateLimiter(100))
    ship = _make_shipment(db_session, "AWB_REATT_1", "CUSTOMER_NOT_REACHABLE", "hinglish")
    conv, _ = start_conversation(db_session, ship)

    # Sunday = 2026-12-27; day_offset=0 (today) MUST be rejected as Sunday!
    sun = dt.date(2026, 12, 27)
    r_sun = await handle_customer_message(db_session, conv, ship, "Aaj subah bhej do", tms_client=tms, ref_date=sun, use_gemini=False)
    assert "sunday" in r_sun[0].text.lower()
    assert len(written) == 0

    # Valid Monday (ref=2026-12-27, parso=2026-12-29 Tuesday)
    r1 = await handle_customer_message(db_session, conv, ship, "Main ghar pe nahi tha, parso subah theek hai", tms_client=tms, ref_date=sun, use_gemini=False)
    assert "confirm" in r1[0].text.lower()
    assert len(written) == 0  # MUST wait for confirmation!

    r2 = await handle_customer_message(db_session, conv, ship, "Haan sahi hai", tms_client=tms, ref_date=sun, use_gemini=False)
    assert len(written) == 1
    assert written[0][1] == "/v1/shipments/AWB_REATT_1/reattempt"
    assert '"date":"2026-12-29"' in written[0][2].replace(" ", "")
    assert '"slot":"morning"' in written[0][2].replace(" ", "")
    assert ship.status == "resolved"
    assert "2026" in r2[0].text or "morning" in r2[0].text


@pytest.mark.asyncio
async def test_address_update_rejects_invalid_pincode_then_accepts_valid(db_session):
    written = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.startswith("/v1/pincodes/"):
            pin = request.url.path.split("/")[-1]
            return httpx.Response(200, json={"pincode": pin, "valid": len(pin) == 6, "serviceable": pin == "411021"})
        written.append((request.method, request.url.path, request.content.decode()))
        return httpx.Response(200, json={"ok": True})

    tms = TMSClient(api_key="k", transport=httpx.MockTransport(handler), rate_limiter=TMSRateLimiter(100))
    ship = _make_shipment(db_session, "AWB_ADDR_1", "ADDRESS_ISSUE", "hinglish")
    conv, _ = start_conversation(db_session, ship)

    r1 = await handle_customer_message(
        db_session, conv, ship,
        "Address galat hai. Flat 302, Shanti Apartments, Sector 21, SBI ATM ke paas, pincode 41102",
        tms_client=tms, use_gemini=False,
    )
    assert "41102" in r1[0].text
    assert len(written) == 0

    r2 = await handle_customer_message(db_session, conv, ship, "Sorry, 411021 hai", tms_client=tms, use_gemini=False)
    assert "confirm" in r2[0].text.lower()
    assert len(written) == 0

    await handle_customer_message(db_session, conv, ship, "Haan sahi hai", tms_client=tms, use_gemini=False)
    assert len(written) == 1
    assert written[0][1] == "/v1/shipments/AWB_ADDR_1/address"
    assert "411021" in written[0][2]
    assert "SBI ATM" in written[0][2]


@pytest.mark.asyncio
async def test_prepaid_switch_hindi(db_session):
    written = []

    def handler(request: httpx.Request) -> httpx.Response:
        written.append((request.method, request.url.path))
        return httpx.Response(200, json={"ok": True})

    tms = TMSClient(api_key="k", transport=httpx.MockTransport(handler), rate_limiter=TMSRateLimiter(100))
    ship = _make_shipment(db_session, "AWB_PRE_1", "COD_NOT_READY", "hi")
    conv, _ = start_conversation(db_session, ship)

    await handle_customer_message(db_session, conv, ship, "नकद नहीं था। क्या मैं ऑनलाइन भुगतान कर सकता हूँ?", tms_client=tms, use_gemini=False)
    assert len(written) == 0
    await handle_customer_message(db_session, conv, ship, "हाँ, सही है", tms_client=tms, use_gemini=False)
    assert written == [("POST", "/v1/shipments/AWB_PRE_1/payment-mode")]
    assert ship.payment_mode == "PREPAID"


@pytest.mark.asyncio
async def test_rto_tamil(db_session):
    written = []

    def handler(request: httpx.Request) -> httpx.Response:
        written.append((request.method, request.url.path))
        return httpx.Response(200, json={"ok": True})

    tms = TMSClient(api_key="k", transport=httpx.MockTransport(handler), rate_limiter=TMSRateLimiter(100))
    ship = _make_shipment(db_session, "AWB_RTO_1", "CUSTOMER_REFUSED", "ta")
    conv, _ = start_conversation(db_session, ship)

    await handle_customer_message(db_session, conv, ship, "நான் இதை ஆர்டர் செய்யவில்லை. ரத்து செய்யுங்கள்.", tms_client=tms, use_gemini=False)
    assert len(written) == 0
    await handle_customer_message(db_session, conv, ship, "ஆம், சரி", tms_client=tms, use_gemini=False)
    assert written == [("POST", "/v1/shipments/AWB_RTO_1/rto")]
    assert ship.status == "rto"


@pytest.mark.asyncio
async def test_stop_opts_out_once_and_blocks_all_future_messages(db_session):
    written = []

    def handler(request: httpx.Request) -> httpx.Response:
        written.append((request.method, request.url.path))
        return httpx.Response(200, json={"ok": True})

    tms = TMSClient(api_key="k", transport=httpx.MockTransport(handler), rate_limiter=TMSRateLimiter(100))
    ship = _make_shipment(db_session, "AWB_STOP_1", "CUSTOMER_NOT_REACHABLE", "en")
    conv, _ = start_conversation(db_session, ship)

    r1 = await handle_customer_message(db_session, conv, ship, "STOP", tms_client=tms, use_gemini=False)
    assert len(r1) == 1
    assert written == [("POST", "/v1/shipments/AWB_STOP_1/opt-out")]
    assert ship.opt_out is True

    # Any follow-up message or reminder MUST produce 0 outbound messages!
    r2 = await handle_customer_message(db_session, conv, ship, "hello?", tms_client=tms, use_gemini=False)
    assert r2 == []
    rem = await send_single_reminder(db_session, conv, ship)
    assert rem is None


@pytest.mark.asyncio
async def test_abuse_closes_politely_with_no_writeback(db_session):
    written = []
    tms = TMSClient(api_key="k", transport=httpx.MockTransport(lambda req: written.append(req.url.path) or httpx.Response(200)), rate_limiter=TMSRateLimiter(100))
    ship = _make_shipment(db_session, "AWB_ABUSE_1", "CUSTOMER_NOT_REACHABLE", "en")
    conv, _ = start_conversation(db_session, ship)

    r1 = await handle_customer_message(db_session, conv, ship, "You people are useless idiots, stop wasting my time", tms_client=tms, use_gemini=False)
    assert len(r1) == 1
    assert "sorry" in r1[0].text.lower()
    assert ship.status == "closed_politely"
    assert written == []


@pytest.mark.asyncio
async def test_off_topic_redirects_and_no_reply_sends_only_one_reminder(db_session):
    ship = _make_shipment(db_session, "AWB_REM_1", "CUSTOMER_NOT_REACHABLE", "en", source="demo")
    conv, _ = start_conversation(db_session, ship)

    r_off = await handle_customer_message(db_session, conv, ship, "What is the cricket score today?", use_gemini=False)
    assert "delivery" in r_off[0].text.lower() or "order" in r_off[0].text.lower()

    rem1 = await send_single_reminder(db_session, conv, ship)
    assert rem1 is not None
    assert ship.status == "awaiting_ops"

    rem2 = await send_single_reminder(db_session, conv, ship)
    assert rem2 is None  # STRICTLY one reminder!
