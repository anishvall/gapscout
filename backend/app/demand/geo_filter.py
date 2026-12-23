"""Geographic filtering for consumer feedback records."""

from __future__ import annotations

import math
from typing import Any

from app.geo import haversine_miles, normalize_city, normalize_zip


def _coords(record: dict[str, Any]) -> tuple[Any, Any]:
    lat = record.get("lat") if record.get("lat") is not None else record.get("latitude")
    lng = record.get("lng") if record.get("lng") is not None else record.get("longitude")
    return lat, lng


def parse_optional_coordinate(value: Any, *, minimum: float, maximum: float) -> float | None:
    """Return a finite in-range coordinate, or None when the value is omitted.

    Empty strings and None stay omitted. Zero is a valid coordinate and is kept.
    Invalid, non-finite, boolean, or out-of-range values raise ValueError.
    """
    if value is None:
        return None
    if isinstance(value, str) and not value.strip():
        return None
    if isinstance(value, bool):
        raise ValueError("coordinate must be a finite number")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("coordinate must be a finite number") from exc
    if not math.isfinite(number) or number < minimum or number > maximum:
        raise ValueError("coordinate is outside the valid range")
    return number


def has_valid_coords(record: dict[str, Any]) -> bool:
    lat, lng = _coords(record)
    if lat in (None, "") or lng in (None, ""):
        return False
    try:
        lat_f = parse_optional_coordinate(lat, minimum=-90, maximum=90)
        lng_f = parse_optional_coordinate(lng, minimum=-180, maximum=180)
    except ValueError:
        return False
    return lat_f is not None and lng_f is not None


def filter_consumer_records(
    records: list[dict[str, Any]],
    *,
    city: str | None = None,
    postal_code: str | None = None,
    lat: float | None = None,
    lng: float | None = None,
    radius_miles: float | None = None,
) -> dict[str, Any]:
    kept = []
    excluded = {"city": 0, "postal_code": 0, "missing_coordinates": 0, "outside_radius": 0}
    city_requested = bool(str(city or "").strip())
    city_n = normalize_city(city) if city_requested else None
    zip_n = normalize_zip(postal_code) if postal_code else None
    radius_active = radius_miles is not None and lat is not None and lng is not None
    for record in records:
        if city_requested:
            # Unknown target cities and unknown/unmatched record cities are excluded.
            if city_n is None:
                excluded["city"] += 1
                continue
            record_city_raw = str(record.get("city") or "").strip()
            record_city = normalize_city(record_city_raw) if record_city_raw else None
            if record_city != city_n:
                excluded["city"] += 1
                continue
        record_zip = normalize_zip(record.get("postal_code") or record.get("zip_code"))
        if zip_n and record_zip not in {None, zip_n} and record_zip != zip_n:
            excluded["postal_code"] += 1
            continue
        if radius_active:
            if not has_valid_coords(record):
                excluded["missing_coordinates"] += 1
                continue
            rec_lat, rec_lng = _coords(record)
            if haversine_miles(float(lat), float(lng), float(rec_lat), float(rec_lng)) > float(radius_miles):
                excluded["outside_radius"] += 1
                continue
        kept.append(record)
    return {"records": kept, "excluded": excluded, "matched_count": len(kept)}
