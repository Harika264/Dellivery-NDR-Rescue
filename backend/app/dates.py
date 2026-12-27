from __future__ import annotations

import datetime as dt
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


def now_ist() -> dt.datetime:
    return dt.datetime.now(IST)


def today_ist() -> dt.date:
    return now_ist().date()


def valid_reattempt_dates(ref_date: dt.date | None = None) -> list[dt.date]:
    """Return allowed re-attempt dates: today to +3 days ahead (IST), excluding Sundays."""
    base = ref_date or today_ist()
    allowed: list[dt.date] = []
    for offset in range(0, 4):
        d = base + dt.timedelta(days=offset)
        if d.weekday() != 6:  # 6 == Sunday
            allowed.append(d)
    return allowed


def resolve_day_offset_to_date(day_offset: int, ref_date: dt.date | None = None) -> tuple[dt.date | None, bool]:
    """
    Resolve a requested day_offset (0..3) into a concrete IST date.
    Returns (date_or_none, was_sunday_shifted_or_rejected).
    If requested date is Sunday, returns (None, True) so caller can ask for an alternative valid date
    or shift safely only after customer confirmation.
    """
    base = ref_date or today_ist()
    if day_offset < 0 or day_offset > 3:
        return None, False
    candidate = base + dt.timedelta(days=day_offset)
    if candidate.weekday() == 6:
        return None, True
    return candidate, False


def next_valid_date_after(target: dt.date, ref_date: dt.date | None = None) -> dt.date | None:
    allowed = valid_reattempt_dates(ref_date)
    for d in allowed:
        if d >= target:
            return d
    return allowed[-1] if allowed else None


def is_valid_reattempt_date(date_obj: dt.date, ref_date: dt.date | None = None) -> tuple[bool, str]:
    base = ref_date or today_ist()
    if date_obj < base:
        return False, "past_date"
    if date_obj > base + dt.timedelta(days=3):
        return False, "beyond_3_days"
    if date_obj.weekday() == 6:
        return False, "sunday"
    return True, "ok"


def format_date_human(d: dt.date, lang: str = "en") -> str:
    weekday_en = d.strftime("%a")
    formatted = d.strftime(f"{weekday_en}, %d %b %Y")
    return formatted
