from __future__ import annotations

from app.config import get_settings


def _login_token(client) -> str:
    s = get_settings()
    r = client.post("/api/auth/login", json={"email": s.DEMO_ADMIN_EMAIL, "password": s.DEMO_ADMIN_PASSWORD})
    assert r.status_code == 200
    return r.json()["access_token"]


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_ops_auth_and_shipments_filters_and_takeover(client):
    # Unauthenticated request rejected
    assert client.get("/api/shipments").status_code == 401

    token = _login_token(client)
    h = {"Authorization": f"Bearer {token}"}

    # List & search by AWB
    r_all = client.get("/api/shipments", headers=h)
    assert r_all.status_code == 200
    assert r_all.json()["total"] >= 10
    assert all(item["data_source"] == "demo" for item in r_all.json()["items"])

    r_search = client.get("/api/shipments?search=DLVDEMO100001", headers=h)
    assert r_search.status_code == 200
    assert r_search.json()["total"] == 1
    assert r_search.json()["items"][0]["awb"] == "DLVDEMO100001"

    r_filter = client.get("/api/shipments?reason_code=ADDRESS_ISSUE", headers=h)
    assert r_filter.status_code == 200
    assert all(i["reason_code"] == "ADDRESS_ISSUE" for i in r_filter.json()["items"])

    # Metrics
    m = client.get("/api/metrics", headers=h)
    assert m.status_code == 200
    mdata = m.json()
    assert mdata["demo_shipments"] >= 10
    assert mdata["tms_shipments"] == 0
    assert mdata["rescued_percentage"] > 0
    assert mdata["avg_time_to_resolve_minutes"] is not None

    # Takeover + Ops message + Timeline
    r_to = client.post("/api/shipments/DLVDEMO100007/takeover", headers=h)
    assert r_to.status_code == 200
    assert r_to.json()["human_takeover"] is True

    r_msg = client.post("/api/shipments/DLVDEMO100007/ops-message", headers=h, json={"text": "Hi, this is Ops calling to help."})
    assert r_msg.status_code == 200

    r_det = client.get("/api/shipments/DLVDEMO100007", headers=h)
    assert r_det.status_code == 200
    event_types = [e["event_type"] for e in r_det.json()["events"]]
    assert "human_takeover_started" in event_types
    assert "ops_message_sent" in event_types
    # Full raw address must be masked in detail response
    assert "B-17" not in r_det.json()["address_line1_masked"]


def test_webhook_ingests_as_tms_source_separate_from_demo(client):
    token = _login_token(client)
    h = {"Authorization": f"Bearer {token}"}

    r = client.post(
        "/api/webhooks/tms?token=test-webhook-secret",
        json={
            "event": "ndr.created",
            "data": {
                "awb": "DLVWEBHOOK9001",
                "ndr_id": "NDRWH9001",
                "brand": "boAt",
                "reason_code": "CUSTOMER_NOT_REACHABLE",
                "cod_amount": 999,
                "customer": {"name": "Meera", "phone": "9876543210"},
                "address": {"line1": "22 MG Road", "city": "Bengaluru", "pincode": "560001"},
            },
        },
    )
    assert r.status_code == 200
    assert r.json()["accepted"] is True

    tms_only = client.get("/api/shipments?data_source=tms", headers=h).json()
    assert tms_only["total"] == 1
    assert tms_only["items"][0]["awb"] == "DLVWEBHOOK9001"
    assert tms_only["items"][0]["customer_phone_masked"] == "******3210"
