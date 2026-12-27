from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.agent.orchestrator import handle_customer_message, start_conversation
from app.config import get_settings
from app.auth import get_optional_user
from app.database import get_db
from app.models import Conversation, Shipment, User
from app.schemas import (
    CustomerChatMessageRequest,
    CustomerChatStartRequest,
    CustomerChatStateOut,
    MessageOut,
)
from app.tms_client import TMSClient

router = APIRouter(prefix="/api/chat", tags=["customer-chat"])


def _check_access(ship: Shipment, user: User | None) -> None:
    """Anonymous visitors may only use demo shipments; real TMS data needs a staff login."""
    if user is None and ship.data_source != "demo":
        raise HTTPException(status_code=404, detail="Shipment not found")


def _to_state(conv: Conversation, ship: Shipment) -> CustomerChatStateOut:
    return CustomerChatStateOut(
        conversation_id=conv.id,
        awb=ship.awb,
        brand=ship.brand,
        reason_code=ship.reason_code,
        cod_amount=ship.cod_amount,
        payment_mode=ship.payment_mode,
        customer_first_name=(ship.customer_name.split()[0] if ship.customer_name else "Customer"),
        address_city=ship.address_city,
        data_source=ship.data_source,
        status=conv.status,
        language=conv.language,
        opt_out=ship.opt_out,
        human_takeover=ship.human_takeover,
        reminder_count=conv.reminder_count,
        outcome_action=ship.outcome_action,
        messages=[
            MessageOut(
                id=m.id,
                sender=m.sender,
                text=m.text,
                language=m.language,
                intent=m.intent,
                created_at=m.created_at,
            )
            for m in conv.messages
        ],
    )


@router.get("/available-shipments")
def list_available_chat_shipments(
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> list[dict]:
    """Safe list of non-opted-out shipments so judges/users can launch the customer chat view."""
    query = db.query(Shipment)
    if user is None:
        query = query.filter(Shipment.data_source == "demo")
    rows = (
        query.filter(Shipment.opt_out.is_(False))
        .order_by(desc(Shipment.created_at))
        .limit(20)
        .all()
    )
    return [
        {
            "awb": s.awb,
            "brand": s.brand,
            "reason_code": s.reason_code,
            "status": s.status,
            "language": s.preferred_language or "en",
            "data_source": s.data_source,
            "city": s.address_city,
        }
        for s in rows
    ]


@router.post("/start", response_model=CustomerChatStateOut)
def start_customer_chat(
    body: CustomerChatStartRequest,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> CustomerChatStateOut:
    ship: Shipment | None = None
    if body.awb:
        ship = db.get(Shipment, body.awb)
    else:
        base = db.query(Shipment).filter(Shipment.opt_out.is_(False))
        if user is None:
            base = base.filter(Shipment.data_source == "demo")
        ship = base.filter(Shipment.status == "open").order_by(desc(Shipment.created_at)).first() or base.first()
    if not ship:
        raise HTTPException(status_code=404, detail="No shipment available to start chat")
    _check_access(ship, user)
    if ship.opt_out:
        raise HTTPException(status_code=409, detail="Customer has opted out of messages.")

    conv, _ = start_conversation(db, ship, source="web", preferred_language=body.language)
    db.refresh(conv)
    return _to_state(conv, ship)


@router.get("/{conversation_id}", response_model=CustomerChatStateOut)
def get_customer_chat(
    conversation_id: str,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> CustomerChatStateOut:
    conv = db.get(Conversation, conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    ship = db.get(Shipment, conv.shipment_awb)
    if not ship:
        raise HTTPException(status_code=404, detail="Shipment not found")
    _check_access(ship, user)
    return _to_state(conv, ship)


@router.post("/{conversation_id}/messages", response_model=CustomerChatStateOut)
async def send_customer_chat_message(
    conversation_id: str,
    body: CustomerChatMessageRequest,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> CustomerChatStateOut:
    conv = db.get(Conversation, conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    ship = db.get(Shipment, conv.shipment_awb)
    if not ship:
        raise HTTPException(status_code=404, detail="Shipment not found")
    _check_access(ship, user)

    settings = get_settings()
    tms_client = TMSClient(api_key=settings.TMS_API_KEY) if (settings.TMS_API_KEY and ship.data_source == "tms") else None
    await handle_customer_message(db, conv, ship, body.text, tms_client=tms_client)
    db.refresh(conv)
    db.refresh(ship)
    return _to_state(conv, ship)
