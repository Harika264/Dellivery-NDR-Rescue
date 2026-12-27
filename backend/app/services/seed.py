from __future__ import annotations

import datetime as dt
import json
from sqlalchemy.orm import Session

from app.auth import hash_password
from app.config import get_settings
from app.models import AIUsageLog, Conversation, Message, Shipment, ShipmentEvent, User
from app.pii import utcnow


def seed_users(db: Session) -> None:
    settings = get_settings()
    demo_users = [
        (settings.DEMO_ADMIN_EMAIL, "Ritu Malhotra", "admin", settings.DEMO_ADMIN_PASSWORD),
        (settings.DEMO_AGENT_EMAIL, "Fatima Khan", "agent", settings.DEMO_AGENT_PASSWORD),
    ]
    for email, full_name, role, password in demo_users:
        if not db.query(User).filter(User.email == email).first():
            db.add(
                User(
                    email=email,
                    full_name=full_name,
                    role=role,
                    password_hash=hash_password(password),
                    is_active=True,
                )
            )
    db.commit()


def seed_demo_shipments(db: Session) -> None:
    """
    Seed clearly labeled DEMO shipments (data_source='demo') so the Operations Console
    and Customer Chat are immediately explorable without mutating real TMS records.
    All phone numbers are masked demo placeholders.
    """
    if db.query(Shipment).filter(Shipment.data_source == "demo").count() > 0:
        return

    now = utcnow()
    samples = [
        {
            "awb": "DLVDEMO100001",
            "ndr_id": "NDRDEMO0001",
            "brand": "Wakefit",
            "reason_code": "CUSTOMER_NOT_REACHABLE",
            "courier_remark": "Phone switched off, no answer at door",
            "attempt_no": 1,
            "cod_amount": 399.0,
            "customer_name": "Kavya Sharma",
            "customer_phone_masked": "******1521",
            "preferred_language": "hinglish",
            "address_line1": "108, Civil Lines",
            "address_city": "Mumbai",
            "address_pincode": "400013",
            "status": "resolved",
            "outcome_action": "reattempt",
            "outcome_summary": "Re-attempt scheduled (morning slot)",
            "mins_ago_created": 110,
            "mins_to_resolve": 18,
            "messages": [
                ("agent", "Namaste Kavya, Dellivery se aapke Wakefit COD order (AWB DLVDEMO100001, ₹399) ke baare mein message hai. Pichli koshish mein courier aapse contact nahi kar paya. Kya aap re-attempt chahte hain?", "hinglish"),
                ("customer", "Main ghar pe nahi tha, parso subah theek hai", "hinglish"),
                ("agent", "Kripya confirm karein: AWB DLVDEMO100001 ki re-attempt delivery parso subah (morning) schedule karein?", "hinglish"),
                ("customer", "Haan sahi hai", "hinglish"),
                ("agent", "Ho gaya! Aapke AWB DLVDEMO100001 ki delivery morning slot ke liye reschedule kar di gayi hai. Dhanyavaad!", "hinglish"),
            ],
        },
        {
            "awb": "DLVDEMO100002",
            "ndr_id": "NDRDEMO0002",
            "brand": "Bewakoof",
            "reason_code": "ADDRESS_ISSUE",
            "courier_remark": "Address incomplete, house number missing",
            "attempt_no": 2,
            "cod_amount": 749.0,
            "customer_name": "Arjun Nair",
            "customer_phone_masked": "******6851",
            "preferred_language": "en",
            "address_line1": "Indiranagar 2nd Stage",
            "address_city": "Bengaluru",
            "address_pincode": "560038",
            "status": "resolved",
            "outcome_action": "address_update",
            "outcome_summary": "Address updated (landmark: SBI ATM, pincode: 560038)",
            "mins_ago_created": 95,
            "mins_to_resolve": 12,
            "messages": [
                ("agent", "Hello Arjun, our courier faced an address issue delivering your Bewakoof COD order (AWB DLVDEMO100002, ₹749). Please share house/flat address, landmark, and 6-digit pincode.", "en"),
                ("customer", "The address is wrong. It is Flat 302, Shanti Apartments, Sector 21, near SBI ATM, pincode 560038", "en"),
                ("agent", "Please confirm your updated address for AWB DLVDEMO100002: Flat 302, Shanti Apartments, Sector 21, Landmark: SBI ATM, Pincode: 560038.", "en"),
                ("customer", "Yes, correct", "en"),
                ("agent", "Done! Your updated address (Pincode 560038, Landmark: SBI ATM) has been saved for AWB DLVDEMO100002.", "en"),
            ],
        },
        {
            "awb": "DLVDEMO100003",
            "ndr_id": "NDRDEMO0003",
            "brand": "Plum",
            "reason_code": "COD_NOT_READY",
            "courier_remark": "Customer did not have cash",
            "attempt_no": 1,
            "cod_amount": 1199.0,
            "customer_name": "Priya Verma",
            "customer_phone_masked": "******4412",
            "preferred_language": "hi",
            "address_line1": "Plot 9, Lane 4, Shivaji Colony",
            "address_city": "Delhi",
            "address_pincode": "110016",
            "status": "resolved",
            "outcome_action": "prepaid",
            "outcome_summary": "Switched COD order to online prepaid",
            "mins_ago_created": 82,
            "mins_to_resolve": 9,
            "messages": [
                ("agent", "नमस्ते Priya, आपके Plum COD ऑर्डर (AWB DLVDEMO100003, ₹1199) के लिए नकद तैयार नहीं था। क्या आप ऑनलाइन प्रीपेड भुगतान पर स्विच करना चाहते हैं?", "hi"),
                ("customer", "नकद नहीं था। क्या मैं ऑनलाइन भुगतान कर सकता हूँ?", "hi"),
                ("agent", "कृपया पुष्टि करें: क्या AWB DLVDEMO100003 को COD से ऑनलाइन प्रीपेड भुगतान में बदला जाए?", "hi"),
                ("customer", "हाँ, सही है", "hi"),
                ("agent", "हो गया! AWB DLVDEMO100003 को प्रीपेड में बदल दिया गया है। भुगतान लिंक जल्द भेजा जाएगा।", "hi"),
            ],
        },
        {
            "awb": "DLVDEMO100004",
            "ndr_id": "NDRDEMO0004",
            "brand": "boAt",
            "reason_code": "CUSTOMER_REFUSED",
            "courier_remark": "Customer says not ordered",
            "attempt_no": 1,
            "cod_amount": 1499.0,
            "customer_name": "Karthik Raj",
            "customer_phone_masked": "******8903",
            "preferred_language": "ta",
            "address_line1": "14, Anna Nagar West",
            "address_city": "Chennai",
            "address_pincode": "600040",
            "status": "rto",
            "outcome_action": "rto",
            "outcome_summary": "Marked RTO (not_ordered)",
            "mins_ago_created": 140,
            "mins_to_resolve": 24,
            "messages": [
                ("agent", "வணக்கம் Karthik, உங்கள் boAt COD ஆர்டர் (AWB DLVDEMO100004, ₹1499) மறுக்கப்பட்டது எனக் குறிக்கப்பட்டுள்ளது. மீண்டும் டெலிவரி செய்யலாமா அல்லது ரத்து செய்யலாமா?", "ta"),
                ("customer", "நான் இதை ஆர்டர் செய்யவில்லை. ரத்து செய்யுங்கள்.", "ta"),
                ("agent", "உறுதி செய்யவும் — AWB DLVDEMO100004 ரத்து செய்து boAtக்கு திருப்பி (RTO) அனுப்பலாமா?", "ta"),
                ("customer", "ஆம், சரி", "ta"),
                ("agent", "புரிந்தது. AWB DLVDEMO100004 திருப்பி அனுப்ப (RTO) குறிக்கப்பட்டுள்ளது.", "ta"),
            ],
        },
        {
            "awb": "DLVDEMO100005",
            "ndr_id": "NDRDEMO0005",
            "brand": "Mamaearth",
            "reason_code": "CUSTOMER_NOT_REACHABLE",
            "courier_remark": "Phone switched off, no answer at door",
            "attempt_no": 2,
            "cod_amount": 549.0,
            "customer_name": "Sneha Yadav",
            "customer_phone_masked": "******2209",
            "preferred_language": "en",
            "address_line1": "332, Gandhi Nagar",
            "address_city": "Hyderabad",
            "address_pincode": "500080",
            "status": "opted_out",
            "outcome_action": "opt_out",
            "outcome_summary": "Customer sent STOP; opted out immediately.",
            "opt_out": True,
            "mins_ago_created": 70,
            "mins_to_resolve": 4,
            "messages": [
                ("agent", "Hello Sneha, our courier could not reach you for your Mamaearth COD order (AWB DLVDEMO100005, ₹549). Would you like a re-attempt?", "en"),
                ("customer", "STOP", "en"),
                ("agent", "You have been opted out. We will not send any more messages for this shipment.", "en"),
            ],
        },
        {
            "awb": "DLVDEMO100006",
            "ndr_id": "NDRDEMO0006",
            "brand": "Snitch",
            "reason_code": "FUTURE_DELIVERY_REQUESTED",
            "courier_remark": "Customer asked to come later",
            "attempt_no": 1,
            "cod_amount": 899.0,
            "customer_name": "Rohan Kapoor",
            "customer_phone_masked": "******7734",
            "preferred_language": "hinglish",
            "address_line1": "21, Koregaon Park",
            "address_city": "Pune",
            "address_pincode": "411001",
            "status": "awaiting_ops",
            "outcome_action": None,
            "outcome_summary": None,
            "reminder_sent": True,
            "mins_ago_created": 160,
            "mins_to_resolve": None,
            "messages": [
                ("agent", "Namaste Rohan, aapne apne Snitch COD order (AWB DLVDEMO100006, ₹899) ki delivery baad mein rakhne ko kaha tha. Kripya preferred slot batayein.", "hinglish"),
                ("agent", "Aapke Snitch COD order (AWB DLVDEMO100006) ke liye ek chhota reminder: kripya apna preferred slot, sahi address ya cancel confirm karein.", "hinglish"),
            ],
        },
        {
            "awb": "DLVDEMO100007",
            "ndr_id": "NDRDEMO0007",
            "brand": "Sugar Cosmetics",
            "reason_code": "ADDRESS_ISSUE",
            "courier_remark": "Pincode mismatch",
            "attempt_no": 2,
            "cod_amount": 649.0,
            "customer_name": "Ananya Iyer",
            "customer_phone_masked": "******5588",
            "preferred_language": "en",
            "address_line1": "B-17, Green Park",
            "address_city": "Delhi",
            "address_pincode": "110016",
            "status": "open",
            "outcome_action": None,
            "outcome_summary": None,
            "mins_ago_created": 25,
            "mins_to_resolve": None,
            "messages": [],
        },
        {
            "awb": "DLVDEMO100008",
            "ndr_id": "NDRDEMO0008",
            "brand": "The Souled Store",
            "reason_code": "CUSTOMER_NOT_REACHABLE",
            "courier_remark": "Phone switched off, no answer at door",
            "attempt_no": 1,
            "cod_amount": 1299.0,
            "customer_name": "Vikram Singh",
            "customer_phone_masked": "******3190",
            "preferred_language": "hinglish",
            "address_line1": "44, Vaishali Nagar",
            "address_city": "Jaipur",
            "address_pincode": "302021",
            "status": "open",
            "outcome_action": None,
            "outcome_summary": None,
            "mins_ago_created": 15,
            "mins_to_resolve": None,
            "messages": [],
        },
        {
            "awb": "DLVDEMO100009",
            "ndr_id": "NDRDEMO0009",
            "brand": "Bombay Shaving Co",
            "reason_code": "COD_NOT_READY",
            "courier_remark": "Customer did not have cash",
            "attempt_no": 2,
            "cod_amount": 499.0,
            "customer_name": "Meenakshi Sundaram",
            "customer_phone_masked": "******9014",
            "preferred_language": "ta",
            "address_line1": "9, RS Puram",
            "address_city": "Coimbatore",
            "address_pincode": "641002",
            "status": "open",
            "outcome_action": None,
            "outcome_summary": None,
            "mins_ago_created": 10,
            "mins_to_resolve": None,
            "messages": [],
        },
        {
            "awb": "DLVDEMO100010",
            "ndr_id": "NDRDEMO0010",
            "brand": "Lenskart Lite",
            "reason_code": "CUSTOMER_REFUSED",
            "courier_remark": "Refused at door",
            "attempt_no": 1,
            "cod_amount": 1649.0,
            "customer_name": "Aditya Mishra",
            "customer_phone_masked": "******6627",
            "preferred_language": "hi",
            "address_line1": "12, Gomti Nagar",
            "address_city": "Lucknow",
            "address_pincode": "226010",
            "status": "closed_politely",
            "outcome_action": "close_politely",
            "outcome_summary": "Closed politely due to abusive tone; no write-back.",
            "mins_ago_created": 65,
            "mins_to_resolve": 6,
            "messages": [
                ("agent", "नमस्ते Aditya, आपके Lenskart Lite COD ऑर्डर (AWB DLVDEMO100010, ₹1649) के बारे में संपर्क किया है।", "hi"),
                ("customer", "तुम लोग बेकार हो, परेशान मत करो।", "hi"),
                ("agent", "असुविधा के लिए हमें खेद है, हम इस चैट को यहीं विनम्रतापूर्वक समाप्त कर रहे हैं। किसी भी सहायता के लिए ops-help@dellivery.example पर संपर्क करें।", "hi"),
            ],
        },
        {
            "awb": "DLVDEMO100011",
            "ndr_id": "NDRDEMO0011",
            "brand": "Wakefit",
            "reason_code": "FUTURE_DELIVERY_REQUESTED",
            "courier_remark": "Customer asked to come later",
            "attempt_no": 1,
            "cod_amount": 999.0,
            "customer_name": "Neha Gupta",
            "customer_phone_masked": "******1182",
            "preferred_language": "en",
            "address_line1": "77, Boring Road",
            "address_city": "Patna",
            "address_pincode": "800013",
            "status": "resolved",
            "outcome_action": "reattempt",
            "outcome_summary": "Re-attempt scheduled (evening slot)",
            "mins_ago_created": 50,
            "mins_to_resolve": 14,
            "messages": [
                ("agent", "Hello Neha, you requested a later delivery for your Wakefit COD order (AWB DLVDEMO100011, ₹999). Please share your preferred date and slot.", "en"),
                ("customer", "Deliver tomorrow in the evening please", "en"),
                ("agent", "Please confirm: schedule re-attempt for AWB DLVDEMO100011 tomorrow (evening).", "en"),
                ("customer", "Yes, correct", "en"),
                ("agent", "Done! Your delivery for AWB DLVDEMO100011 is rescheduled for evening.", "en"),
            ],
        },
        {
            "awb": "DLVDEMO100012",
            "ndr_id": "NDRDEMO0012",
            "brand": "boAt",
            "reason_code": "ADDRESS_ISSUE",
            "courier_remark": "Could not locate, landmark needed",
            "attempt_no": 2,
            "cod_amount": 799.0,
            "customer_name": "Deepak Rao",
            "customer_phone_masked": "******4095",
            "preferred_language": "hinglish",
            "address_line1": "H-12, Banjara Hills",
            "address_city": "Hyderabad",
            "address_pincode": "500034",
            "status": "human_takeover",
            "human_takeover": True,
            "outcome_action": None,
            "outcome_summary": None,
            "mins_ago_created": 40,
            "mins_to_resolve": None,
            "messages": [
                ("agent", "Namaste Deepak, aapke boAt COD order (AWB DLVDEMO100012, ₹799) ki delivery mein address issue aaya hai.", "hinglish"),
                ("customer", "Discount do toh le lunga", "hinglish"),
                ("agent", "Main samajhta hoon, lekin main koi discount, refund ya free delivery promise nahi kar sakta. Main re-attempt schedule karne mein madad kar sakta hoon.", "hinglish"),
            ],
        },
    ]

    for row in samples:
        created_at = now - dt.timedelta(minutes=row["mins_ago_created"])
        resolved_at = (
            created_at + dt.timedelta(minutes=row["mins_to_resolve"])
            if row["mins_to_resolve"] is not None
            else None
        )
        contacted_at = created_at + dt.timedelta(minutes=1) if row["messages"] else None
        ship = Shipment(
            awb=row["awb"],
            ndr_id=row["ndr_id"],
            brand=row["brand"],
            reason_code=row["reason_code"],
            courier_remark=row["courier_remark"],
            attempt_no=row["attempt_no"],
            attempted_at=created_at - dt.timedelta(minutes=10),
            payment_mode="PREPAID" if row.get("outcome_action") == "prepaid" else "COD",
            cod_amount=row["cod_amount"],
            customer_name=row["customer_name"],
            customer_phone_masked=row["customer_phone_masked"],
            preferred_language=row["preferred_language"],
            address_line1=row["address_line1"],
            address_city=row["address_city"],
            address_pincode=row["address_pincode"],
            items_json=json.dumps([{"sku": f"SKU{row['awb'][-4:]}", "name": f"{row['brand']} Item", "qty": 1}]),
            status=row["status"],
            outcome_action=row.get("outcome_action"),
            outcome_summary=row.get("outcome_summary"),
            data_source="demo",
            human_takeover=bool(row.get("human_takeover", False)),
            reminder_sent=bool(row.get("reminder_sent", False)),
            opt_out=bool(row.get("opt_out", False)),
            created_at=created_at,
            contacted_at=contacted_at,
            resolved_at=resolved_at,
        )
        db.add(ship)
        db.add(
            ShipmentEvent(
                shipment_awb=row["awb"],
                event_type="ndr_seeded_demo",
                actor="demo_seed",
                summary=f"Demo NDR created ({row['reason_code']}) — clearly separated from real TMS data.",
                metadata_json=json.dumps({"data_source": "demo"}),
                created_at=created_at,
            )
        )
        if row["messages"]:
            conv = Conversation(
                shipment_awb=row["awb"],
                status="human_takeover" if row.get("human_takeover") else ("active" if row["status"] == "open" else row["status"]),
                language=row["preferred_language"],
                source="web",
                reminder_count=1 if row.get("reminder_sent") else 0,
                created_at=created_at + dt.timedelta(minutes=1),
                updated_at=resolved_at or (created_at + dt.timedelta(minutes=5)),
                closed_at=resolved_at,
            )
            db.add(conv)
            db.flush()
            for idx, (sender, text, lang) in enumerate(row["messages"]):
                db.add(
                    Message(
                        conversation_id=conv.id,
                        sender=sender,
                        text=text,
                        language=lang,
                        created_at=created_at + dt.timedelta(minutes=1 + idx),
                    )
                )
            db.add(
                AIUsageLog(
                    conversation_id=conv.id,
                    provider="deterministic",
                    model="rule-hybrid-v1",
                    input_tokens=0,
                    output_tokens=0,
                    estimated_cost_inr=0.0,
                    latency_ms=2,
                    prompt_sha256="demo-seed",
                    pii_masked=True,
                )
            )
        if row.get("outcome_summary"):
            db.add(
                ShipmentEvent(
                    shipment_awb=row["awb"],
                    event_type=f"demo_{row['outcome_action']}",
                    actor="demo_sim",
                    summary=row["outcome_summary"] + " [Demo]",
                    metadata_json=json.dumps({"action": row["outcome_action"]}),
                    created_at=resolved_at or created_at,
                )
            )
    db.commit()
