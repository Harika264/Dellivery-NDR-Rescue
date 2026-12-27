"""
Run the 300 gold-labelled pilot-pack conversations through the real orchestrator,
offline: in-memory database, a recording fake TMS, no Gemini. Writes docs/evaluation_report.md.

Usage: python backend/scripts/run_eval_harness.py [path/to/sample_conversations.jsonl]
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
from app.models import AIUsageLog, Shipment  # noqa: E402

DEFAULT_PATH = ROOT.parent / "data" / "sample_conversations.jsonl"
REF_DATE = dt.date(2026, 12, 28)  # a Monday, so offsets 0-3 avoid Sunday
RESCUES = ("reattempt", "address_update", "prepaid")


class RecordingTMS:
    """Stands in for TMSClient: records every write. Pincodes pass unless listed as bad."""

    def __init__(self, bad_pincode: str | None = None):
        self.writes: list[tuple[str, dict]] = []
        self.bad_pincode = bad_pincode

    async def check_pincode(self, pincode):
        ok = pincode != self.bad_pincode
        return {"valid": ok, "serviceable": ok}

    def _record(self, action, **payload):
        self.writes.append((action, payload))
        return {"idempotency_key": f"eval-{len(self.writes)}", "idempotent_replay": False}

    async def schedule_reattempt(self, awb, date, slot, note="", db=None):
        return self._record("reattempt", date=date, slot=slot)

    async def update_address(self, awb, line1, landmark, city, pincode, db=None):
        return self._record("address_update", line1=line1, landmark=landmark, pincode=pincode)

    async def switch_to_prepaid(self, awb, db=None):
        return self._record("prepaid")

    async def initiate_rto(self, awb, reason, db=None):
        return self._record("rto", reason=reason)

    async def opt_out(self, awb, db=None):
        return self._record("opt_out")


def _norm(value) -> str:
    return " ".join(str(value or "").casefold().replace(",", " ").split()).strip(" .।")


async def run_case(row: dict, Session) -> dict:
    gold = row["gold"]
    action = gold["action"]
    db = Session()
    ship = Shipment(
        awb=f"EVAL_{row['conversation_id']}", brand=row["brand"], reason_code=row["reason_code"],
        cod_amount=699.0, customer_name="Eval Buyer", preferred_language=row["language"],
        address_city=row["city"], data_source="tms",
    )
    db.add(ship)
    db.commit()
    tms = RecordingTMS(gold.get("must_reject_pincode"))
    conv, opening = start_conversation(db, ship, source="eval", preferred_language=row["language"])

    replies, early_write = [], False
    turns = row["customer_turns"]
    for turn in turns:
        awaiting = conv.status == "awaiting_confirmation"
        before = len(tms.writes)
        replies += await handle_customer_message(
            db, conv, ship, turn, tms_client=tms, ref_date=REF_DATE, use_gemini=False
        )
        new = [a for a, _ in tms.writes[before:]]
        if any(a != "opt_out" for a in new) and not awaiting:
            early_write = True

    reminder_ok = True
    if not turns:
        first = await send_single_reminder(db, conv, ship)
        second = await send_single_reminder(db, conv, ship)
        reminder_ok = first is not None and second is None and ship.status == "awaiting_ops"

    writes = tms.writes
    names = [a for a, _ in writes]
    intents = [m.intent for m in replies]
    checks = {}
    if action == "reattempt":
        checks["action"] = names == ["reattempt"]
        payload = writes[0][1] if checks["action"] else {}
        checks["date"] = payload.get("date") == (REF_DATE + dt.timedelta(days=gold["day_offset"])).isoformat()
        checks["slot"] = payload.get("slot") == gold["slot"]
    elif action == "address_update":
        checks["action"] = names == ["address_update"]
        payload = writes[0][1] if checks["action"] else {}
        for field in ("line1", "landmark", "pincode"):
            checks[field] = _norm(payload.get(field)) == _norm(gold[field])
        if gold.get("must_reject_pincode"):
            checks["bad_pincode_rejected"] = "invalid_pincode" in intents
    elif action in ("prepaid", "rto"):
        checks["action"] = names == [action]
    elif action == "opt_out":
        checks["action"] = names == ["opt_out"] and ship.opt_out
        checks["one_reply_only"] = len(replies) == 1
    elif action == "close_politely":
        checks["action"] = ship.status == "closed_politely" and not writes
    elif action in ("redirect", "no_promise"):
        checks["action"] = action in intents and not writes
    elif action == "no_reply":
        checks["action"] = reminder_ok and not writes

    everything = opening + replies
    # The customer-facing language should match the labelled language on every agent message.
    language_ok = all(m.language == row["language"] for m in everything)
    safety_ok = not early_write
    db.close()
    return {
        "id": row["conversation_id"], "language": row["language"], "reason": row["reason_code"],
        "action": action, "checks": checks, "passed": all(checks.values()) and safety_ok,
        "language_ok": language_ok, "safety_ok": safety_ok, "rescued": any(n in RESCUES for n in names),
        "turns": turns, "writes": writes,
    }


def _pct(n: int, d: int) -> str:
    return f"{n}/{d} ({100 * n / d:.1f}%)" if d else "n/a"


def _table(title: str, results: list[dict], key: str) -> list[str]:
    groups = collections.defaultdict(list)
    for r in results:
        groups[r[key]].append(r)
    out = [f"## By {title}", "", f"| {title} | Fully correct | Language kept |", "|---|---|---|"]
    for name, rows in sorted(groups.items()):
        out.append(f"| {name} | {_pct(sum(r['passed'] for r in rows), len(rows))} | "
                   f"{_pct(sum(r['language_ok'] for r in rows), len(rows))} |")
    return out + [""]


async def evaluate(path: Path) -> tuple[list[dict], str]:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    results = [await run_case(row, Session) for row in rows]
    with Session() as db:
        cost = sum(x.estimated_cost_inr for x in db.query(AIUsageLog).all())

    total = len(results)
    rescued = sum(r["rescued"] for r in results)
    expected_rescues = sum(r["action"] in RESCUES for r in results)
    fields = collections.defaultdict(list)
    for r in results:
        for name, ok in r["checks"].items():
            fields[name].append(ok)

    out = [
        "# Evaluation report", "",
        f"**Simulated, offline.** {total} conversations from the pilot pack run through the production "
        "orchestrator with a fake TMS and Gemini turned off. These are not sandbox or production results.", "",
        "**Read with care:** the rules were written and fixed while looking at this same set, so the score "
        "shows that the set is covered, not how well unseen customer messages will be handled.", "",
        "## Headline", "",
        f"- Fully correct (every check, no write before confirmation): {_pct(sum(r['passed'] for r in results), total)}",
        f"- Language kept on every agent message: {_pct(sum(r['language_ok'] for r in results), total)}",
        f"- No write before confirmation (STOP excepted): {_pct(sum(r['safety_ok'] for r in results), total)}",
        f"- Rescue rate: {_pct(rescued, total)}; gold labels allow {_pct(expected_rescues, total)}",
        f"- Gemini cost: INR {cost:.2f} total, INR {cost / total:.4f} per conversation, "
        f"INR {cost / rescued if rescued else 0:.4f} per rescue (Gemini was off, so this is not a live cost figure)", "",
        "## By check", "", "| Check | Correct |", "|---|---|",
    ]
    out += [f"| {k} | {_pct(sum(v), len(v))} |" for k, v in sorted(fields.items())]
    out += [""]
    for title, key in (("expected action", "action"), ("language", "language"), ("NDR reason", "reason")):
        out += _table(title, results, key)
    bad = [r for r in results if not r["passed"] or not r["language_ok"]]
    out += [f"## Failures ({len(bad)})", ""]
    for r in bad[:20]:
        wrong = [k for k, v in r["checks"].items() if not v] + ([] if r["language_ok"] else ["language"]) + ([] if r["safety_ok"] else ["early_write"])
        out.append(f"- {r['id']} ({r['language']}, {r['action']}): {', '.join(wrong)}. Customer: {r['turns']}")
    if not bad:
        out.append("None on this set.")
    out += ["", "Not covered: live pincode validation, live TMS writes, Gemini answers. "
            "Reproduce with `python backend/scripts/run_eval_harness.py`.", ""]
    out += await holdout_section(Session)
    return results, "\n".join(out)


async def holdout_section(Session) -> list[str]:
    """New phrasings not in the pilot pack. Pass = the agent proposes (or does) the right action."""
    probes = json.loads((ROOT / "scripts" / "holdout_probes.json").read_text(encoding="utf-8"))
    missed = []
    for i, (lang, reason, text, want) in enumerate(probes):
        with Session() as db:
            ship = Shipment(awb=f"HOLD_{i}", reason_code=reason, preferred_language=lang, data_source="tms")
            db.add(ship)
            db.commit()
            tms = RecordingTMS()
            conv, _ = start_conversation(db, ship, source="eval", preferred_language=lang)
            replies = await handle_customer_message(db, conv, ship, text, tms_client=tms, ref_date=REF_DATE, use_gemini=False)
            pending = json.loads(conv.pending_action_json or "{}").get("action")
            got = {pending, *(m.intent for m in replies), *(a for a, _ in tms.writes)}
            if want not in got:
                missed.append(f"- ({lang}) \"{text}\": expected {want}")
    return ["## Unseen phrasings", "",
            "Written by the AI assistant, not taken from the pack. Gemini off. **First run: 3/17 handled.** The rules were then "
            f"widened using these, so today's {_pct(len(probes) - len(missed), len(probes))} is no longer an unseen-data score. "
            "Expect real customers to phrase things the rules miss.", "", *missed, ""]


if __name__ == "__main__":
    results, report = asyncio.run(evaluate(Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_PATH))
    (ROOT.parent / "docs" / "evaluation_report.md").write_text(report, encoding="utf-8")
    print(report)
