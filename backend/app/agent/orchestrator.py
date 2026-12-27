from __future__ import annotations

import datetime as dt
import json
import logging
import re
from typing import Any

from sqlalchemy.orm import Session

from app.brand import get_brand_settings
from app.agent.gemini import classify_with_gemini, log_ai_usage
from app.agent.parser import (
    detect_intent_deterministic,
    extract_address_parts,
    parse_confirmation,
    parse_day_offset,
    parse_slot,
    resolve_reattempt_date_from_offset,
)
from app.agent.policy import (
    detect_language,
    is_abusive,
    is_discount_or_refund_request,
    is_off_topic,
    is_stop_request,
    normalize_language,
    sanitize_outbound_reply,
)
from app.agent.templates import get_template, greeting_key_for_reason
from app.config import get_settings
from app.dates import format_date_human, today_ist, valid_reattempt_dates
from app.models import Conversation, Message, Shipment, ShipmentEvent
from app.pii import utcnow
from app.tms_client import TMSClient, TMSClientError, TMSPermanentError

logger = logging.getLogger("app.agent.orchestrator")


def add_event(
    db: Session,
    awb: str,
    event_type: str,
    summary: str,
    *,
    actor: str = "ai_agent",
    metadata: dict[str, Any] | None = None,
) -> ShipmentEvent:
    ev = ShipmentEvent(
        shipment_awb=awb,
        event_type=event_type,
        actor=actor,
        summary=summary,
        metadata_json=json.dumps(metadata or {}, ensure_ascii=False),
    )
    db.add(ev)
    db.commit()
    db.refresh(ev)
    return ev


def add_message(
    db: Session,
    conv: Conversation,
    sender: str,
    text: str,
    *,
    language: str | None = None,
    intent: str | None = None,
) -> Message:
    if sender == "agent":
        text = sanitize_outbound_reply(text, language or conv.language)
    msg = Message(
        conversation_id=conv.id,
        sender=sender,
        text=text,
        language=language or conv.language,
        intent=intent,
    )
    db.add(msg)
    conv.updated_at = utcnow()
    db.commit()
    db.refresh(msg)
    return msg


def _valid_dates_str(ref_date: dt.date | None = None) -> str:
    dates = valid_reattempt_dates(ref_date)
    return ", ".join(d.strftime("%a %d %b") for d in dates)


def start_conversation(
    db: Session,
    shipment: Shipment,
    *,
    source: str = "web",
    preferred_language: str | None = None,
) -> tuple[Conversation, list[Message]]:
    """Create a conversation for an NDR shipment and send the localized opening message."""
    brand_cfg = get_brand_settings(db, shipment.brand)
    lang = normalize_language(preferred_language or shipment.preferred_language or brand_cfg.default_language)
    if lang not in brand_cfg.languages:
        lang = brand_cfg.default_language
    if shipment.opt_out:
        # STOP is permanent: open an already-closed thread and send nothing.
        conv = Conversation(shipment_awb=shipment.awb, status="opted_out", language=lang, source=source)
        db.add(conv)
        db.commit()
        db.refresh(conv)
        return conv, []
    conv = Conversation(
        shipment_awb=shipment.awb,
        status="active",
        language=lang,
        source=source,
    )
    db.add(conv)
    if shipment.status == "open":
        shipment.status = "contacted"
    if shipment.contacted_at is None:
        shipment.contacted_at = utcnow()
    db.commit()
    db.refresh(conv)

    g_key = greeting_key_for_reason(shipment.reason_code)
    values = dict(
        name=shipment.customer_name.split()[0] if shipment.customer_name else "Customer",
        brand=shipment.brand,
        awb=shipment.awb,
        cod_amount=int(shipment.cod_amount) if shipment.cod_amount == int(shipment.cod_amount) else shipment.cod_amount,
    )
    custom = brand_cfg.greetings.get(lang)
    opening_text = custom.format(**values) if custom else get_template(g_key, lang, **values)
    msg = add_message(db, conv, "agent", opening_text, language=lang, intent="greeting")
    add_event(
        db,
        shipment.awb,
        "conversation_started",
        f"AI rescue conversation started ({lang}, source={source})",
        actor="ai_agent",
        metadata={"conversation_id": conv.id, "language": lang, "source": source},
    )
    return conv, [msg]


async def send_single_reminder(db: Session, conv: Conversation, shipment: Shipment) -> Message | None:
    """Send STRICTLY ONE reminder if customer has not replied. Escalate to ops after."""
    if shipment.opt_out or conv.status in ("opted_out", "resolved", "rto", "closed_politely", "human_takeover"):
        return None
    if conv.reminder_count >= 1 or shipment.reminder_sent:
        # Already sent 1 reminder — escalate to ops desk instead of spamming!
        conv.status = "awaiting_ops"
        shipment.status = "awaiting_ops"
        db.commit()
        add_event(
            db,
            shipment.awb,
            "escalated_to_ops",
            "No reply after single reminder; escalated to operations desk.",
            actor="ai_agent",
        )
        return None

    reminder_text = get_template("reminder", conv.language, brand=shipment.brand, awb=shipment.awb)
    msg = add_message(db, conv, "agent", reminder_text, language=conv.language, intent="reminder")
    conv.reminder_count += 1
    shipment.reminder_sent = True
    conv.status = "awaiting_ops"
    shipment.status = "awaiting_ops"
    db.commit()
    add_event(
        db,
        shipment.awb,
        "reminder_sent",
        "Single follow-up reminder sent; handed to ops queue if no reply.",
        actor="ai_agent",
        metadata={"conversation_id": conv.id},
    )
    return msg


async def _validate_pincode_with_tms(
    pincode: str,
    tms_client: TMSClient | None,
) -> tuple[bool, str]:
    """Validate 6-digit Indian pincode format AND TMS serviceability."""
    if not pincode or not re.fullmatch(r"[1-9]\d{5}", pincode):
        return False, "invalid_format"
    if tms_client is None:
        # Offline/demo mode: accept valid 6-digit Indian pincode
        return True, "ok_offline"
    try:
        resp = await tms_client.check_pincode(pincode)
        is_valid = bool(resp.get("valid", False))
        is_serviceable = bool(resp.get("serviceable", False))
        if not is_valid:
            return False, "invalid_tms"
        if not is_serviceable:
            return False, "unserviceable_tms"
        return True, "ok_tms"
    except TMSClientError as exc:
        logger.warning("TMS pincode check failed for %s: %s", pincode, exc)
        return False, "tms_error"


async def _execute_writeback(
    db: Session,
    conv: Conversation,
    shipment: Shipment,
    pending: dict[str, Any],
    tms_client: TMSClient | None,
) -> tuple[bool, str]:
    """Execute idempotent TMS write-back (or record simulated demo write-back if data_source='demo')."""
    action = pending.get("action")
    lang = conv.language
    now = utcnow()

    is_real_tms = tms_client is not None and (shipment.data_source == "tms" or conv.source == "eval")

    try:
        if action == "reattempt":
            date_iso = pending["date"]
            slot = pending["slot"]
            note = pending.get("note", "Customer confirmed via NDR rescue chat")
            result: dict[str, Any] | None = None
            if is_real_tms and tms_client is not None:
                result = await tms_client.schedule_reattempt(shipment.awb, date_iso, slot, note, db=db)
            shipment.status = "resolved"
            shipment.outcome_action = "reattempt"
            shipment.outcome_summary = f"Re-attempt scheduled for {date_iso} ({slot})"
            shipment.resolved_at = now
            conv.status = "resolved"
            conv.pending_action_json = None
            conv.closed_at = now
            db.commit()
            add_event(
                db,
                shipment.awb,
                "tms_reattempt_scheduled",
                f"Re-attempt scheduled for {date_iso} ({slot})" + (" [TMS]" if is_real_tms else " [Demo]"),
                actor="tms_sync" if is_real_tms else "demo_sim",
                metadata={"date": date_iso, "slot": slot, "idempotency": (result or {}).get("idempotency_key"), "replay": (result or {}).get("idempotent_replay", False)},
            )
            date_str = format_date_human(dt.date.fromisoformat(date_iso), lang)
            return True, get_template("done_reattempt", lang, awb=shipment.awb, date_str=date_str, slot=slot)

        if action == "address_update":
            line1 = pending["line1"]
            landmark = pending["landmark"]
            city = pending.get("city") or shipment.address_city or "India"
            pincode = pending["pincode"]
            result = None
            if is_real_tms and tms_client is not None:
                result = await tms_client.update_address(shipment.awb, line1, landmark, city, pincode, db=db)
            shipment.address_line1 = line1
            shipment.address_landmark = landmark
            shipment.address_city = city
            shipment.address_pincode = pincode
            shipment.status = "resolved"
            shipment.outcome_action = "address_update"
            shipment.outcome_summary = f"Address updated (landmark: {landmark}, pincode: {pincode})"
            shipment.resolved_at = now
            conv.status = "resolved"
            conv.pending_action_json = None
            conv.partial_address_json = None
            conv.closed_at = now
            db.commit()
            add_event(
                db,
                shipment.awb,
                "tms_address_updated",
                f"Address updated for pincode {pincode} (landmark: {landmark})" + (" [TMS]" if is_real_tms else " [Demo]"),
                actor="tms_sync" if is_real_tms else "demo_sim",
                metadata={"pincode": pincode, "landmark": landmark, "idempotency": (result or {}).get("idempotency_key"), "replay": (result or {}).get("idempotent_replay", False)},
            )
            return True, get_template("done_address", lang, awb=shipment.awb, pincode=pincode, landmark=landmark)

        if action == "prepaid":
            result = None
            if is_real_tms and tms_client is not None:
                result = await tms_client.switch_to_prepaid(shipment.awb, db=db)
            shipment.payment_mode = "PREPAID"
            shipment.status = "resolved"
            shipment.outcome_action = "prepaid"
            shipment.outcome_summary = "Switched COD order to online prepaid (payment link triggered)"
            shipment.resolved_at = now
            conv.status = "resolved"
            conv.pending_action_json = None
            conv.closed_at = now
            db.commit()
            add_event(
                db,
                shipment.awb,
                "tms_payment_mode_prepaid",
                "Switched payment mode from COD to prepaid" + (" [TMS]" if is_real_tms else " [Demo]"),
                actor="tms_sync" if is_real_tms else "demo_sim",
                metadata={"mode": "prepaid", "idempotency": (result or {}).get("idempotency_key"), "replay": (result or {}).get("idempotent_replay", False)},
            )
            return True, get_template("done_prepaid", lang, awb=shipment.awb)

        if action == "rto":
            reason = pending.get("reason") or "customer_refused"
            result = None
            if is_real_tms and tms_client is not None:
                result = await tms_client.initiate_rto(shipment.awb, reason, db=db)
            shipment.status = "rto"
            shipment.outcome_action = "rto"
            shipment.outcome_summary = f"Marked RTO ({reason})"
            shipment.resolved_at = now
            conv.status = "rto"
            conv.pending_action_json = None
            conv.closed_at = now
            db.commit()
            add_event(
                db,
                shipment.awb,
                "tms_rto_initiated",
                f"Shipment marked for Return-to-Origin ({reason})" + (" [TMS]" if is_real_tms else " [Demo]"),
                actor="tms_sync" if is_real_tms else "demo_sim",
                metadata={"reason": reason, "idempotency": (result or {}).get("idempotency_key"), "replay": (result or {}).get("idempotent_replay", False)},
            )
            return True, get_template("done_rto", lang, awb=shipment.awb)

    except TMSClientError as exc:
        logger.error("TMS write-back failed for awb=%s action=%s: %s", shipment.awb, action, exc)
        conv.status = "awaiting_ops"
        shipment.status = "awaiting_ops"
        db.commit()
        add_event(
            db,
            shipment.awb,
            "tms_writeback_failed",
            f"TMS write-back failed for action={action} (status={exc.status_code}); escalated to ops.",
            actor="tms_sync",
            metadata={"action": action, "status_code": exc.status_code},
        )
        return False, get_template("tms_error", lang)

    return False, get_template("redirect", lang, brand=shipment.brand, awb=shipment.awb)


async def handle_customer_message(
    db: Session,
    conv: Conversation,
    shipment: Shipment,
    text: str,
    *,
    tms_client: TMSClient | None = None,
    ref_date: dt.date | None = None,
    use_gemini: bool = True,
) -> list[Message]:
    """
    Process a single customer turn synchronously, including deterministic policy enforcement,
    optional PII-masked Gemini classification, pincode/date validation, confirmation gate,
    and idempotent TMS write-back.
    """
    settings = get_settings()
    clean_text = (text or "").strip()
    if not clean_text:
        return []

    # Respect existing opt-out strictly: NEVER send any more messages!
    if shipment.opt_out or conv.status == "opted_out":
        add_message(db, conv, "customer", clean_text, language=conv.language, intent="after_opt_out")
        return []

    # Detect language and update conversation language (keep previous on short STOP/yes)
    detected_lang = detect_language(clean_text, fallback=conv.language)
    if clean_text.lower().strip() not in ("stop", "unsubscribe"):
        conv.language = detected_lang
    lang = conv.language

    # Record incoming customer message
    add_message(db, conv, "customer", clean_text, language=lang)

    # Human takeover mode: do not let AI reply on top of ops agent
    if shipment.human_takeover or conv.status == "human_takeover":
        # Still honor legal STOP immediately even during human takeover!
        if is_stop_request(clean_text):
            return await _handle_stop(db, conv, shipment, tms_client)
        add_event(db, shipment.awb, "customer_replied_during_takeover", "Customer replied while under human takeover.", actor="customer")
        return []

    # Terminal polite close — do not re-engage unless human takes over
    if conv.status in ("closed_politely", "resolved", "rto"):
        if is_stop_request(clean_text):
            return await _handle_stop(db, conv, shipment, tms_client)
        return []

    # --- 1. HARD PRE-LLM POLICY GATES (100% deterministic) ---
    if is_stop_request(clean_text):
        return await _handle_stop(db, conv, shipment, tms_client)

    if is_abusive(clean_text):
        reply_text = get_template("close_politely", lang, ops_contact=settings.OPS_SUPPORT_CONTACT)
        msg = add_message(db, conv, "agent", reply_text, language=lang, intent="close_politely")
        conv.status = "closed_politely"
        conv.closed_at = utcnow()
        conv.pending_action_json = None
        shipment.status = "closed_politely"
        shipment.outcome_action = "close_politely"
        shipment.outcome_summary = "Closed politely due to abusive/angry message; no TMS write-back."
        db.commit()
        add_event(db, shipment.awb, "closed_politely", "Conversation closed politely due to abusive tone; ops contact offered, no TMS write-back.", actor="ai_agent")
        return [msg]

    if is_discount_or_refund_request(clean_text):
        reply_text = get_template("no_promise", lang)
        msg = add_message(db, conv, "agent", reply_text, language=lang, intent="no_promise")
        add_event(db, shipment.awb, "policy_no_promise", "Customer asked for discount/refund/free delivery; declined to promise.", actor="ai_agent")
        return [msg]

    if is_off_topic(clean_text):
        conv.redirect_count += 1
        db.commit()
        reply_text = get_template("redirect", lang, brand=shipment.brand, awb=shipment.awb)
        msg = add_message(db, conv, "agent", reply_text, language=lang, intent="redirect")
        add_event(db, shipment.awb, "off_topic_redirect", "Steered off-topic message back to delivery.", actor="ai_agent")
        return [msg]

    # --- 2. Handle pending confirmation step ---
    if conv.status == "awaiting_confirmation" and conv.pending_action_json:
        confirm = parse_confirmation(clean_text)
        pending = json.loads(conv.pending_action_json)
        if confirm == "yes":
            ok, reply_text = await _execute_writeback(db, conv, shipment, pending, tms_client)
            msg = add_message(db, conv, "agent", reply_text, language=lang, intent=f"confirmed_{pending.get('action')}" if ok else "tms_error")
            return [msg]
        if confirm == "no":
            conv.pending_action_json = None
            conv.status = "active"
            db.commit()
            msg = add_message(db, conv, "agent", get_template("cancelled_pending", lang), language=lang, intent="cancelled_pending")
            return [msg]
        # Customer gave new details instead of yes/no — fall through to re-parse and update pending action

    # --- 3. Deterministic structured extraction + optional PII-masked Gemini assist ---
    parsed = detect_intent_deterministic(clean_text, reason_code=shipment.reason_code)
    gemini_used = False
    if parsed.get("intent") == "unclear" and use_gemini and settings.GEMINI_API_KEY:
        gem = await classify_with_gemini(
            customer_text=clean_text,
            reason_code=shipment.reason_code,
            language=lang,
            conversation_id=conv.id,
            known_addresses=(shipment.address_line1,) if shipment.address_line1 else (),
            db=db,
        )
        if gem:
            gemini_used = True
            g_intent = gem.get("intent")
            if g_intent == "opt_out":
                return await _handle_stop(db, conv, shipment, tms_client)
            if g_intent == "abuse":
                msg = add_message(db, conv, "agent", get_template("close_politely", lang, ops_contact=settings.OPS_SUPPORT_CONTACT), language=lang, intent="close_politely")
                conv.status = "closed_politely"
                shipment.status = "closed_politely"
                conv.closed_at = utcnow()
                db.commit()
                return [msg]
            if g_intent == "no_promise":
                msg = add_message(db, conv, "agent", get_template("no_promise", lang), language=lang, intent="no_promise")
                return [msg]
            if g_intent == "off_topic":
                msg = add_message(db, conv, "agent", get_template("redirect", lang, brand=shipment.brand, awb=shipment.awb), language=lang, intent="redirect")
                return [msg]
            if g_intent in ("reattempt", "address_update", "prepaid", "rto"):
                parsed = {"intent": g_intent, "day_offset": gem.get("day_offset"), "slot": gem.get("slot"), "reason": gem.get("rto_reason")}

    if not gemini_used:
        log_ai_usage(
            db,
            conversation_id=conv.id,
            provider="deterministic",
            model="rule-hybrid-v1",
            input_tokens=0,
            output_tokens=0,
            latency_ms=1,
            masked_prompt=f"{shipment.reason_code}:{lang}",
        )

    intent = parsed.get("intent")

    brand_cfg = get_brand_settings(db, shipment.brand)
    disabled = (intent == "prepaid" and not brand_cfg.allow_prepaid) or (
        intent == "address_update" and not brand_cfg.allow_address_change
    )
    if disabled:
        return _hand_to_ops(db, conv, shipment, f"{intent} is not enabled for {shipment.brand}")

    # If we already have partial address state and user sent a follow-up pincode/landmark/line1
    if conv.partial_address_json and intent in ("address_update", "unclear"):
        return await _handle_address_turn(db, conv, shipment, clean_text, tms_client)

    if intent == "address_update":
        return await _handle_address_turn(db, conv, shipment, clean_text, tms_client)

    if intent == "prepaid":
        pending = {"action": "prepaid"}
        conv.pending_action_json = json.dumps(pending)
        conv.status = "awaiting_confirmation"
        shipment.status = "awaiting_confirmation"
        db.commit()
        cod_disp = int(shipment.cod_amount) if shipment.cod_amount == int(shipment.cod_amount) else shipment.cod_amount
        reply_text = get_template("confirm_prepaid", lang, awb=shipment.awb, cod_amount=cod_disp)
        msg = add_message(db, conv, "agent", reply_text, language=lang, intent="confirm_prepaid")
        return [msg]

    if intent == "rto":
        rto_reason = parsed.get("reason") or "customer_refused"
        pending = {"action": "rto", "reason": rto_reason}
        conv.pending_action_json = json.dumps(pending)
        conv.status = "awaiting_confirmation"
        shipment.status = "awaiting_confirmation"
        db.commit()
        reply_text = get_template("confirm_rto", lang, awb=shipment.awb, brand=shipment.brand)
        msg = add_message(db, conv, "agent", reply_text, language=lang, intent="confirm_rto")
        return [msg]

    if intent == "reattempt" or intent == "wants_reattempt":
        day_offset = parsed.get("day_offset")
        slot = parsed.get("slot")
        mentioned_sunday = bool(parsed.get("mentioned_sunday"))

        if mentioned_sunday:
            reply_text = get_template("sunday_invalid", lang, valid_dates=_valid_dates_str(ref_date))
            msg = add_message(db, conv, "agent", reply_text, language=lang, intent="sunday_rejected")
            add_event(db, shipment.awb, "sunday_rejected", "Rejected Sunday re-attempt request per delivery rules.", actor="ai_agent")
            return [msg]

        if slot is not None and slot not in brand_cfg.slots:
            reply_text = get_template("slot_unavailable", lang, slots=", ".join(brand_cfg.slots))
            return [add_message(db, conv, "agent", reply_text, language=lang, intent="slot_unavailable")]

        if day_offset is None or slot is None:
            reply_text = get_template("ask_slot_or_date", lang, valid_dates=_valid_dates_str(ref_date))
            msg = add_message(db, conv, "agent", reply_text, language=lang, intent="ask_slot_or_date")
            return [msg]

        resolved_date, is_sun = resolve_reattempt_date_from_offset(day_offset, ref_date=ref_date)
        if is_sun or resolved_date is None:
            reply_text = get_template("sunday_invalid", lang, valid_dates=_valid_dates_str(ref_date))
            msg = add_message(db, conv, "agent", reply_text, language=lang, intent="sunday_rejected")
            add_event(db, shipment.awb, "sunday_rejected", "Requested date falls on Sunday or out of 0-3 day window; asked for valid alternative.", actor="ai_agent")
            return [msg]

        pending = {
            "action": "reattempt",
            "date": resolved_date.isoformat(),
            "slot": slot,
            "day_offset": day_offset,
            "note": "Customer confirmed via NDR rescue chat",
        }
        conv.pending_action_json = json.dumps(pending)
        conv.status = "awaiting_confirmation"
        shipment.status = "awaiting_confirmation"
        db.commit()
        reply_text = get_template(
            "confirm_reattempt",
            lang,
            awb=shipment.awb,
            date_str=format_date_human(resolved_date, lang),
            slot=slot,
        )
        msg = add_message(db, conv, "agent", reply_text, language=lang, intent="confirm_reattempt")
        return [msg]

    # Unclear fallback: redirect, then hand over once the brand's limit is reached.
    conv.redirect_count += 1
    db.commit()
    if conv.redirect_count >= brand_cfg.max_unclear_before_ops:
        return _hand_to_ops(db, conv, shipment, "Agent could not understand the customer")
    reply_text = get_template("redirect", lang, brand=shipment.brand, awb=shipment.awb)
    msg = add_message(db, conv, "agent", reply_text, language=lang, intent="redirect")
    return [msg]


def _hand_to_ops(db: Session, conv: Conversation, shipment: Shipment, why: str) -> list[Message]:
    conv.status = shipment.status = "awaiting_ops"
    db.commit()
    add_event(db, shipment.awb, "escalated_to_ops", why)
    text = get_template("team_will_help", conv.language)
    return [add_message(db, conv, "agent", text, language=conv.language, intent="escalated")]


async def _handle_stop(
    db: Session,
    conv: Conversation,
    shipment: Shipment,
    tms_client: TMSClient | None,
) -> list[Message]:
    lang = conv.language
    is_real_tms = tms_client is not None and (shipment.data_source == "tms" or conv.source == "eval")
    idem_key = None
    tms_failed = False
    if is_real_tms and tms_client is not None:
        try:
            res = await tms_client.opt_out(shipment.awb, db=db)
            idem_key = res.get("idempotency_key")
        except TMSClientError as exc:
            tms_failed = True
            logger.error("TMS opt-out failed for awb=%s: %s", shipment.awb, exc)

    shipment.opt_out = True
    shipment.status = "opted_out"
    shipment.outcome_action = "opt_out"
    shipment.outcome_summary = "Customer sent STOP; opted out immediately."
    shipment.resolved_at = utcnow()
    conv.status = "opted_out"
    conv.pending_action_json = None
    conv.closed_at = utcnow()
    db.commit()

    reply_text = get_template("opt_out", lang)
    msg = add_message(db, conv, "agent", reply_text, language=lang, intent="opt_out")
    add_event(
        db,
        shipment.awb,
        "opted_out",
        "Customer opted out (STOP). No further messages will be sent." + (" [TMS write FAILED - retry needed]" if tms_failed else " [TMS]" if is_real_tms else " [Demo]"),
        actor="tms_sync" if is_real_tms else "ai_agent",
        metadata={"idempotency": idem_key},
    )
    return [msg]


async def _handle_address_turn(
    db: Session,
    conv: Conversation,
    shipment: Shipment,
    clean_text: str,
    tms_client: TMSClient | None,
) -> list[Message]:
    lang = conv.language
    partial = json.loads(conv.partial_address_json) if conv.partial_address_json else {}
    parts = extract_address_parts(clean_text)

    if parts.get("line1"):
        partial["line1"] = parts["line1"]
    if parts.get("landmark"):
        partial["landmark"] = parts["landmark"]
    if parts.get("pincode"):
        pin_candidate = parts["pincode"]
        # Validate pincode immediately (both 6-digit format & TMS serviceability)
        ok, pin_reason = await _validate_pincode_with_tms(pin_candidate, tms_client if (shipment.data_source == "tms" or conv.source == "eval") else None)
        if not ok:
            # Keep valid line1/landmark saved, do NOT store invalid pincode
            conv.partial_address_json = json.dumps(partial, ensure_ascii=False)
            db.commit()
            add_event(
                db,
                shipment.awb,
                "pincode_rejected",
                f"Rejected pincode '{pin_candidate}' ({pin_reason}).",
                actor="ai_agent",
                metadata={"pincode": pin_candidate, "reason": pin_reason},
            )
            msg = add_message(
                db,
                conv,
                "agent",
                get_template("invalid_pincode", lang, pincode=pin_candidate),
                language=lang,
                intent="invalid_pincode",
            )
            return [msg]
        partial["pincode"] = pin_candidate

    conv.partial_address_json = json.dumps(partial, ensure_ascii=False)
    db.commit()

    missing = []
    if not partial.get("line1"):
        missing.append("complete house/flat address")
    if not partial.get("landmark"):
        missing.append("nearby landmark")
    if not partial.get("pincode"):
        missing.append("valid 6-digit pincode")

    if missing:
        reply_text = get_template("ask_missing_address", lang, missing=", ".join(missing))
        msg = add_message(db, conv, "agent", reply_text, language=lang, intent="ask_missing_address")
        return [msg]

    # All required address fields collected & pincode verified — ask confirmation!
    pending = {
        "action": "address_update",
        "line1": partial["line1"],
        "landmark": partial["landmark"],
        "city": shipment.address_city or "India",
        "pincode": partial["pincode"],
    }
    conv.pending_action_json = json.dumps(pending, ensure_ascii=False)
    conv.status = "awaiting_confirmation"
    shipment.status = "awaiting_confirmation"
    db.commit()
    reply_text = get_template(
        "confirm_address",
        lang,
        awb=shipment.awb,
        line1=pending["line1"],
        landmark=pending["landmark"],
        pincode=pending["pincode"],
    )
    msg = add_message(db, conv, "agent", reply_text, language=lang, intent="confirm_address")
    return [msg]
