"""Deterministic timestamp normalization for consumer feedback records."""

from __future__ import annotations

import math
from datetime import date, datetime, timedelta, timezone
from typing import Any


def legacy_timestamp_was_discarded(value: Any) -> bool:
    """True when the current parser accepts a value the previous epoch rules dropped."""
    if normalize_timestamp(value) is None:
        return False
    if isinstance(value, bool) or value in (None, ""):
        return False
    number: float | None = None
    if isinstance(value, (int, float)):
        number = float(value)
    elif isinstance(value, str) and _looks_numeric(value.strip()):
        try:
            number = float(value.strip())
        except ValueError:
            return False
    if number is None or not math.isfinite(number):
        return False
    if 20000 <= number <= 80000:
        return False
    if abs(number) < 1_000_000_000:
        return True
    if abs(number) < 1_000_000_000_000:
        try:
            datetime.fromtimestamp(number, tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return True
    return False


def normalize_timestamp(value: Any) -> str | None:
    """Return a stable ISO-8601 timestamp, or None when the value is unusable.

    Accepts ISO strings, date-only strings, epoch seconds or milliseconds,
    datetime objects, and date objects. Invalid or unparseable values return
    None instead of raising or passing the original value through.
    """
    if value in (None, ""):
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, datetime):
        parsed = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
        return parsed.isoformat()
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day, tzinfo=timezone.utc).isoformat()
    if isinstance(value, (int, float)):
        return _from_number(value)
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        if _looks_numeric(text):
            try:
                return _from_number(float(text))
            except ValueError:
                return None
        parsed = _from_iso(text)
        if parsed is not None:
            return parsed
        return _from_common_date(text)
    return None


def _looks_numeric(text: str) -> bool:
    if text.count(".") > 1:
        return False
    body = text[1:] if text[:1] in {"+", "-"} else text
    return bool(body) and body.replace(".", "", 1).isdigit()


def _from_number(value: int | float) -> str | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    # Excel serials for modern review dates fall roughly in 20000-80000.
    # Years such as 2026 and other small integers are not dates.
    if 20000 <= number <= 80000:
        return _from_excel_serial(number)
    # Unix seconds from 1973 onward, including pre-2001 review dates.
    if abs(number) < 100_000_000:
        return None
    return _from_epoch(number)


def _from_excel_serial(value: float) -> str | None:
    # Excel's 1900 date system, including the fictitious 1900-02-29 leap day.
    try:
        base = datetime(1899, 12, 30, tzinfo=timezone.utc)
        parsed = base + timedelta(days=float(value))
    except (OverflowError, ValueError):
        return None
    return parsed.isoformat()


def _from_epoch(value: int | float) -> str | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    # Milliseconds since epoch are 12 digits from 1973 and 13 digits for current dates.
    if abs(number) >= 100_000_000_000:
        number = number / 1000.0
    try:
        parsed = datetime.fromtimestamp(number, tz=timezone.utc)
    except (OverflowError, OSError, ValueError):
        return None
    return parsed.isoformat()


def _from_iso(text: str) -> str | None:
    candidate = text.replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(candidate)
    except ValueError:
        try:
            parsed_date = date.fromisoformat(text[:10]) if len(text) >= 10 else None
        except ValueError:
            return None
        if parsed_date is None or text[10:].strip() not in {"", "T00:00:00"}:
            return None
        return datetime(parsed_date.year, parsed_date.month, parsed_date.day, tzinfo=timezone.utc).isoformat()
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.isoformat()


def _from_common_date(text: str) -> str | None:
    for fmt in ("%m/%d/%Y", "%m/%d/%y", "%Y/%m/%d", "%m-%d-%Y", "%d-%b-%Y", "%b %d, %Y"):
        try:
            parsed = datetime.strptime(text, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
        return parsed.isoformat()
    return None
