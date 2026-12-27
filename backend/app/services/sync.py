from __future__ import annotations

import datetime as dt
import json
import logging
from typing import Any

from sqlalchemy.orm import Session

from app.agent.orchestrator import add_event
from app.models import Shipment
from app.pii import mask_phone_display, utcnow
from app.tms_client import TMSClient

logger = logging.getLogger("app.services.sync")


def _parse_iso_dt(value: str | None) -> dt.datetime | None:
    if not value:
        return None
    try:
        s = value.replace("Z", "+00:00")
        parsed = dt.datetime.fromisoformat(s)
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=dt.timezone.utc)
    except Exception:
        return None


def upsert_shipment_from_tms(
    db: Session,
    payload: dict[str, Any],
    *,
    fallback_awb: str | None = None,
) -> tuple[Shipment, bool]:
    """
    Create or update a local Shipment record from a real TMS NDR or /v1/shipments/{awb} payload.
    Marks data_source="tms" strictly so real TMS data is never confused with demo data.
    Never logs raw phone numbers or addresses.
    """
    # Normalize shape: GET /v1/shipments/{awb} may nest under "shipment" or return flat fields
    raw = payload.get("shipment") if isinstance(payload.get("shipment"), dict) else payload
    ndr = payload.get("ndr") if isinstance(payload.get("ndr"), dict) else (payload.get("latest_ndr") if isinstance(payload.get("latest_ndr"), dict) else raw)

    awb = str(raw.get("awb") or ndr.get("awb") or fallback_awb or "").strip()
    if not awb:
        raise ValueError("TMS payload missing awb")

    customer = raw.get("customer") or ndr.get("customer") or {}
    address = raw.get("address") or ndr.get("address") or {}
    items = raw.get("items") or ndr.get("items") or []

    existing = db.get(Shipment, awb)
    created = existing is None
    if existing is None:
        existing = Shipment(awb=awb, reason_code=str(ndr.get("reason_code") or raw.get("reason_code") or "CUSTOMER_NOT_REACHABLE"))
        db.add(existing)

    existing.ndr_id = ndr.get("ndr_id") or raw.get("ndr_id") or existing.ndr_id
    existing.brand = str(raw.get("brand") or ndr.get("brand") or existing.brand or "Unknown")
    existing.reason_code = str(ndr.get("reason_code") or raw.get("reason_code") or existing.reason_code or "CUSTOMER_NOT_REACHABLE")
    existing.courier_remark = ndr.get("courier_remark") or raw.get("courier_remark") or existing.courier_remark
    existing.attempt_no = int(ndr.get("attempt_no") or raw.get("attempt_no") or existing.attempt_no or 1)
    existing.attempted_at = _parse_iso_dt(ndr.get("attempted_at") or raw.get("attempted_at")) or existing.attempted_at
    existing.payment_mode = str(raw.get("payment_mode") or ndr.get("payment_mode") or existing.payment_mode or "COD")
    existing.cod_amount = float(raw.get("cod_amount") or ndr.get("cod_amount") or existing.cod_amount or 0.0)

    if isinstance(customer, dict):
        if customer.get("name"):
            existing.customer_name = str(customer["name"])
        if customer.get("phone"):
            existing.customer_phone_masked = mask_phone_display(str(customer["phone"]))
        if customer.get("preferred_language") is not None:
            existing.preferred_language = customer.get("preferred_language")

    if isinstance(address, dict):
        if address.get("line1"):
            existing.address_line1 = str(address["line1"])
        if address.get("landmark"):
            existing.address_landmark = str(address["landmark"])
        if address.get("city"):
            existing.address_city = str(address["city"])
        if address.get("pincode"):
            existing.address_pincode = str(address["pincode"])

    if items:
        existing.items_json = json.dumps(items, ensure_ascii=False)

    existing.data_source = "tms"
    existing.tms_synced_at = utcnow()
    db.commit()
    db.refresh(existing)

    if created:
        add_event(
            db,
            awb,
            "ndr_synced_from_tms",
            f"Ingested open NDR ({existing.reason_code}) from Dellivery TMS.",
            actor="tms_sync",
            metadata={"ndr_id": existing.ndr_id, "attempt_no": existing.attempt_no},
        )
    return existing, created


async def sync_open_ndrs(
    db: Session,
    tms_client: TMSClient,
    *,
    max_pages: int = 5,
    per_page: int = 50,
) -> dict[str, int]:
    """Paginate through GET /v1/ndr?status=open and upsert into SQLite."""
    items = await tms_client.list_all_ndrs(status="open", per_page=per_page, max_pages=max_pages)
    created = 0
    updated = 0
    for item in items:
        _, was_created = upsert_shipment_from_tms(db, item)
        if was_created:
            created += 1
        else:
            updated += 1
    logger.info("Synced %d NDR records from TMS (created=%d, updated=%d)", len(items), created, updated)
    return {"synced_count": len(items), "created_count": created, "updated_count": updated}


async def fetch_and_upsert_shipment(
    db: Session,
    tms_client: TMSClient,
    awb: str,
) -> Shipment:
    """
    Fetch a single shipment's NDR context from the TMS using GET /v1/shipments/{awb}
    and GET /v1/ndr?awb={awb}, merging cleanly into SQLite.
    """
    merged: dict[str, Any] = {"awb": awb}
    # Try GET /v1/shipments/{awb} first
    shipment_data = await tms_client.get_shipment(awb)
    if isinstance(shipment_data, dict):
        merged.update(shipment_data)
    # Enrich from /v1/ndr?awb=... if reason_code/customer/address missing
    try:
        ndr_resp = await tms_client.list_ndr_page(status="open", page=1, per_page=5, awb=awb)
        ndr_rows = ndr_resp.get("data") or []
        if ndr_rows:
            first = ndr_rows[0]
            for k, v in first.items():
                if k not in merged or merged[k] in (None, "", []):
                    merged[k] = v
    except Exception as exc:
        logger.warning("Optional /v1/ndr?awb lookup skipped for %s: %s", awb, type(exc).__name__)
    shipment, _ = upsert_shipment_from_tms(db, merged, fallback_awb=awb)
    return shipment
