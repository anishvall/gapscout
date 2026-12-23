"""Column mapping for authorized customer-feedback uploads."""

from __future__ import annotations

from typing import Any

CANONICAL_FIELDS = (
    "text",
    "rating",
    "date",
    "city",
    "state",
    "postal_code",
    "latitude",
    "longitude",
    "business_name",
    "category",
    "source_platform",
    "verified_purchase",
    "repeat_customer",
    "order_value",
    "external_id",
)

ALIASES: dict[str, tuple[str, ...]] = {
    "text": ("text", "review_text", "comment", "comments", "body", "feedback", "review", "message"),
    "rating": ("rating", "star_rating", "starrating", "stars", "score"),
    "date": ("date", "reviewed_at", "created_at", "createtime", "create_time", "timestamp", "submitted_at"),
    "city": ("city", "locality", "town"),
    "state": ("state", "region", "province"),
    "postal_code": ("postal_code", "zip", "zip_code", "zipcode", "postcode"),
    "latitude": ("latitude", "lat"),
    "longitude": ("longitude", "lng", "lon", "long"),
    "business_name": ("business_name", "business", "location_name", "store", "merchant"),
    "category": ("category", "industry", "product_handle", "item"),
    "source_platform": ("source_platform", "source", "platform"),
    "verified_purchase": ("verified_purchase", "verified", "verified_buyer"),
    "repeat_customer": ("repeat_customer", "repeat", "returning_customer"),
    "order_value": ("order_value", "amount", "total", "order_total"),
    "external_id": ("external_id", "review_id", "id", "feedback_id"),
}

STAR_WORDS = {
    "ONE": 1,
    "TWO": 2,
    "THREE": 3,
    "FOUR": 4,
    "FIVE": 5,
    "STAR_RATING_UNSPECIFIED": None,
}


def _norm(name: str) -> str:
    return "".join(ch for ch in str(name).strip().lower() if ch.isalnum())


def suggest_mapping(columns: list[str]) -> dict[str, str | None]:
    normalized = {_norm(col): col for col in columns}
    mapping: dict[str, str | None] = {}
    for field, aliases in ALIASES.items():
        match = None
        for alias in aliases:
            key = _norm(alias)
            if key in normalized:
                match = normalized[key]
                break
        mapping[field] = match
    return mapping


def apply_mapping(row: dict[str, Any], mapping: dict[str, str | None]) -> dict[str, Any]:
    mapped: dict[str, Any] = dict(row)
    for field in CANONICAL_FIELDS:
        if field in mapping:
            source = mapping.get(field)
            # Explicit unmap: null or "" must not fall back to auto-mapping.
            if source in (None, ""):
                mapped.pop(field, None)
                continue
            if source in row:
                mapped[field] = row.get(source)
            else:
                mapped.pop(field, None)
            continue
        if field in row:
            mapped[field] = row.get(field)
    if mapped.get("rating") in STAR_WORDS:
        mapped["rating"] = STAR_WORDS[mapped.get("rating")]
    mapped["raw"] = row
    return mapped
