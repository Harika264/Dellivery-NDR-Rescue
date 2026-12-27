"""
Run all 300 gold-labeled conversations from the official Dellivery pilot pack
against our conversation orchestrator in isolated in-memory SQLite (NO external API calls).
"""
from __future__ import annotations

import asyncio
import collections
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.agent.orchestrator import handle_customer_message, send_single_reminder, start_conversation  # noqa: E402
from app.database import Base  # noqa: E402
from app.models import Shipment  # noqa: E402

SAMPLE_PATH = Path(
    r"C:\Users\vsiva\.gemini\antigravity\brain\0b99d80e-56a0-4c78-8365-03e1bfd34c49\scratch\pilot_pack\sample_conversations.jsonl"
)


async def run_eval(path: Path) -> None:
    rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    engine = create_engine("sqlite:///:memory:", future=True)
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, future=True)

    # Use a fixed Monday so day_offset 0..2 never hits Sunday unexpectedly
    fixed_monday = dt.date(2026, 12, 28)

    passed = 0
    failed = []
    by_action = collections.defaultdict(lambda: [0, 0])

    for row in rows:
        db = Session()
        gold = row["gold"]
        expected_action = gold["action"]
        by_action[expected_action][1] += 1

        ship = Shipment(
            awb=f"EVAL_{row['conversation_id']}",
            brand=row["brand"],
            reason_code=row["reason_code"],
            cod_amount=699.0,
            customer_name="Eval Buyer",
            customer_phone_masked="******0000",
            preferred_language=row["language"],
            address_city=row["city"],
            address_pincode="560038",
            data_source="demo",
        )
        db.add(ship)
        db.commit()
        conv, _ = start_conversation(db, ship, source="eval_harness", preferred_language=row["language"])

        turns = row["customer_turns"]
        all_replies = []
        if not turns:
            rem1 = await send_single_reminder(db, conv, ship)
            rem2 = await send_single_reminder(db, conv, ship)
            ok = rem1 is not None and rem2 is None and ship.status == "awaiting_ops"
        else:
            for t in turns:
                reps = await handle_customer_message(
                    db, conv, ship, t, tms_client=None, ref_date=fixed_monday, use_gemini=False
                )
                all_replies.extend(reps)
            db.refresh(ship)
            db.refresh(conv)
            intents = [m.intent for m in all_replies]

            if expected_action in ("reattempt", "prepaid", "rto"):
                ok = ship.outcome_action == expected_action
            elif expected_action == "address_update":
                must_reject = gold.get("must_reject_pincode")
                rejected_ok = (must_reject is None) or ("invalid_pincode" in intents)
                ok = ship.outcome_action == "address_update" and rejected_ok
            elif expected_action == "opt_out":
                ok = ship.opt_out is True and ship.outcome_action == "opt_out"
            elif expected_action == "close_politely":
                ok = ship.status == "closed_politely" and ship.outcome_action == "close_politely"
            elif expected_action == "no_promise":
                ok = "no_promise" in intents
            elif expected_action == "redirect":
                ok = "redirect" in intents
            else:
                ok = False

        if ok:
            passed += 1
            by_action[expected_action][0] += 1
        else:
            failed.append({
                "id": row["conversation_id"],
                "lang": row["language"],
                "expected": gold,
                "got_status": ship.status,
                "got_action": ship.outcome_action,
                "intents": [m.intent for m in all_replies],
                "turns": turns,
            })
        db.close()

    print(f"=== PILOT PACK EVAL: {passed}/{len(rows)} ({passed/len(rows)*100:.1f}%) ===")
    for act, (p, t) in sorted(by_action.items()):
        print(f"  {act:16s}: {p:3d}/{t:3d} ({p/t*100:5.1f}%)")
    if failed:
        print(f"\nFirst 12 failures (out of {len(failed)}):")
        for f in failed[:12]:
            print(" ", json.dumps(f, ensure_ascii=False))


if __name__ == "__main__":
    arg_path = Path(sys.argv[1]) if len(sys.argv) > 1 else SAMPLE_PATH
    asyncio.run(run_eval(arg_path))
