from __future__ import annotations

import json
import httpx
import pytest

from app.tms_client import TMSClient, TMSPermanentError, TMSRateLimiter


@pytest.mark.asyncio
async def test_retry_on_intermittent_500_with_backoff():
    calls = 0
    sleeps = []

    async def fake_sleep(delay: float):
        sleeps.append(delay)

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls < 3:
            return httpx.Response(500, json={"error": "flaky"})
        return httpx.Response(200, json={"awb": "AWB123", "status": "open"})

    client = TMSClient(
        api_key="test-key",
        transport=httpx.MockTransport(handler),
        rate_limiter=TMSRateLimiter(max_per_minute=100),
        base_backoff_seconds=0.1,
        sleep_fn=fake_sleep,
        max_retries=4,
    )
    res = await client.get_shipment("AWB123")
    assert res["awb"] == "AWB123"
    assert calls == 3
    assert len(sleeps) == 2
    assert sleeps[1] >= sleeps[0] * 0.8  # exponential growth


@pytest.mark.asyncio
async def test_respects_429_retry_after_header():
    calls = 0
    sleeps = []

    async def fake_sleep(delay: float):
        sleeps.append(delay)

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(429, headers={"Retry-After": "1.5"}, json={"error": "rate_limit"})
        return httpx.Response(200, json={"pincode": "560038", "valid": True, "serviceable": True})

    client = TMSClient(
        api_key="test-key",
        transport=httpx.MockTransport(handler),
        rate_limiter=TMSRateLimiter(max_per_minute=100),
        sleep_fn=fake_sleep,
    )
    res = await client.check_pincode("560038")
    assert res["serviceable"] is True
    assert sleeps == [1.5]


@pytest.mark.asyncio
async def test_pagination_fetches_all_pages_until_next_page_null():
    pages_seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        page = int(request.url.params["page"])
        pages_seen.append(page)
        if page == 1:
            return httpx.Response(200, json={"data": [{"awb": "A1"}, {"awb": "A2"}], "page": 1, "per_page": 2, "next_page": 2})
        if page == 2:
            return httpx.Response(200, json={"data": [{"awb": "A3"}], "page": 2, "per_page": 2, "next_page": None})
        return httpx.Response(404)

    client = TMSClient(
        api_key="test-key",
        transport=httpx.MockTransport(handler),
        rate_limiter=TMSRateLimiter(max_per_minute=100),
    )
    items = await client.list_all_ndrs(per_page=2)
    assert [i["awb"] for i in items] == ["A1", "A2", "A3"]
    assert pages_seen == [1, 2]


@pytest.mark.asyncio
async def test_lost_response_retries_same_idempotency_key_and_prevents_duplicates(db_session):
    """
    Simulate: POST succeeds on server, HTTP response drops (ReadTimeout).
    Client MUST retry with the EXACT SAME Idempotency-Key.
    Then a subsequent call with same payload MUST hit local cache (no extra HTTP call).
    """
    seen_keys = []
    server_store: dict[str, dict] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        idem = request.headers.get("Idempotency-Key")
        assert idem, "Idempotency-Key header is mandatory on write calls"
        seen_keys.append(idem)
        if len(seen_keys) == 1:
            # Server applied write, then TCP response dropped!
            server_store[idem] = json.loads(request.content.decode())
            raise httpx.ReadTimeout("simulated dropped response")
        # Server deduplicates by Idempotency-Key
        return httpx.Response(200, json={"ok": True, "deduped": idem in server_store})

    async def no_sleep(_d: float):
        return None

    client = TMSClient(
        api_key="test-key",
        transport=httpx.MockTransport(handler),
        rate_limiter=TMSRateLimiter(max_per_minute=100),
        sleep_fn=no_sleep,
    )
    first = await client.schedule_reattempt("AWB900", "2026-12-28", "morning", "confirmed", db=db_session)
    assert first["idempotent_replay"] is False
    assert len(seen_keys) == 2
    assert seen_keys[0] == seen_keys[1]  # EXACT SAME KEY replayed!
    assert len(server_store) == 1

    # Second call with identical action + payload MUST hit local cache (0 extra HTTP calls)
    second = await client.schedule_reattempt("AWB900", "2026-12-28", "morning", "confirmed", db=db_session)
    assert second["idempotent_replay"] is True
    assert len(seen_keys) == 2  # No third HTTP call!


@pytest.mark.asyncio
async def test_permanent_400_is_not_retried(db_session):
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(400, json={"error": "invalid_date"})

    client = TMSClient(
        api_key="test-key",
        transport=httpx.MockTransport(handler),
        rate_limiter=TMSRateLimiter(max_per_minute=100),
    )
    with pytest.raises(TMSPermanentError):
        await client.schedule_reattempt("AWB400", "2026-12-27", "morning", "sun", db=db_session)
    assert calls == 1


@pytest.mark.asyncio
async def test_rate_limiter_enforces_window():
    limiter = TMSRateLimiter(max_per_minute=2, window_seconds=0.25)
    import time
    t0 = time.monotonic()
    await limiter.acquire("k1")
    await limiter.acquire("k1")
    await limiter.acquire("k1")  # must wait for window to slide
    elapsed = time.monotonic() - t0
    assert elapsed >= 0.22
