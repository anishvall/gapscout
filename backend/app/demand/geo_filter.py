"""Geographic filtering for consumer feedback records."""

from __future__ import annotations

from typing import Any

from app.geo import haversine_miles, normalize_city, normalize_zip


def _coords(record: dict[str, Any]) -> tuple[Any, Any]:
    lat = record.get("lat") if record.get("lat") is not None else record.get("latitude")
    lng = record.get("lng") if record.get("lng") is not None else record.get("longitude")
    return lat, lng


def has_valid_coords(record: dict[str, Any]) -> bool:
    lat, lng = _coords(record)
    if lat in (None, "") or lng in (None, ""):
        return False
    try:
        lat_f = float(lat)
        lng_f = float(lng)
    except (TypeError, ValueError):
        return False
    return -90 <= lat_f <= 90 and -180 <= lng_f <= 180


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
    city_n = normalize_city(city) if city else None
    zip_n = normalize_zip(postal_code) if postal_code else None
    radius_active = radius_miles is not None and lat is not None and lng is not None
    for record in records:
        if city_n and normalize_city(record.get("city")) not in {None, city_n} and normalize_city(record.get("city")) != city_n:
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
