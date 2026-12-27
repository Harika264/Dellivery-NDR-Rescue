from __future__ import annotations

import collections
import statistics
from sqlalchemy.orm import Session

from app.models import AIUsageLog, Conversation, Shipment


def compute_metrics(db: Session, *, data_source: str | None = None) -> dict:
    q = db.query(Shipment)
    if data_source in ("demo", "tms"):
        q = q.filter(Shipment.data_source == data_source)
    shipments = q.all()

    total = len(shipments)
    demo_count = sum(1 for s in shipments if s.data_source == "demo")
    tms_count = sum(1 for s in shipments if s.data_source == "tms")

    contacted = sum(1 for s in shipments if s.contacted_at is not None or s.status != "open")
    rescued = sum(1 for s in shipments if s.outcome_action in ("reattempt", "address_update", "prepaid"))
    rto = sum(1 for s in shipments if s.status == "rto" or s.outcome_action == "rto")
    opted_out = sum(1 for s in shipments if s.opt_out or s.status == "opted_out")
    awaiting_ops = sum(1 for s in shipments if s.status == "awaiting_ops")
    human_takeover = sum(1 for s in shipments if s.human_takeover or s.status == "human_takeover")
    resolved = sum(1 for s in shipments if s.status in ("resolved", "rto", "opted_out", "closed_politely"))
    open_count = sum(1 for s in shipments if s.status == "open")

    durations_min: list[float] = []
    for s in shipments:
        if s.resolved_at and s.created_at:
            c = s.created_at
            r = s.resolved_at
            if c.tzinfo is not None and r.tzinfo is None:
                c = c.replace(tzinfo=None)
            elif r.tzinfo is not None and c.tzinfo is None:
                r = r.replace(tzinfo=None)
            diff_min = max(0.0, (r - c).total_seconds() / 60.0)
            durations_min.append(diff_min)

    avg_ttr = round(sum(durations_min) / len(durations_min), 1) if durations_min else None
    median_ttr = round(float(statistics.median(durations_min)), 1) if durations_min else None

    rescued_pct = round((rescued / contacted) * 100.0, 1) if contacted else 0.0
    contact_pct = round((contacted / total) * 100.0, 1) if total else 0.0

    # AI usage costs
    conversation_ids = {c.id for s in shipments for c in s.conversations}
    logs = [l for l in db.query(AIUsageLog).all() if l.conversation_id in conversation_ids]
    total_cost_inr = round(sum(l.estimated_cost_inr for l in logs), 4)
    cost_per_rescued = round(total_cost_inr / rescued, 4) if rescued else None
    gemini_calls = sum(1 for l in logs if l.provider == "gemini")
    det_calls = sum(1 for l in logs if l.provider == "deterministic")

    by_reason = [{"name": k, "value": v} for k, v in collections.Counter(s.reason_code for s in shipments).most_common()]
    by_status = [{"name": k, "value": v} for k, v in collections.Counter(s.status for s in shipments).most_common()]
    by_outcome = [{"name": k or "pending", "value": v} for k, v in collections.Counter(s.outcome_action for s in shipments).most_common()]

    convs = db.query(Conversation).all()
    by_language = [{"name": k, "value": v} for k, v in collections.Counter(c.language for c in convs).most_common()]

    def performance(key):
        groups = collections.defaultdict(list)
        for s in shipments:
            groups[key(s)].append(s)
        out = []
        for name, rows in sorted(groups.items()):
            n_contacted = sum(1 for s in rows if s.contacted_at is not None)
            n_rescued = sum(1 for s in rows if s.outcome_action in ("reattempt", "address_update", "prepaid"))
            out.append({
                "name": name, "total": len(rows), "contacted": n_contacted, "rescued": n_rescued,
                "rto": sum(1 for s in rows if s.outcome_action == "rto"),
                "rescue_percentage": round(100 * n_rescued / n_contacted, 1) if n_contacted else 0.0,
            })
        return out

    def language_of(s):
        latest = max(s.conversations, key=lambda c: c.created_at, default=None)
        return latest.language if latest else "not contacted"

    return {
        "resolution_rate_percentage": round(100 * resolved / contacted, 1) if contacted else 0.0,
        "rto_rate_percentage": round(100 * rto / contacted, 1) if contacted else 0.0,
        "ai_cost_per_conversation_inr": round(total_cost_inr / len(conversation_ids), 4) if conversation_ids else None,
        "performance_by_language": performance(language_of),
        "performance_by_reason": performance(lambda s: s.reason_code),
        "total_shipments": total,
        "demo_shipments": demo_count,
        "tms_shipments": tms_count,
        "contacted_count": contacted,
        "resolved_count": resolved,
        "rescued_count": rescued,
        "rto_count": rto,
        "opted_out_count": opted_out,
        "awaiting_ops_count": awaiting_ops,
        "human_takeover_count": human_takeover,
        "open_count": open_count,
        "rescued_percentage": rescued_pct,
        "contact_rate_percentage": contact_pct,
        "avg_time_to_resolve_minutes": avg_ttr,
        "median_time_to_resolve_minutes": median_ttr,
        "total_ai_cost_inr": total_cost_inr,
        "cost_per_rescued_inr": cost_per_rescued,
        "ai_calls_gemini": gemini_calls,
        "ai_calls_deterministic": det_calls,
        "by_reason": by_reason,
        "by_status": by_status,
        "by_language": by_language,
        "by_outcome": by_outcome,
    }
