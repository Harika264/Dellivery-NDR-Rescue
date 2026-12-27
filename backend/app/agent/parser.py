from __future__ import annotations

import datetime as dt
import re
from typing import Any

from app.dates import is_valid_reattempt_date, resolve_day_offset_to_date, today_ist

# --- Affirmation / Rejection (Unicode-safe for Devanagari & Tamil combining marks) ---
_CONFIRM_YES_RE = re.compile(
    r"^\s*(?:(?:yes|yeah|yep|yup|ok|okay|sure|confirm|confirmed|correct|right|haan|han|ha|haanji|sahi|theek|thik|yes\s*,?\s*correct|haan\s*,?\s*sahi\s+hai|ok\s+confirmed)\b"
    r"|हाँ|हां|जी\s*हाँ|सही\s+है|हाँ\s*,?\s*सही\s+है|ஆம்|ஆமாம்|சரி|ஆம்\s*,?\s*சரி)",
    re.IGNORECASE,
)

_CONFIRM_NO_RE = re.compile(
    r"^\s*(?:(?:no|nope|nah|cancel\s+that|wrong|change|nahi|nahin|galat)\b|नहीं|गलत|இல்லை|தவறு)",
    re.IGNORECASE,
)

# --- Intent triggers ---
_PREPAID_RE = re.compile(
    r"\bphone\s*pe\b|\bonline\s+(?:de|kar)\s*(?:dunga|dungi|denge|du|doon)\b|"
    r"\b(?:prepaid|pay\s+online|online\s+pay(?:ment)?|upi|gpay|phonepe|paytm|card|net\s*banking|link\s+bhej|pay\s+karta|pay\s+karti|payment\s+link)\b"
    r"|ऑनलाइन\s*भुगतान|यूपीआई|प्रीपेड|ऑनलाइन\s*पे|ஆன்லைனில்|ஆன்லைன்|ப்ரீபெய்ட்|யூபிஐ",
    re.IGNORECASE,
)

_RTO_RE = re.compile(
    r"\bnot\s+interested\b|\bsend\s+it\s+back\b|\bnahi\s+lena\b|\bnahi\s+chahiye\b|नहीं\s*लेना|தேவையில்லை|"
    r"\b(?:never\s+ordered|didn'?t\s+order|did\s+not\s+order|not\s+ordered|don'?t\s+want|do\s+not\s+want|no\s+longer\s+need|refus\w*|cancel\s+(?:it|order|this|karo|kardo|kar\s+do)|return\s+(?:it|order|to\s+sender|karo)|wapas\s+le\s*jao|wapas\s+bhej|order\s+hi\s+nahi\s+kiya|maine\s+order\s+nahi|nahi\s+chahiye)\b"
    r"|ऑर्डर\s*नहीं\s*किया|नहीं\s*चाहिए|वापस\s*ले\s*जाइ?ए|रद्द\s*कर|आर्डर\s*नहीं|ஆர்டர்\s*செய்யவில்லை|வேண்டாம்|ரத்து\s*செய்யுங்கள்|திருப்பி\s*அனுப்பு",
    re.IGNORECASE,
)

_ADDRESS_TRIGGER_RE = re.compile(
    r"\b(?:address|house\s*no|flat\s*(?:no)?|plot\s*(?:no)?|pincode|pin\s*code|landmark|wrong\s+address|galat\s+hai|pata\s+galat|near|ke\s+paas|door\s*no|sector|lane|colony|nagar|apartments?|extension)\b"
    r"|पता|मकान|फ्लैट|पिनकोड|लैंडमार्क|के\s*पास|முகவரி|பின்கோடு|அருகில்",
    re.IGNORECASE,
)


_YES_WORDS = {
    "yes", "yeah", "yep", "yup", "ok", "okay", "sure", "confirm", "confirmed", "correct", "right",
    "please", "pls", "thanks", "thank", "you", "it", "is", "thats", "go", "ahead",
    "haan", "han", "ha", "haanji", "ji", "sahi", "theek", "thik", "hai",
    "हाँ", "हां", "जी", "सही", "है", "ठीक", "ஆம்", "ஆமாம்", "சரி",
}
_YES_CORE = _YES_WORDS - {"please", "pls", "thanks", "thank", "you", "it", "is", "thats", "ji", "hai", "है", "जी"}


def parse_confirmation(text: str) -> str | None:
    t = (text or "").strip().lower().replace("'", "")
    words = [w for w in re.split(r"[\s,.!।?]+", t) if w]
    if not words:
        return None
    if all(w in _YES_WORDS for w in words) and any(w in _YES_CORE for w in words):
        return "yes"
    if _CONFIRM_NO_RE.search(t) and len(t) <= 24:
        return "no"
    return None


def _has_word(text: str, words: tuple[str, ...]) -> bool:
    """Whole-word match for Latin words; substring match for Indic scripts."""
    return any(
        re.search(rf"(?<![a-z]){re.escape(w)}(?![a-z])", text) if w.isascii() else w in text
        for w in words
    )


def parse_slot(text: str) -> str | None:
    t = (text or "").lower()
    if _has_word(t, ("morning", "subah", "सुबह", "காலை")):
        return "morning"
    if _has_word(t, ("afternoon", "dopahar", "noon", "दोपहर", "மதியம்")):
        return "afternoon"
    if _has_word(t, ("evening", "shaam", "sham", "शाम", "மாலை")):
        return "evening"
    return None


def parse_day_offset(text: str) -> tuple[int | None, bool]:
    """
    Parse relative day offsets (0=today, 1=tomorrow, 2=day after tomorrow, 3=+3 days).
    Also checks explicit YYYY-MM-DD dates and weekday names (detecting Sunday!).
    Returns (day_offset_or_none, mentioned_sunday).
    """
    t = (text or "").lower()

    # Check explicit Sunday mention
    if any(k in t for k in ("sunday", "ravivar", "रविवार", "ஞாயிறு", "ஞாயிற்றுக்கிழமை")):
        return None, True

    # Check explicit ISO date YYYY-MM-DD
    iso_m = re.search(r"\b(20\d{2}-\d{2}-\d{2})\b", t)
    if iso_m:
        try:
            d = dt.date.fromisoformat(iso_m.group(1))
            base = today_ist()
            ok, reason = is_valid_reattempt_date(d, base)
            if reason == "sunday":
                return None, True
            if ok:
                return (d - base).days, False
        except ValueError:
            pass

    # Day after tomorrow MUST be checked before "tomorrow" / "நாளை"
    if (
        "day after tomorrow" in t
        or "day after" in t
        or _has_word(t, ("parso", "parson"))
        or "परसों" in t
        or "நாளை மறுநாள்" in t
    ):
        return 2, False

    if "in 3 days" in t or "3 days" in t or "after 2 days" in t or "3 दिन" in t or "3 நாட்களில்" in t:
        return 3, False

    if _has_word(t, ("tomorrow", "tmrw", "tmr", "kal")) or "कल" in t or "நாளை" in t:
        return 1, False

    if _has_word(t, ("today", "aaj")) or "आज" in t or "இன்று" in t:
        return 0, False

    # Weekday names: the next such day, if it falls inside the allowed window.
    for index, day in enumerate(("monday", "tuesday", "wednesday", "thursday", "friday", "saturday")):
        if _has_word(t, (day,)):
            ahead = (index - today_ist().weekday()) % 7
            return (ahead if ahead <= 3 else None), False

    return None, False


def extract_pincode_candidate(text: str) -> tuple[str | None, bool]:
    """
    Extract pincode candidate from text.
    Returns (pincode_str_or_none, is_exact_6_digits).
    Detects malformed 4-5 or 7+ digit pincodes (e.g. 'pincode 41102', 'पिनकोड 80001', '64101').
    """
    t = text or ""

    # Explicit pincode label first (catches 5-digit invalid pincodes like 'pincode 41102')
    labeled = re.search(
        r"(?:pincode|pin\s*code|pin|पिनकोड|பின்கோடு)\s*[:\-]?\s*(\d{4,8})",
        t,
        re.IGNORECASE,
    )
    if labeled:
        val = labeled.group(1)
        return val, bool(re.fullmatch(r"[1-9]\d{5}", val))

    # Exact 6-digit standalone Indian pincode
    exact = re.findall(r"(?<!\d)([1-9]\d{5})(?!\d)", t)
    if exact:
        return exact[-1], True

    # Bare 5-digit number at end of address correction (e.g., "Sorry, 41102" or "... , 40002")
    short = re.findall(r"(?<!\d)(\d{5})(?!\d)", t)
    if short:
        return short[-1], False

    return None, False


def extract_address_parts(text: str) -> dict[str, str | None]:
    """
    Extract line1, landmark, and pincode candidate from English, Hindi, Hinglish, or Tamil text.
    """
    raw = (text or "").strip()
    pincode, pin_valid_len = extract_pincode_candidate(raw)

    # Extract landmark
    landmark: str | None = None
    lm_patterns = [
        # English: "near SBI ATM", "landmark Government school", "opp Metro Station"
        r"(?:landmark\s*[:\-]?\s*|near\s+|opposite\s+|opp\.?\s+|behind\s+)([^,।\n]+)",
        # Hinglish: "Reliance Fresh ke paas", "SBI ATM ke samne"
        r",\s*([^,।\n]+?)\s+ke\s+(?:paas|pas|samne|peeche|bagal)",
        # Hindi: "Reliance Fresh के पास"
        r",\s*([^,।\n]+?)\s+के\s+(?:पास|सामने|पीछे|बगल)",
        # Tamil: "Hanuman temple அருகில்"
        r",\s*([^,।\n]+?)\s+அருகில்",
    ]
    for pat in lm_patterns:
        m = re.search(pat, raw, re.IGNORECASE)
        if m:
            cand = m.group(1).strip(" .।,:-")
            # Strip trailing pincode wording if captured inside landmark
            cand = re.sub(r"\s*(?:pincode|pin\s*code|पिनकोड|பின்கோடு)?\s*\d{4,8}\s*$", "", cand, flags=re.IGNORECASE).strip(" ,.-:")
            if cand and len(cand) >= 2:
                landmark = cand
                break

    # Extract line1 by removing lead-in phrases, landmark clause, and pincode clause
    cleaned = raw
    lead_ins = [
        r"^(?:the\s+)?address\s+is\s+wrong\.?\s*(?:it\s+is\s+|new\s+address\s*[:\-]?\s*)?",
        r"^wrong\s+address\.?\s*(?:it\s+is\s+|full\s+address\s*[:\-]?\s*)?",
        r"^house\s+no\.?\s+is\s+missing\.?\s*(?:full\s+address\s*[:\-]?\s*)?",
        r"^(?:full|new|correct|updated)\s+address\s*[:\-]?\s*",
        r"^address\s+galat\s+hai\.?\s*",
        r"^ghar\s+ka\s+number\s+missing\s+tha\.?\s*",
        r"^pata\s+galat\s+hai\.?\s*",
        r"^पता\s+गलत\s+है[।.\s]*",
        r"^முகவரி\s+தவறு[.\s]*",
    ]
    for pat in lead_ins:
        cleaned = re.sub(pat, "", cleaned, flags=re.IGNORECASE).strip()

    # Cut off from landmark or pincode onward
    cut_patterns = [
        r",\s*(?:landmark\s*[:\-]?|near\s+|opposite\s+|opp\.?\s+|behind\s+).*",
        r",\s*[^,।]+?\s+ke\s+(?:paas|pas|samne|peeche|bagal).*",
        r",\s*[^,।]+?\s+के\s+(?:पास|सामने|पीछे|बगल).*",
        r",\s*[^,।]+?\s+அருகில்.*",
        r",\s*(?:pincode|pin\s*code|पिनकोड|பின்கோடு).*",
        r",\s*\d{4,8}\s*$",
    ]
    line1_cand = cleaned
    for pat in cut_patterns:
        line1_cand = re.sub(pat, "", line1_cand, flags=re.IGNORECASE).strip(" ,।.-:")

    # Only treat line1 as valid if it contains street/house-like text (not just "Sorry, 411021")
    line1: str | None = None
    if pincode and re.fullmatch(r"\D{0,20}?\d{4,8}(?:\s+(?:hai|है))?[\s.।]*", raw, re.IGNORECASE):
        line1_cand = ""
    if line1_cand and len(line1_cand) >= 6 and not re.fullmatch(r"(?:sorry|माफ़ कीजिए|மன்னிக்கவும்|it is|hai)?[\s,.\-:\d]*", line1_cand, re.IGNORECASE):
        if not re.match(r"^(?:sorry|maaf|माफ़|மன்னிக்கவும்)\b", line1_cand, re.IGNORECASE):
            line1 = line1_cand

    return {
        "line1": line1,
        "landmark": landmark,
        "pincode": pincode,
        "pincode_format_valid": "true" if pin_valid_len else ("false" if pincode else "missing"),
    }


def detect_intent_deterministic(text: str, reason_code: str = "") -> dict[str, Any]:
    """Extract structured intent + slots without calling any external LLM."""
    t = (text or "").strip()

    # Check prepaid first (e.g., "cash nahi tha, UPI link bhej do")
    if _PREPAID_RE.search(t):
        return {"intent": "prepaid"}

    # Check RTO / refused / never ordered
    if _RTO_RE.search(t):
        return {"intent": "rto", "reason": "not_ordered" if re.search(r"never|didn'?t|did not|nahi kiya|नहीं किया|செய்யவில்லை", t, re.I) else "customer_refused"}

    # Check address update
    addr = extract_address_parts(t)
    has_addr_cue = bool(_ADDRESS_TRIGGER_RE.search(t)) or bool(addr["landmark"]) or (addr["pincode"] is not None and addr["line1"] is not None)
    offset, sunday = parse_day_offset(t)
    is_schedule = offset is not None or sunday or parse_slot(t) is not None
    if is_schedule and not (_ADDRESS_TRIGGER_RE.search(t) or addr["landmark"] or addr["pincode"]):
        return {"intent": "reattempt", "day_offset": offset, "slot": parse_slot(t), "mentioned_sunday": sunday}
    if has_addr_cue or (reason_code == "ADDRESS_ISSUE" and (addr["pincode"] or addr["line1"] or addr["landmark"])):
        return {"intent": "address_update", **addr}

    # Check reattempt (date/slot)
    day_offset, mentioned_sunday = parse_day_offset(t)
    slot = parse_slot(t)
    if mentioned_sunday:
        return {"intent": "reattempt", "day_offset": None, "slot": slot, "mentioned_sunday": True}
    if day_offset is not None or slot is not None:
        return {"intent": "reattempt", "day_offset": day_offset, "slot": slot, "mentioned_sunday": False}

    # Standalone confirmation yes
    if _CONFIRM_YES_RE.search(t) and reason_code in ("CUSTOMER_NOT_REACHABLE", "FUTURE_DELIVERY_REQUESTED"):
        return {"intent": "wants_reattempt"}

    # Pure pincode correction reply (e.g., "Sorry, 411021 hai")
    if addr["pincode"] is not None:
        return {"intent": "address_update", **addr}

    return {"intent": "unclear"}


def resolve_reattempt_date_from_offset(day_offset: int | None, ref_date: dt.date | None = None) -> tuple[dt.date | None, bool]:
    if day_offset is None:
        return None, False
    return resolve_day_offset_to_date(day_offset, ref_date=ref_date)
