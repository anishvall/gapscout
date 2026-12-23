"""Geographic filtering for consumer feedback records."""

from __future__ import annotations

import math
import re
from typing import Any

from app.geo import CITIES, haversine_miles, normalize_city, normalize_zip


def _coords(record: dict[str, Any]) -> tuple[Any, Any]:
    lat = record.get("lat") if record.get("lat") is not None else record.get("latitude")
    lng = record.get("lng") if record.get("lng") is not None else record.get("longitude")
    return lat, lng


def resolve_city(value: Any) -> str | None:
    """Resolve a city label, including values such as 'San Jose, CA'."""
    raw = str(value or "").strip()
    if not raw:
        return None
    direct = normalize_city(raw)
    if direct:
        return direct
    lowered = raw.lower()
    for city_name, meta in CITIES.items():
        state = str(meta.get("state") or "").strip().lower()
        for alias in [city_name.lower(), *(meta.get("aliases") or [])]:
            alias_l = str(alias).strip().lower()
            if not alias_l:
                continue
            if lowered == alias_l:
                return city_name
            if state and lowered in {f"{alias_l}, {state}", f"{alias_l} {state}", f"{alias_l}, {state.lower()}"}:
                return city_name
            if lowered.startswith(alias_l + ",") or lowered.startswith(alias_l + " "):
                remainder = lowered[len(alias_l) :].strip(" ,")
                if remainder in {state, "california", "ca"}:
                    return city_name
    return None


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
    lat = parse_optional_coordinate(lat, minimum=-90, maximum=90)
    lng = parse_optional_coordinate(lng, minimum=-180, maximum=180)
    if (lat is None) != (lng is None):
        raise ValueError("Provide both coordinates")
    if radius_miles is not None:
        if (lat is None or isinstance(radius_miles, bool)
                or not math.isfinite(radius_miles) or radius_miles < 0):
            raise ValueError("Radius requires a valid origin and finite nonnegative miles")
    if postal_code and not re.fullmatch(r"[0-9]{5}(-[0-9]{4})?", str(postal_code).strip()):
        raise ValueError("Use a five-digit ZIP or ZIP+4")
    kept = []
    precision = {"coordinates": 0, "zip": 0, "city": 0, "unknown": 0}
    excluded = {"city": 0, "postal_code": 0, "missing_coordinates": 0, "outside_radius": 0}
    city_requested = bool(str(city or "").strip())
    city_n = resolve_city(city) if city_requested else None
    zip_n = normalize_zip(postal_code) if postal_code else None
    radius_active = lat is not None
    mode = ("radius" if radius_miles else "exact_point") if radius_active else (
        "zip" if zip_n else "city" if city_requested else "all")
    excluded["uncertain_survey_location"] = 0
    for record in records:
        legacy = (record.get("evidence_class") == "first_party_survey"
                  and record.get("location_source") not in ("response", "imported_fields"))
        if legacy and mode != "all":
            excluded["uncertain_survey_location"] += 1
            continue
        if city_requested:
            # Unknown target cities and unknown/unmatched record cities are excluded.
            if city_n is None:
                excluded["city"] += 1
                continue
            record_city = resolve_city(record.get("city"))
            if record_city != city_n:
                excluded["city"] += 1
                continue
        raw_zip = str(record.get("postal_code") or record.get("zip_code") or "").strip()
        record_zip = normalize_zip(raw_zip) if re.fullmatch(r"[0-9]{5}(-[0-9]{4})?", raw_zip) else None
        if zip_n and record_zip != zip_n:
            excluded["postal_code"] += 1
            continue
        if radius_active:
            if not has_valid_coords(record):
                excluded["missing_coordinates"] += 1
                continue
            rec_lat, rec_lng = _coords(record)
            if haversine_miles(lat, lng, float(rec_lat), float(rec_lng)) > (radius_miles or 0):
                excluded["outside_radius"] += 1
                continue
        level = ("unknown" if legacy else "coordinates" if has_valid_coords(record)
                 else "zip" if record_zip else "city" if resolve_city(record.get("city")) else "unknown")
        precision[level] += 1
        kept.append(record)
    return {
        "records": kept, "excluded": excluded, "matched_count": len(kept),
        "geographic_scope": {
            "mode": mode, "city": city_n, "zip": zip_n, "radius_miles": radius_miles,
            "reported_precision": precision,
            "uncertainty": "Reported locations are unverified. City and ZIP labels cannot establish distance.",
        },
    }
