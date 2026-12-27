import pytest

from app.agent.parser import detect_intent_deterministic, parse_confirmation, parse_day_offset, parse_slot
from app.agent.policy import is_discount_or_refund_request, is_off_topic
from app.models import Shipment


@pytest.mark.parametrize("text", ["ok no, cancel it", "yes but not tomorrow", "ok wait", "haan nahi chahiye"])
def test_mixed_reply_is_not_consent(text):
    assert parse_confirmation(text) != "yes"


@pytest.mark.parametrize("text", ["yes", "Yes, correct", "Haan sahi hai", "ok confirmed", "हाँ, सही है", "ஆம், சரி"])
def test_plain_yes_is_consent(text):
    assert parse_confirmation(text) == "yes"


def test_words_are_not_matched_inside_other_words():
    assert parse_slot("I am not at home") is None
    assert parse_day_offset("Kalyan Nagar") == (None, False)
    assert not is_off_topic("the pincode does not match")
    assert not is_discount_or_refund_request("near the post offer office")


def test_reschedule_on_address_issue_is_not_read_as_address():
    assert detect_intent_deterministic("tomorrow evening", "ADDRESS_ISSUE")["intent"] == "reattempt"


def _make_tms(db):
    db.add(Shipment(awb="TMS1", reason_code="CUSTOMER_NOT_REACHABLE", data_source="tms"))
    db.commit()


def test_anonymous_cannot_see_tms_shipments(client, db_session):
    _make_tms(db_session)
    assert "TMS1" not in [s["awb"] for s in client.get("/api/chat/available-shipments").json()]
    assert client.post("/api/chat/start", json={"awb": "TMS1"}).status_code == 404


def test_webhook_rejects_unauthenticated(client):
    r = client.post("/api/webhooks/tms", json={"awb": "FAKE1"})
    assert r.status_code == 401


def test_desk_lead_cannot_run_admin_sync(client):
    login = client.post("/api/auth/login", json={"email": "desk@dellivery.demo", "password": "ChangeMeDesk!2026"})
    headers = {"Authorization": "Bearer " + login.json()["access_token"]}
    assert client.post("/api/sync", headers=headers).status_code == 403


def test_no_message_after_opt_out(db_session):
    from app.agent.orchestrator import start_conversation

    ship = Shipment(awb="OPT1", reason_code="ADDRESS_ISSUE", opt_out=True)
    db_session.add(ship)
    db_session.commit()
    _, messages = start_conversation(db_session, ship, source="eval")
    assert messages == []


@pytest.mark.parametrize("text", ["please quit texting me", "mujhe msg mat bhejo", "मुझे संदेश मत भेजिए", "மெசேஜ் அனுப்ப வேண்டாம்"])
def test_more_ways_of_saying_stop(text):
    from app.agent.policy import is_stop_request

    assert is_stop_request(text)


def _headers(client, who="ops", password="ChangeMeOps!2026"):
    r = client.post("/api/auth/login", json={"email": f"{who}@dellivery.demo", "password": password})
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def test_brand_settings_are_admin_only_and_validated(client):
    desk = _headers(client, "desk", "ChangeMeDesk!2026")
    assert client.put("/api/brands/Plum", json={}, headers=desk).status_code == 403
    admin = _headers(client)
    bad = {"greetings": {"en": "Hi {name}, here is a discount"}}
    assert client.put("/api/brands/Plum", json=bad, headers=admin).status_code == 422
    assert client.put("/api/brands/Plum", json={"slots": ["morning"]}, headers=admin).status_code == 200
    assert client.get("/api/brands/Plum", headers=desk).json()["slots"] == ["morning"]


async def _say(db, settings, text):
    from app.agent.orchestrator import handle_customer_message, start_conversation
    from app.brand import save_brand_settings

    save_brand_settings(db, "B1", settings)
    ship = Shipment(awb="B1-AWB", brand="B1", reason_code="CUSTOMER_NOT_REACHABLE")
    db.add(ship)
    db.commit()
    conv, _ = start_conversation(db, ship)
    return conv, await handle_customer_message(db, conv, ship, text, use_gemini=False)


def test_brand_can_switch_off_a_slot(db_session):
    import asyncio
    from app.brand import BrandSettings

    _, replies = asyncio.run(_say(db_session, BrandSettings(slots=["morning"]), "tomorrow evening"))
    assert replies[0].intent == "slot_unavailable"


def test_exactly_one_automatic_reminder(db_session):
    import asyncio, datetime as dt
    from app.pii import utcnow
    from app.services.reminders import process_due_reminders
    from app.agent.orchestrator import start_conversation

    db_session.add(Shipment(awb="R1", reason_code="ADDRESS_ISSUE"))
    db_session.commit()
    conv, _ = start_conversation(db_session, db_session.get(Shipment, "R1"))
    later = utcnow() + dt.timedelta(days=2)
    asyncio.run(process_due_reminders(db_session, later))
    asyncio.run(process_due_reminders(db_session, later))
    db_session.refresh(conv)
    assert [m.intent for m in conv.messages].count("reminder") == 1
