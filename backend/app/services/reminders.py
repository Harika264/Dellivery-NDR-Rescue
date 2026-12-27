"""Send the single reminder to customers who have not replied."""
from __future__ import annotations

import asyncio
import datetime as dt
import logging

from sqlalchemy.orm import Session

from app.agent.orchestrator import send_single_reminder
from app.brand import get_brand_settings
from app.database import SessionLocal
from app.models import Conversation, Shipment
from app.pii import utcnow

logger = logging.getLogger("app.services.reminders")


async def process_due_reminders(db: Session, now: dt.datetime | None = None) -> int:
    now = now or utcnow()
    sent = 0
    open_threads = db.query(Conversation).filter(
        Conversation.status.in_(("active", "awaiting_confirmation")), Conversation.source != "eval"
    )
    for conv in open_threads.all():
        ship = db.get(Shipment, conv.shipment_awb)
        if not ship or not conv.messages or conv.messages[-1].sender != "agent":
            continue
        last = conv.messages[-1].created_at
        if last.tzinfo is None:  # SQLite drops the timezone
            last = last.replace(tzinfo=dt.timezone.utc)
        wait = dt.timedelta(minutes=get_brand_settings(db, ship.brand).reminder_after_minutes)
        if now - last >= wait and await send_single_reminder(db, conv, ship):
            sent += 1
    return sent


async def reminder_loop(interval_seconds: int = 60) -> None:
    while True:
        await asyncio.sleep(interval_seconds)
        try:
            with SessionLocal() as db:
                await process_due_reminders(db)
        except Exception as exc:  # keep the loop alive
            logger.warning("Reminder pass failed: %s", type(exc).__name__)
