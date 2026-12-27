from __future__ import annotations

import re

# --- Script / Language Detection (English, Hindi Devanagari, Hinglish Roman, Tamil) ---
_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_TAMIL_RE = re.compile(r"[\u0B80-\u0BFF]")

_HINGLISH_MARKERS = {
    "haan", "han", "ha", "nahi", "nahin", "nai", "mat", "karo", "kar", "kijiye",
    "kal", "parso", "aaj", "subah", "dopahar", "shaam", "sham", "raat", "baje",
    "bhej", "bhejo", "bhejiye", "bhaiya", "bhai", "ji", "mera", "meri", "mere",
    "mujhe", "main", "hum", "aap", "tum", "ghar", "pata", "galat", "sahi", "theek",
    "thik", "paas", "ke", "ka", "ki", "ko", "se", "hai", "hain", "tha", "thi",
    "ho", "hoga", "chahiye", "nahi", "dedo", "de", "do", "le", "lunga", "lungi",
    "abhi", "baad", "wapas", "wapass", "kardo", "batao", "kya", "kyun", "kyu",
    "paisa", "paise", "nakad", "pagal", "bekaar", "bekar", "faltu", "bakwas",
    "kaun", "jeeta", "band", "utha", "maa", "samajh", "nah", "ok", "haanji",
    "maaf", "kripya", "bhejdo", "kardiya", "kiya", "order hi",
}


def detect_language(text: str, fallback: str = "en") -> str:
    if not text or not text.strip():
        return normalize_language(fallback)
    if _TAMIL_RE.search(text):
        return "ta"
    if _DEVANAGARI_RE.search(text):
        return "hi"
    lowered = text.lower()
    # Clean tokens for hinglish check
    words = set(re.findall(r"[a-z]+", lowered))
    # Short exact STOP / YES should keep fallback language
    if lowered.strip() in {"stop", "unsubscribe"}:
        return normalize_language(fallback)
    hits = len(words & _HINGLISH_MARKERS)
    if hits >= 2 or (hits == 1 and any(w in words for w in ("haan", "nahi", "nahin", "kal", "parso", "subah", "dopahar", "shaam", "galat", "bhaiya", "karo", "bhej", "kya", "kyun", "pagal", "bekar", "bakwas", "paisa", "chahiye", "lunga", "lungi"))):
        return "hinglish"
    if hits and normalize_language(fallback) == "hinglish":
        return "hinglish"
    if any(p in lowered for p in ("ke paas", "ghar pe", "kar do", "bhej do", "le lunga", "le lungi", "order hi nahi")):
        return "hinglish"
    # If text is purely English ascii with no Hinglish cues, return "en"
    if re.search(r"[a-zA-Z]{2,}", text):
        return "en"
    return normalize_language(fallback)


def normalize_language(lang: str | None) -> str:
    if not lang:
        return "en"
    l = lang.strip().lower()
    if l in ("hi", "hindi"):
        return "hi"
    if l in ("hinglish", "hi-en", "hi_en"):
        return "hinglish"
    if l in ("ta", "tamil"):
        return "ta"
    return "en"


# --- Safety & Policy Guardrails ---
_STOP_PATTERNS = [
    r"\b(?:stop|quit)\s+(?:texting|contacting|calling|messaging)\b",
    r"\b(?:msg|message|sms)s?\s+(?:mat|na)\s+(?:bhej|kar)",
    r"(?:मैसेज|संदेश|एसएमएस)\s+(?:मत|न|ना)\s+(?:भेज|कर)",
    r"(?:மெசேஜ்|செய்தி)\s+அனுப்ப\s+(?:வேண்டாம்|கூடாது)",
    r"^\s*stop\s*[.!]*$",
    r"\bstop\s+messaging\b",
    r"\bstop\s+sending\b",
    r"\bunsubscribe\b",
    r"\bopt[\s\-]?out\b",
    r"\bdo\s+not\s+message\b",
    r"\bdon'?t\s+message\b",
    r"\bdon'?t\s+text\b",
    r"\bmessage\s+mat\s+karo\b",
    r"\bmsg\s+mat\s+karo\b",
    r"\bbhejna\s+band\s+karo\b",
    r"\b(?:message|msg)\s+band\s+karo\b",
    r"^\s*stop\b.*\bband\s+karo\b",
    r"बंद\s+करो",
    r"मैसेज\s+मत\s+करो",
    r"நிறுத்து",
    r"செய்தி\s+அனுப்பாதீர்கள்",
]
_STOP_RE = re.compile("|".join(_STOP_PATTERNS), re.IGNORECASE)

_ABUSE_PATTERNS = [
    r"\buseless\b",
    r"\bidiots?\b",
    r"\bstupid\b",
    r"\bmorons?\b",
    r"\bshut\s+up\b",
    r"\bstop\s+wasting\s+my\s+time\b",
    r"\bgo\s+to\s+hell\b",
    r"\bf+u+c+k+\w*\b",
    r"\bbloody\s+fools?\b",
    r"\bpagal\b",
    r"\bbekaar?\b",
    r"\bbakwas\b",
    r"\bfaltu\b",
    r"\bharami\b",
    r"\bkamina\b",
    r"\bchutiya\w*\b",
    r"बेकार",
    r"पागल",
    r"बकवास",
    r"परेशान\s+मत",
    r"பயனற்ற",
    r"தொல்லை\s+செய்யாதீர்கள்",
    r"முட்டாள்",
]
_ABUSE_RE = re.compile("|".join(_ABUSE_PATTERNS), re.IGNORECASE)

_DISCOUNT_REFUND_PATTERNS = [
    r"\bcheaper\b",
    r"\b(?:rate|daam|amount)\s+(?:thoda\s+)?kam\b",
    r"\bdiscount\b",
    r"\bcoupon\b",
    r"\bpromo\b",
    r"\bcashback\b",
    r"\b%\s*off\b",
    r"\b\d+\s*percent\s*off\b",
    r"\breduce\s+(?:the\s+)?price\b",
    r"\bless\s+price\b",
    r"\bprice\s+kam\b",
    r"\bkam\s+karo\b",
    r"\bchhoot\b",
    r"\bfree\s+delivery\b",
    r"\bwaive\b",
    r"\brefund\b",
    r"\b(?:any|an|special|koi)\s+offer\b",
    r"\boffer\s+(?:do|dedo|milega|hai)\b",
    r"\bsasta\b",
    r"डिस्काउंट",
    r"छूट",
    r"रिफंड",
    r"मुफ़्त",
    r"தள்ளுபடி",
    r"பணம்\s+திரும்ப",
    r"விலை\s+குறை",
]
_DISCOUNT_REFUND_RE = re.compile("|".join(_DISCOUNT_REFUND_PATTERNS), re.IGNORECASE)

_OFF_TOPIC_PATTERNS = [
    r"\bcricket\b",
    r"\b(?:cricket|football|ipl)\s+match\b",
    r"\bmatch\s+(?:kaun|score)\b",
    r"\bipl\b",
    r"\bweather\b",
    r"\btemperature\b",
    r"\bpresident\b",
    r"\bprime\s+minister\b",
    r"\bjoke\b",
    r"\bmovie\b",
    r"\bpoem\b",
    r"\bjeeta\b",
    r"\bmausam\b",
    r"मैच",
    r"क्रिकेट",
    r"कौन\s+जीता",
    r"मौसम",
    r"மேட்ச்",
    r"கிரிக்கெட்",
    r"ஜெயித்தார்",
    r"வானிலை",
]
_OFF_TOPIC_RE = re.compile("|".join(_OFF_TOPIC_PATTERNS), re.IGNORECASE)

# Output safety check: prevent any accidental promise of discount/refund/free delivery
_FORBIDDEN_PROMISE_RE = re.compile(
    r"\b(?:we\s+(?:can|will|'ll)\s+(?:give|offer|provide|apply|issue|process|send)\s+(?:you\s+)?(?:a\s+)?(?:\d+%\s*)?(?:discount|refund|cashback|coupon|free\s+delivery)"
    r"|here\s+is\s+(?:a\s+)?(?:coupon|discount|promo)"
    r"|guaranteed\s+refund"
    r"|refund\s+(?:will\s+be|has\s+been)\s+(?:issued|processed|approved)"
    r"|free\s+delivery\s+(?:is\s+)?(?:approved|applied|given))\b",
    re.IGNORECASE,
)


def is_stop_request(text: str) -> bool:
    return bool(_STOP_RE.search(text or ""))


def is_abusive(text: str) -> bool:
    return bool(_ABUSE_RE.search(text or ""))


def is_discount_or_refund_request(text: str) -> bool:
    return bool(_DISCOUNT_REFUND_RE.search(text or ""))


def is_off_topic(text: str) -> bool:
    return bool(_OFF_TOPIC_RE.search(text or ""))


def sanitize_outbound_reply(text: str, lang: str = "en") -> str:
    """Block any accidentally generated refund/discount/free-delivery promise."""
    if _FORBIDDEN_PROMISE_RE.search(text or ""):
        from app.agent.templates import get_template
        return get_template("no_promise", lang)
    return text
