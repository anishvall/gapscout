"""Deterministic 8-tier consumer evidence classification.

Phase 2C labels extend the Phase 2A Scoring v2 taxonomy. They do not replace it.
Civic, website, government, and synthetic records are never classified as consumer feedback.
"""

from __future__ import annotations

import math
import re
from typing import Any

from app.demand.transactions import self_reported_purchase, strict_repeat_count, trusted_transaction_record
from app.intelligence.scoring_v2 import EVIDENCE_TIER_DEFS

CONSUMER_TIER_DEFS = (
    (1, "general_dissatisfaction", "general_consumer_interest", "General dissatisfaction"),
    (2, "explicit_unmet_needs", "explicit_customer_requests", "Explicit unmet needs"),
    (3, "active_recommendation_requests", "active_purchasing_searches", "Active recommendation requests"),
    (4, "purchasing_intent", "active_purchasing_searches", "Purchasing intent"),
    (5, "stated_willingness_to_pay", "stated_willingness_to_pay", "Stated willingness to pay"),
    (6, "quote_requests", "quote_requests", "Quote requests"),
    (7, "verified_purchases", "verified_transactions", "Verified purchases"),
    (8, "repeat_purchasing_behavior", "repeat_transactions", "Repeat purchasing behavior"),
)

FORBIDDEN_CLASSES = {
    "civic_service_request",
    "public_permit_activity",
    "acs_household_demand_context",
    "business_formation_activity",
    "public_service_availability",
    "public_place_website",
}

PATTERNS: dict[str, tuple[str, ...]] = {
    "general_dissatisfaction": (
        r"\b(terrible|awful|horrible|disappointed|rude|dirty|slow|worst|hate|poor|bad|frustrated|unhappy)\b",
        r"\b(never again|would not recommend|not recommend)\b",
    ),
    "explicit_unmet_needs": (
        r"\b(need(?:ed)?|wish(?:ed)?|couldn't find|could not find|no one|hard to find|looking for|want(?:ed)? someone)\b",
        r"\b(doesn't offer|does not offer|not available|unavailable)\b",
    ),
    "active_recommendation_requests": (
        r"\b(recommend|recommendation|anyone know|who do you use|suggest a|looking for a recommendation)\b",
    ),
    "purchasing_intent": (
        r"\b(going to buy|plan to|planning to|want to hire|ready to book|intend to|will purchase|need to book)\b",
    ),
    "stated_willingness_to_pay": (
        r"\b(willing to pay|would pay|pay extra|budget of|up to \$|i'd pay|i would pay)\b",
        r"\$\s?\d+",
    ),
    "quote_requests": (
        r"\b(quote|estimate|how much|pricing for|bid)\b",
    ),
}


def _positive_amount(value: Any) -> float | None:
    if isinstance(value, bool) or value in (None, ""):
        return None
    if isinstance(value, str):
        text = value.strip().replace("$", "")
        if not text:
            return None
        try:
            amount = float(text)
        except ValueError:
            return None
    elif isinstance(value, (int, float)):
        amount = float(value)
    else:
        return None
    if not math.isfinite(amount) or amount <= 0:
        return None
    return amount


def _repeat_count(value: Any) -> int | None:
    return strict_repeat_count(value)


def _truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "y"}


def _spans(text: str, patterns: tuple[str, ...]) -> list[dict[str, Any]]:
    hits = []
    for pattern in patterns:
        for match in re.finditer(pattern, text or "", flags=re.I):
            hits.append({"text": match.group(0), "start": match.start(), "end": match.end(), "pattern": pattern})
    return hits


def classify_consumer_record(record: dict[str, Any]) -> dict[str, Any]:
    evidence_class = str(record.get("evidence_class") or "")
    origin = str(record.get("data_origin") or "")
    if evidence_class in FORBIDDEN_CLASSES or origin == "synthetic_demo" or record.get("is_synthetic") is True:
        return {
            "classified": False,
            "reason": "non_consumer_or_synthetic_record",
            "primary_tier": None,
            "labels": [],
            "tiers": [
                {
                    "tier": tier,
                    "key": key,
                    "scoring_v2_key": scoring_key,
                    "label": label,
                    "matched": False,
                    "confidence": 0.0,
                    "spans": [],
                }
                for tier, key, scoring_key, label in CONSUMER_TIER_DEFS
            ],
            "scoring_v2_taxonomy": [key for _tier, key, _label in EVIDENCE_TIER_DEFS],
            "self_reported_purchase": False,
            "verified_purchase": False,
        }

    text = str(record.get("text") or record.get("review_text") or "")
    rating = record.get("rating")
    try:
        rating_n = float(rating) if rating not in (None, "") else None
    except (TypeError, ValueError):
        rating_n = None

    labels = []
    tiers = []
    for tier, key, scoring_key, label in CONSUMER_TIER_DEFS:
        spans = _spans(text, PATTERNS.get(key, ()))
        matched = bool(spans)
        confidence = 0.0
        if key == "general_dissatisfaction" and rating_n is not None and rating_n <= 2:
            matched = True
            confidence = max(confidence, 0.72)
            spans.append({"text": f"rating={rating_n}", "start": None, "end": None, "pattern": "low_rating"})
        if key == "verified_purchases":
            matched = trusted_transaction_record(record) is not None
            confidence = 0.9 if matched else 0.0
        elif key == "repeat_purchasing_behavior":
            matched = trusted_transaction_record(record, repeat=True) is not None
            if record.get("repeat_count") not in (None, "") and _repeat_count(record.get("repeat_count")) is None:
                matched = False
            confidence = 0.88 if matched else 0.0
        elif key == "stated_willingness_to_pay":
            amount_present = record.get("wtp_amount_usd") not in (None, "")
            valid_amount = _positive_amount(record.get("wtp_amount_usd")) is not None
            if amount_present and not valid_amount:
                matched = False
                confidence = 0.0
                spans = []
            elif valid_amount:
                matched = True
                confidence = 0.86
        elif key == "quote_requests" and _truthy(record.get("quote_requested")):
            matched = True
            confidence = 0.84
        elif key == "purchasing_intent" and _truthy(record.get("purchasing_intent")):
            matched = True
            confidence = 0.8
        if matched and confidence == 0.0:
            confidence = min(0.95, 0.55 + 0.1 * len(spans))
        if matched:
            labels.append(key)
        tiers.append(
            {
                "tier": tier,
                "key": key,
                "scoring_v2_key": scoring_key,
                "label": label,
                "matched": matched,
                "confidence": round(confidence, 3),
                "spans": spans[:8],
            }
        )
    primary = None
    for item in reversed(tiers):
        if item["matched"]:
            primary = item["key"]
            break
    return {
        "classified": True,
        "primary_tier": primary,
        "labels": labels,
        "tiers": tiers,
        "scoring_v2_taxonomy": [key for _tier, key, _label in EVIDENCE_TIER_DEFS],
        "multi_label": True,
        "self_reported_purchase": self_reported_purchase(record),
        "verified_purchase": "verified_purchases" in labels,
    }
