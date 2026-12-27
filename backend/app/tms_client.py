from __future__ import annotations

import asyncio
import collections
import datetime as dt
import email.utils
import hashlib
import json
import logging
import random
import time
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import IdempotencyRecord
from app.pii import utcnow

logger = logging.getLogger("app.tms_client")


class TMSClientError(Exception):
    def __init__(self, message: str, status_code: int | None = None, body: Any = None):
        super().__init__(message)
        self.status_code = status_code
        self.body = body


class TMSPermanentError(TMSClientError):
    """4xx errors other than 429 that should not be retried."""


class TMSRateLimiter:
    """Async sliding-window rate limiter enforcing max N requests per 60s per API key."""

    def __init__(self, max_per_minute: int = 30, window_seconds: float = 60.0):
        self.max_per_minute = max(1, max_per_minute)
        self.window_seconds = window_seconds
        self._buckets: dict[str, collections.deque[float]] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    def _bucket_key(self, api_key: str) -> str:
        # Hash key so raw tokens are never stored as dict keys or logged
        return hashlib.sha256(api_key.encode("utf-8")).hexdigest()[:16]

    async def acquire(self, api_key: str) -> None:
        key = self._bucket_key(api_key)
        lock = self._locks.setdefault(key, asyncio.Lock())
        async with lock:
            dq = self._buckets.setdefault(key, collections.deque())
            while True:
                now = time.monotonic()
                cutoff = now - self.window_seconds
                while dq and dq[0] <= cutoff:
                    dq.popleft()
                if len(dq) < self.max_per_minute:
                    dq.append(now)
                    return
                wait_for = max(0.05, self.window_seconds - (now - dq[0]) + 0.02)
                logger.info("TMS rate limit reached (%s/min); sleeping %.2fs", self.max_per_minute, wait_for)
                await asyncio.sleep(wait_for)


# Process-wide shared limiter so all requests sharing an API key obey the 30 req/min limit
_shared_rate_limiter = TMSRateLimiter(max_per_minute=get_settings().TMS_RATE_LIMIT_PER_MIN)


def canonical_payload_hash(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def make_idempotency_key(awb: str, action: str, payload: dict[str, Any]) -> str:
    digest = canonical_payload_hash(payload)[:24]
    return f"dlv-{awb}-{action}-{digest}"


def _parse_retry_after(header_value: str | None) -> float | None:
    if not header_value:
        return None
    header_value = header_value.strip()
    try:
        return max(0.0, float(header_value))
    except ValueError:
        pass
    try:
        target = email.utils.parsedate_to_datetime(header_value)
        if target.tzinfo is None:
            target = target.replace(tzinfo=dt.timezone.utc)
        delta = (target - dt.datetime.now(dt.timezone.utc)).total_seconds()
        return max(0.0, delta)
    except Exception:
        return None


class TMSClient:
    """
    Reusable async client for the official Dellivery TMS API.

    Features:
    - Per-key sliding-window rate limiting (30 req/min default)
    - Exponential backoff with jitter for intermittent HTTP 5xx & network errors
    - Honors HTTP 429 Retry-After headers
    - Full pagination over GET /v1/ndr
    - Persistent Idempotency-Key tracking to prevent duplicate writes even if a
      write succeeds server-side and its HTTP response is lost
    """

    def __init__(
        self,
        api_key: str,
        base_url: str | None = None,
        max_retries: int | None = None,
        timeout_seconds: float | None = None,
        rate_limiter: TMSRateLimiter | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        base_backoff_seconds: float = 0.4,
        max_backoff_seconds: float = 10.0,
        sleep_fn=None,
    ):
        settings = get_settings()
        self.api_key = api_key
        self.base_url = (base_url or settings.TMS_BASE_URL).rstrip("/")
        self.max_retries = settings.TMS_MAX_RETRIES if max_retries is None else max_retries
        self.timeout_seconds = settings.TMS_TIMEOUT_SECONDS if timeout_seconds is None else timeout_seconds
        self.rate_limiter = rate_limiter or _shared_rate_limiter
        self.transport = transport
        self.base_backoff_seconds = base_backoff_seconds
        self.max_backoff_seconds = max_backoff_seconds
        self._sleep = sleep_fn or asyncio.sleep

    def _headers(self, idempotency_key: str | None = None) -> dict[str, str]:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        return headers

    def _backoff_delay(self, attempt: int) -> float:
        exp = min(self.max_backoff_seconds, self.base_backoff_seconds * (2 ** attempt))
        jitter = random.uniform(0.0, min(0.5, exp * 0.25))
        return exp + jitter

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
    ) -> tuple[int, Any]:
        if not self.api_key:
            raise TMSPermanentError("TMS_API_KEY is not configured", status_code=401)

        url = f"{self.base_url}{path}"
        last_exc: Exception | None = None

        async with httpx.AsyncClient(timeout=self.timeout_seconds, transport=self.transport) as client:
            for attempt in range(self.max_retries + 1):
                await self.rate_limiter.acquire(self.api_key)
                try:
                    resp = await client.request(
                        method,
                        url,
                        params=params,
                        json=json_body,
                        headers=self._headers(idempotency_key=idempotency_key),
                    )
                except (httpx.ConnectError, httpx.ReadTimeout, httpx.WriteTimeout, httpx.RemoteProtocolError, httpx.PoolTimeout) as exc:
                    last_exc = exc
                    if attempt >= self.max_retries:
                        raise TMSClientError(
                            f"TMS network failure on {method} {path} after {attempt + 1} attempts: {type(exc).__name__}"
                        ) from exc
                    delay = self._backoff_delay(attempt)
                    logger.warning(
                        "TMS transient network error (%s) on %s %s; retry %d/%d in %.2fs",
                        type(exc).__name__,
                        method,
                        path,
                        attempt + 1,
                        self.max_retries,
                        delay,
                    )
                    await self._sleep(delay)
                    continue

                if resp.status_code == 429:
                    if attempt >= self.max_retries:
                        raise TMSClientError(f"TMS rate limit exceeded on {method} {path}", status_code=429)
                    retry_after = _parse_retry_after(resp.headers.get("Retry-After"))
                    delay = retry_after if retry_after is not None else self._backoff_delay(attempt)
                    logger.warning("TMS 429 on %s %s; retrying in %.2fs", method, path, delay)
                    await self._sleep(delay)
                    continue

                if resp.status_code >= 500:
                    if attempt >= self.max_retries:
                        raise TMSClientError(
                            f"TMS HTTP {resp.status_code} on {method} {path} after {attempt + 1} attempts",
                            status_code=resp.status_code,
                            body=_safe_json_or_text(resp),
                        )
                    delay = self._backoff_delay(attempt)
                    logger.warning(
                        "TMS HTTP %d on %s %s; retry %d/%d in %.2fs",
                        resp.status_code,
                        method,
                        path,
                        attempt + 1,
                        self.max_retries,
                        delay,
                    )
                    await self._sleep(delay)
                    continue

                parsed = _safe_json_or_text(resp)
                if resp.status_code >= 400:
                    raise TMSPermanentError(
                        f"TMS HTTP {resp.status_code} on {method} {path}",
                        status_code=resp.status_code,
                        body=parsed,
                    )
                return resp.status_code, parsed

        raise TMSClientError(f"TMS request failed on {method} {path}: {last_exc}")

    # --- Read Endpoints (per official docs) ---
    async def list_ndr_page(
        self,
        *,
        status: str = "open",
        page: int = 1,
        per_page: int = 50,
        awb: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"status": status, "page": page, "per_page": per_page}
        if awb:
            params["awb"] = awb
        _, body = await self._request("GET", "/v1/ndr", params=params)
        return body if isinstance(body, dict) else {"data": [], "next_page": None}

    async def list_all_ndrs(self, *, status: str = "open", per_page: int = 50, max_pages: int = 100) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        page: int | None = 1
        seen_pages: set[int] = set()
        while page is not None and len(seen_pages) < max_pages:
            if page in seen_pages:
                break
            seen_pages.add(page)
            payload = await self.list_ndr_page(status=status, page=page, per_page=per_page)
            data = payload.get("data") or []
            results.extend(data)
            next_page = payload.get("next_page")
            page = int(next_page) if next_page is not None else None
        return results

    async def get_shipment(self, awb: str) -> dict[str, Any]:
        _, body = await self._request("GET", f"/v1/shipments/{awb}")
        return body if isinstance(body, dict) else {}

    async def check_pincode(self, pincode: str) -> dict[str, Any]:
        _, body = await self._request("GET", f"/v1/pincodes/{pincode}")
        return body if isinstance(body, dict) else {"pincode": pincode, "valid": False, "serviceable": False}

    # --- Idempotent Write Helper ---
    async def _idempotent_post(
        self,
        *,
        awb: str,
        action: str,
        path: str,
        payload: dict[str, Any],
        db: Session | None = None,
        explicit_key: str | None = None,
    ) -> dict[str, Any]:
        p_hash = canonical_payload_hash(payload)
        idem_key = explicit_key or make_idempotency_key(awb, action, payload)

        record: IdempotencyRecord | None = None
        if db is not None:
            record = db.get(IdempotencyRecord, idem_key)
            if record is not None and record.status == "succeeded":
                logger.info("Idempotency cache hit for awb=%s action=%s; skipping duplicate POST", awb, action)
                cached = json.loads(record.response_body) if record.response_body else {}
                return {"idempotent_replay": True, "idempotency_key": idem_key, "data": cached}

            # Check unique constraint by (awb, action, payload_hash) as extra safety
            if record is None:
                record = (
                    db.query(IdempotencyRecord)
                    .filter_by(awb=awb, action=action, payload_hash=p_hash)
                    .first()
                )
                if record is not None:
                    idem_key = record.idempotency_key
                    if record.status == "succeeded":
                        cached = json.loads(record.response_body) if record.response_body else {}
                        return {"idempotent_replay": True, "idempotency_key": idem_key, "data": cached}

            if record is None:
                # Persist pending record BEFORE issuing network write so retries reuse exact key
                record = IdempotencyRecord(
                    idempotency_key=idem_key,
                    awb=awb,
                    action=action,
                    endpoint=path,
                    payload_hash=p_hash,
                    status="pending",
                    attempts=1,
                )
                db.add(record)
                db.commit()
            else:
                record.attempts += 1
                record.updated_at = utcnow()
                db.commit()

        try:
            status_code, body = await self._request(
                "POST",
                path,
                json_body=payload,
                idempotency_key=idem_key,
            )
        except TMSPermanentError as exc:
            if db is not None and record is not None:
                record.status = "failed_permanent"
                record.response_status = exc.status_code
                record.response_body = json.dumps(exc.body) if exc.body is not None else None
                record.updated_at = utcnow()
                db.commit()
            raise

        if db is not None and record is not None:
            record.status = "succeeded"
            record.response_status = status_code
            record.response_body = json.dumps(body, ensure_ascii=False)
            record.updated_at = utcnow()
            db.commit()

        return {"idempotent_replay": False, "idempotency_key": idem_key, "data": body}

    # --- Write Endpoints (exact schemas from official docs) ---
    async def schedule_reattempt(
        self,
        awb: str,
        date: str,
        slot: str,
        note: str = "",
        *,
        db: Session | None = None,
    ) -> dict[str, Any]:
        payload = {"date": date, "slot": slot, "note": note}
        return await self._idempotent_post(
            awb=awb,
            action="reattempt",
            path=f"/v1/shipments/{awb}/reattempt",
            payload=payload,
            db=db,
        )

    async def update_address(
        self,
        awb: str,
        line1: str,
        landmark: str,
        city: str,
        pincode: str,
        *,
        db: Session | None = None,
    ) -> dict[str, Any]:
        payload = {"line1": line1, "landmark": landmark, "city": city, "pincode": pincode}
        return await self._idempotent_post(
            awb=awb,
            action="address",
            path=f"/v1/shipments/{awb}/address",
            payload=payload,
            db=db,
        )

    async def switch_to_prepaid(self, awb: str, *, db: Session | None = None) -> dict[str, Any]:
        payload = {"mode": "prepaid"}
        return await self._idempotent_post(
            awb=awb,
            action="payment_mode",
            path=f"/v1/shipments/{awb}/payment-mode",
            payload=payload,
            db=db,
        )

    async def initiate_rto(self, awb: str, reason: str, *, db: Session | None = None) -> dict[str, Any]:
        payload = {"reason": reason}
        return await self._idempotent_post(
            awb=awb,
            action="rto",
            path=f"/v1/shipments/{awb}/rto",
            payload=payload,
            db=db,
        )

    async def opt_out(self, awb: str, *, db: Session | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {}
        return await self._idempotent_post(
            awb=awb,
            action="opt_out",
            path=f"/v1/shipments/{awb}/opt-out",
            payload=payload,
            db=db,
        )

    async def register_webhook(self, url: str) -> dict[str, Any]:
        _, body = await self._request("POST", "/v1/webhooks", json_body={"url": url})
        return body if isinstance(body, dict) else {}

    async def create_sandbox_ndr(
        self,
        reason_code: str,
        language: str = "en",
        customer_name: str = "Test Customer",
    ) -> dict[str, Any]:
        _, body = await self._request(
            "POST",
            "/v1/sandbox/ndr",
            json_body={
                "reason_code": reason_code,
                "language": language,
                "customer_name": customer_name,
            },
        )
        return body if isinstance(body, dict) else {}


def _safe_json_or_text(resp: httpx.Response) -> Any:
    try:
        return resp.json()
    except Exception:
        return {"raw": resp.text[:500]}
