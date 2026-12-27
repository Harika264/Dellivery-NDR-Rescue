from __future__ import annotations

import logging
from typing import Callable

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.agent.orchestrator import handle_customer_message, start_conversation
from app.config import get_settings
from app.database import get_db
from app.models import Conversation, Shipment
from app.schemas import (
    EvalCreateConversationRequest,
    EvalCreateConversationResponse,
    EvalMessageItem,
    EvalSendMessageRequest,
    EvalSendMessageResponse,
)
from app.services.sync import fetch_and_upsert_shipment
from app.tms_client import TMSClient, TMSClientError

logger = logging.getLogger("app.routers.eval")

router = APIRouter(prefix="/api/eval", tags=["evaluation"])

# Volatile in-memory mapping: conversation_id -> tms_api_key
# Evaluator-supplied TMS keys are NEVER persisted to SQLite or written to logs.
_EVAL_TMS_KEYS: dict[str, str] = {}

# Injectable factory for automated tests (never alters production behavior)
_tms_client_factory: Callable[[str], TMSClient] = lambda api_key: TMSClient(api_key=api_key)


def _ensure_eval_enabled() -> None:
    if not get_settings().ENABLE_EVAL_ENDPOINTS:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evaluation endpoints are disabled")


@router.post("/conversations", response_model=EvalCreateConversationResponse)
async def eval_create_conversation(
    body: EvalCreateConversationRequest,
    db: Session = Depends(get_db),
) -> EvalCreateConversationResponse:
    _ensure_eval_enabled()
    awb = body.awb.strip()
    tms_key = body.tms_api_key.strip()
    if not awb or not tms_key:
        raise HTTPException(status_code=400, detail="awb and tms_api_key are required")

    client = _tms_client_factory(tms_key)
    try:
        shipment = await fetch_and_upsert_shipment(db, client, awb)
    except TMSClientError as exc:
        logger.warning("Eval fetch shipment failed for awb=%s: status=%s", awb, exc.status_code)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to read shipment {awb} from TMS (status={exc.status_code})",
        ) from exc

    conv, initial_messages = start_conversation(db, shipment, source="eval")
    # Keep supplied key strictly in volatile memory for subsequent turns
    _EVAL_TMS_KEYS[conv.id] = tms_key

    return EvalCreateConversationResponse(
        conversation_id=conv.id,
        messages=[EvalMessageItem(text=m.text) for m in initial_messages],
    )


@router.post("/conversations/{conversation_id}/messages", response_model=EvalSendMessageResponse)
async def eval_send_message(
    conversation_id: str,
    body: EvalSendMessageRequest,
    db: Session = Depends(get_db),
) -> EvalSendMessageResponse:
    _ensure_eval_enabled()
    conv = db.get(Conversation, conversation_id)
    if not conv or conv.source != "eval":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evaluation conversation not found")

    shipment = db.get(Shipment, conv.shipment_awb)
    if not shipment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shipment not found")

    tms_key = _EVAL_TMS_KEYS.get(conversation_id) or get_settings().TMS_API_KEY
    tms_client = _tms_client_factory(tms_key) if tms_key else None

    # Wait synchronously until agent finishes processing AND any TMS write-back completes
    replies = await handle_customer_message(
        db,
        conv,
        shipment,
        body.text,
        tms_client=tms_client,
    )
    return EvalSendMessageResponse(messages=[EvalMessageItem(text=m.text) for m in replies])
