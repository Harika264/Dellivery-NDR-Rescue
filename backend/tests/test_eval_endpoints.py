from __future__ import annotations

import httpx

from app.config import get_settings
from app.routers import eval as eval_router
from app.tms_client import TMSClient, TMSRateLimiter


def test_eval_endpoints_exact_schema_and_writeback(client, monkeypatch):
    writes = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET" and request.url.path == "/v1/shipments/AWB_EVAL_1":
            return httpx.Response(
                200,
                json={
                    "awb": "AWB_EVAL_1",
                    "brand": "Plum",
                    "reason_code": "COD_NOT_READY",
                    "payment_mode": "COD",
                    "cod_amount": 599,
                    "customer": {"name": "Asha", "phone": "9999900001", "preferred_language": "en"},
                    "address": {"line1": "12 Main Rd", "city": "Mumbai", "pincode": "400001"},
                },
            )
        if request.method == "GET" and request.url.path == "/v1/ndr":
            return httpx.Response(200, json={"data": [], "next_page": None})
        if request.method == "POST":
            writes.append((request.url.path, request.headers.get("Idempotency-Key")))
            return httpx.Response(200, json={"ok": True})
        return httpx.Response(404)

    monkeypatch.setattr(
        eval_router,
        "_tms_client_factory",
        lambda api_key: TMSClient(
            api_key=api_key,
            transport=httpx.MockTransport(handler),
            rate_limiter=TMSRateLimiter(100),
        ),
    )

    # 1. Start eval conversation
    r1 = client.post("/api/eval/conversations", json={"awb": "AWB_EVAL_1", "tms_api_key": "ephemeral-eval-key"})
    assert r1.status_code == 200
    body1 = r1.json()
    assert set(body1.keys()) == {"conversation_id", "messages"}
    assert isinstance(body1["messages"], list) and len(body1["messages"]) >= 1
    assert set(body1["messages"][0].keys()) == {"text"}

    conv_id = body1["conversation_id"]

    # 2. Customer asks to pay online
    r2 = client.post(f"/api/eval/conversations/{conv_id}/messages", json={"text": "Can I pay online instead?"})
    assert r2.status_code == 200
    body2 = r2.json()
    assert set(body2.keys()) == {"messages"}
    assert writes == []  # Confirmation step required first!

    # 3. Customer confirms -> MUST complete TMS write-back before returning!
    r3 = client.post(f"/api/eval/conversations/{conv_id}/messages", json={"text": "Yes, correct"})
    assert r3.status_code == 200
    assert len(writes) == 1
    assert writes[0][0] == "/v1/shipments/AWB_EVAL_1/payment-mode"
    assert writes[0][1] is not None


def test_eval_endpoints_disabled_when_flag_false(client, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "ENABLE_EVAL_ENDPOINTS", False)
    r = client.post("/api/eval/conversations", json={"awb": "AWB_X", "tms_api_key": "k"})
    assert r.status_code == 404
