from __future__ import annotations

import hmac
import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.agent.orchestrator import add_event
from app.config import get_settings
from app.database import get_db
from app.services.sync import upsert_shipment_from_tms

logger = logging.getLogger("app.routers.webhooks")

router = APIRouter(prefix="/api/webhooks", tags=["webhooks"])


@router.post("/tms")
async def receive_tms_webhook(request: Request, db: Session = Depends(get_db)) -> dict[str, Any]:
    """
    Secondary ingestion accelerator for ndr.created webhook events.
    Note: Because TMS webhooks can drop events, paginated polling (/api/sync) remains primary.
    """
    # Register the TMS webhook as .../api/webhooks/tms?token=<WEBHOOK_SECRET>. Unset = disabled.
    secret = get_settings().WEBHOOK_SECRET
    supplied = request.query_params.get("token", "")
    if not secret or not hmac.compare_digest(supplied.encode(), secret.encode()):
        raise HTTPException(status_code=401, detail="Invalid webhook token")
    try:
        payload = await request.json()
    except Exception:
        return {"accepted": False, "reason": "invalid_json"}

    event_name = payload.get("event") or payload.get("type") or "ndr.created"
    data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    awb = data.get("awb")
    if not awb:
        return {"accepted": False, "reason": "missing_awb"}

    try:
        ship, created = upsert_shipment_from_tms(db, data)
        add_event(
            db,
            ship.awb,
            "webhook_received",
            f"Received TMS webhook event '{event_name}'.",
            actor="tms_webhook",
            metadata={"event": event_name, "created": created},
        )
        return {"accepted": True, "awb": ship.awb, "created": created}
    except Exception as exc:
        logger.warning("Failed to process TMS webhook: %s", type(exc).__name__)
        return {"accepted": False, "reason": "processing_error"}
