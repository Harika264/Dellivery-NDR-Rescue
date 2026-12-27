"""
Demo data from the pilot pack: real pack NDRs, with some pack conversations replayed
through the live agent. Everything is data_source="demo" and nothing reaches the TMS.
"""
from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy.orm import Session

from app.agent.orchestrator import add_event, handle_customer_message, start_conversation
from app.models import Shipment

SEED_FILE = Path(__file__).resolve().parent.parent / "data" / "demo_seed.json"


async def seed_from_pack(db: Session) -> bool:
    if not SEED_FILE.exists():
        return False
    if db.query(Shipment).filter(Shipment.data_source == "demo").count():
        return True
    seed = json.loads(SEED_FILE.read_text(encoding="utf-8"))
    for e in seed["events"]:
        db.add(Shipment(
            awb=e["awb"], ndr_id=e["ndr_id"], brand=e["brand"], reason_code=e["reason_code"],
            courier_remark=e["courier_remark"], attempt_no=e["attempt_no"], payment_mode=e["payment_mode"],
            cod_amount=e["cod_amount"], customer_name=e["customer"]["name"],
            customer_phone_masked=e["customer"]["phone"], preferred_language=e["customer"]["preferred_language"],
            address_line1=e["address"]["line1"], address_city=e["address"]["city"],
            address_pincode=e["address"]["pincode"], items_json=json.dumps(e["items"]), data_source="demo",
        ))
    db.commit()
    for e in seed["events"]:
        add_event(db, e["awb"], "ndr_received", f"NDR received: {e['courier_remark']}", actor="demo_seed")

    used: set[str] = set()
    for row in seed["conversations"]:
        ship = next((s for s in db.query(Shipment).filter(Shipment.reason_code == row["reason_code"])
                     if s.awb not in used), None)
        if ship is None:
            continue
        used.add(ship.awb)
        conv, _ = start_conversation(db, ship, source="replay", preferred_language=row["language"])
        for turn in row["customer_turns"]:
            await handle_customer_message(db, conv, ship, turn, tms_client=None, use_gemini=False)
        ship.resolved_at = None  # replay timings are meaningless, keep them out of time-to-resolve
        db.commit()
    return True
