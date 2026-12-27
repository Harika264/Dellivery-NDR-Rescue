from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, or_
from sqlalchemy.orm import Session

from app.agent.orchestrator import add_event, add_message, send_single_reminder, start_conversation
from app.auth import get_current_user, require_admin
from app.config import get_settings
from app.database import get_db
from app.models import Conversation, Message, Shipment, ShipmentEvent, User
from app.pii import mask_address_display
from app.schemas import (
    ConversationOut,
    MessageOut,
    MetricsOut,
    OpsMessageRequest,
    ShipmentDetailOut,
    ShipmentEventOut,
    ShipmentListResponse,
    ShipmentSummaryOut,
    SyncResponse,
)
from app.services.metrics import compute_metrics
from app.services.sync import sync_open_ndrs
from app.tms_client import TMSClient, TMSClientError

router = APIRouter(prefix="/api", tags=["ops"])


def _to_summary(ship: Shipment, latest_conv: Conversation | None, msg_count: int) -> ShipmentSummaryOut:
    return ShipmentSummaryOut(
        awb=ship.awb,
        ndr_id=ship.ndr_id,
        brand=ship.brand,
        reason_code=ship.reason_code,
        courier_remark=ship.courier_remark,
        attempt_no=ship.attempt_no,
        attempted_at=ship.attempted_at,
        payment_mode=ship.payment_mode,
        cod_amount=ship.cod_amount,
        customer_name=ship.customer_name,
        customer_phone_masked=ship.customer_phone_masked,
        preferred_language=ship.preferred_language,
        address_city=ship.address_city,
        address_pincode=ship.address_pincode,
        status=ship.status,
        outcome_action=ship.outcome_action,
        outcome_summary=ship.outcome_summary,
        data_source=ship.data_source,
        human_takeover=ship.human_takeover,
        reminder_sent=ship.reminder_sent,
        opt_out=ship.opt_out,
        created_at=ship.created_at,
        contacted_at=ship.contacted_at,
        resolved_at=ship.resolved_at,
        latest_conversation_id=latest_conv.id if latest_conv else None,
        latest_language=latest_conv.language if latest_conv else ship.preferred_language,
        message_count=msg_count,
    )


def _to_message_out(m: Message) -> MessageOut:
    return MessageOut(
        id=m.id,
        sender=m.sender,
        text=m.text,
        language=m.language,
        intent=m.intent,
        created_at=m.created_at,
    )


def _to_conv_out(c: Conversation) -> ConversationOut:
    return ConversationOut(
        id=c.id,
        shipment_awb=c.shipment_awb,
        status=c.status,
        language=c.language,
        source=c.source,
        reminder_count=c.reminder_count,
        created_at=c.created_at,
        updated_at=c.updated_at,
        closed_at=c.closed_at,
        messages=[_to_message_out(m) for m in c.messages],
    )


@router.get("/metrics", response_model=MetricsOut)
def get_metrics(
    data_source: str | None = Query(default=None),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MetricsOut:
    data = compute_metrics(db, data_source=data_source)
    return MetricsOut(**data)


@router.get("/shipments", response_model=ShipmentListResponse)
def list_shipments(
    reason_code: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    data_source: str | None = Query(default=None),
    search: str | None = Query(default=None),
    language: str | None = Query(default=None),
    outcome: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=25, ge=1, le=100),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ShipmentListResponse:
    q = db.query(Shipment)
    if reason_code:
        q = q.filter(Shipment.reason_code == reason_code)
    if status_filter:
        q = q.filter(Shipment.status == status_filter)
    if language:
        q = q.filter(Shipment.conversations.any(Conversation.language == language))
    if outcome:
        q = q.filter(Shipment.outcome_action == outcome)
    if data_source in ("demo", "tms"):
        q = q.filter(Shipment.data_source == data_source)
    if search and search.strip():
        term = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Shipment.awb.ilike(term),
                Shipment.brand.ilike(term),
                Shipment.customer_name.ilike(term),
                Shipment.address_city.ilike(term),
            )
        )

    total = q.count()
    rows = (
        q.order_by(desc(Shipment.created_at))
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    items: list[ShipmentSummaryOut] = []
    for ship in rows:
        latest_conv = (
            db.query(Conversation)
            .filter(Conversation.shipment_awb == ship.awb)
            .order_by(desc(Conversation.updated_at))
            .first()
        )
        msg_count = len(latest_conv.messages) if latest_conv else 0
        items.append(_to_summary(ship, latest_conv, msg_count))

    return ShipmentListResponse(items=items, total=total, page=page, per_page=per_page)


@router.get("/shipments/{awb}", response_model=ShipmentDetailOut)
def get_shipment_detail(
    awb: str,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ShipmentDetailOut:
    ship = db.get(Shipment, awb)
    if not ship:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shipment not found")

    convs = (
        db.query(Conversation)
        .filter(Conversation.shipment_awb == awb)
        .order_by(desc(Conversation.created_at))
        .all()
    )
    events = (
        db.query(ShipmentEvent)
        .filter(ShipmentEvent.shipment_awb == awb)
        .order_by(desc(ShipmentEvent.created_at), desc(ShipmentEvent.id))
        .all()
    )
    latest_conv = convs[0] if convs else None
    msg_count = len(latest_conv.messages) if latest_conv else 0
    base = _to_summary(ship, latest_conv, msg_count).model_dump()

    try:
        items_parsed = json.loads(ship.items_json) if ship.items_json else []
    except Exception:
        items_parsed = []

    ev_outs: list[ShipmentEventOut] = []
    for ev in events:
        try:
            meta: dict[str, Any] = json.loads(ev.metadata_json) if ev.metadata_json else {}
        except Exception:
            meta = {}
        ev_outs.append(
            ShipmentEventOut(
                id=ev.id,
                event_type=ev.event_type,
                actor=ev.actor,
                summary=ev.summary,
                metadata=meta,
                created_at=ev.created_at,
            )
        )

    return ShipmentDetailOut(
        **base,
        address_line1_masked=mask_address_display(ship.address_line1, ship.address_city, ship.address_pincode),
        address_landmark=ship.address_landmark,
        items=items_parsed if isinstance(items_parsed, list) else [],
        conversations=[_to_conv_out(c) for c in convs],
        events=ev_outs,
    )


@router.post("/shipments/{awb}/start-conversation", response_model=ConversationOut)
def ops_start_conversation(
    awb: str,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConversationOut:
    ship = db.get(Shipment, awb)
    if not ship:
        raise HTTPException(status_code=404, detail="Shipment not found")
    if ship.opt_out:
        raise HTTPException(status_code=409, detail="Customer has opted out (STOP); cannot message.")
    conv, _ = start_conversation(db, ship, source="ops")
    db.refresh(conv)
    return _to_conv_out(conv)


@router.post("/shipments/{awb}/takeover", response_model=ShipmentDetailOut)
def takeover_shipment(
    awb: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ShipmentDetailOut:
    ship = db.get(Shipment, awb)
    if not ship:
        raise HTTPException(status_code=404, detail="Shipment not found")
    ship.human_takeover = True
    ship.status = "human_takeover"
    conv = (
        db.query(Conversation)
        .filter(Conversation.shipment_awb == awb)
        .order_by(desc(Conversation.updated_at))
        .first()
    )
    if conv:
        conv.status = "human_takeover"
    db.commit()
    add_event(
        db,
        awb,
        "human_takeover_started",
        f"Conversation taken over by {user.full_name}.",
        actor=user.email,
    )
    return get_shipment_detail(awb, user, db)


@router.post("/shipments/{awb}/release", response_model=ShipmentDetailOut)
def release_shipment(
    awb: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ShipmentDetailOut:
    ship = db.get(Shipment, awb)
    if not ship:
        raise HTTPException(status_code=404, detail="Shipment not found")
    if ship.opt_out:
        raise HTTPException(status_code=409, detail="Shipment is opted out (STOP).")
    ship.human_takeover = False
    ship.status = "contacted" if ship.outcome_action is None else ship.status
    conv = (
        db.query(Conversation)
        .filter(Conversation.shipment_awb == awb)
        .order_by(desc(Conversation.updated_at))
        .first()
    )
    if conv and conv.status == "human_takeover":
        conv.status = "active"
    db.commit()
    add_event(
        db,
        awb,
        "human_takeover_released",
        f"Conversation returned to AI agent by {user.full_name}.",
        actor=user.email,
    )
    return get_shipment_detail(awb, user, db)


@router.post("/shipments/{awb}/ops-message", response_model=MessageOut)
def send_ops_message(
    awb: str,
    body: OpsMessageRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageOut:
    ship = db.get(Shipment, awb)
    if not ship:
        raise HTTPException(status_code=404, detail="Shipment not found")
    if ship.opt_out:
        raise HTTPException(status_code=409, detail="Customer opted out (STOP); cannot send messages.")
    text = body.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Message cannot be empty")
    conv = (
        db.query(Conversation)
        .filter(Conversation.shipment_awb == awb)
        .order_by(desc(Conversation.updated_at))
        .first()
    )
    if not conv:
        conv, _ = start_conversation(db, ship, source="ops")
    ship.human_takeover = True
    ship.status = "human_takeover"
    conv.status = "human_takeover"
    db.commit()
    msg = add_message(db, conv, "ops", text, language=conv.language, intent="ops_reply")
    add_event(
        db,
        awb,
        "ops_message_sent",
        f"Ops agent {user.full_name} sent a message.",
        actor=user.email,
    )
    return _to_message_out(msg)


@router.post("/shipments/{awb}/remind")
async def send_reminder(
    awb: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ship = db.get(Shipment, awb)
    if not ship:
        raise HTTPException(status_code=404, detail="Shipment not found")
    if ship.opt_out:
        raise HTTPException(status_code=409, detail="Customer opted out (STOP); reminder blocked.")
    conv = (
        db.query(Conversation)
        .filter(Conversation.shipment_awb == awb)
        .order_by(desc(Conversation.updated_at))
        .first()
    )
    if not conv:
        raise HTTPException(status_code=400, detail="No active conversation to remind.")
    msg = await send_single_reminder(db, conv, ship)
    if msg is None:
        return {"sent": False, "message": "Single reminder limit already reached or conversation is closed; escalated to ops."}
    return {"sent": True, "message": "Single reminder sent.", "text": msg.text}


@router.post("/sync", response_model=SyncResponse)
async def trigger_tms_sync(
    max_pages: int = Query(default=2, ge=1, le=40),
    _user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> SyncResponse:
    settings = get_settings()
    if not settings.TMS_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="TMS_API_KEY is not configured in environment variables. Demo data remains available.",
        )
    client = TMSClient(api_key=settings.TMS_API_KEY)
    try:
        counts = await sync_open_ndrs(db, client, max_pages=max_pages, per_page=50)
    except TMSClientError as exc:
        raise HTTPException(status_code=502, detail=f"TMS sync failed: {exc}") from exc
    return SyncResponse(
        **counts,
        source="tms",
        message=f"Synced {counts['synced_count']} open NDRs from Dellivery TMS ({counts['created_count']} new).",
    )
