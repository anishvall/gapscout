"""Graduated consumer-evidence sufficiency.

Thresholds are planning rules and remain uncalibrated until validated against
real outcomes.
"""

from __future__ import annotations

from typing import Any

from app.demand.geo_filter import resolve_city
from app.geo import ZIP_TO_CITY, normalize_zip

CALIBRATION_STATUS = "uncalibrated_until_validated_against_real_outcomes"

QUALIFYING_DEMAND_SIGNALS = (
    "explicit_unmet_needs",
    "active_recommendation_requests",
    "purchasing_intent",
    "stated_willingness_to_pay",
    "quote_requests",
    "verified_purchases",
    "repeat_purchasing_behavior",
)

EVIDENCE_SUFFICIENCY_LEVELS = (
    "insufficient_evidence",
    "exploratory",
    "directional",
    "strong_evidence",
)

EVIDENCE_SUFFICIENCY_LABELS = {
    "insufficient_evidence": "Insufficient evidence",
    "exploratory": "Exploratory",
    "directional": "Directional",
    "strong_evidence": "Strong evidence",
}

# Uncalibrated until validated against real outcomes.
SUFFICIENCY_THRESHOLDS = {
    "insufficient_evidence": {
        "min_sample_size": 0,
        "min_qualifying_signals": 0,
        "note": "Fewer than 3 industry-matched records, or no qualifying commercial demand signal.",
    },
    "exploratory": {
        "min_sample_size": 3,
        "min_qualifying_signals": 1,
        "note": "At least 3 industry-matched records and 1 qualifying commercial demand signal.",
    },
    "directional": {
        "min_sample_size": 8,
        "min_qualifying_signals": 3,
        "min_unique_evidence": 8,
        "note": "At least 8 industry-matched records, 8 unique evidence items, and 3 qualifying commercial demand signals.",
    },
    "strong_evidence": {
        "min_sample_size": 20,
        "min_qualifying_signals": 8,
        "min_unique_evidence": 20,
        "min_source_diversity": 2,
        "min_geographic_units": 2,
        "note": "At least 20 industry-matched records, 8 qualifying signals, 2 sources, and 2 geographic units.",
    },
}

RANKING_UNLOCK_LEVELS = {"directional", "strong_evidence"}


def qualifying_signal_count(records: list[dict[str, Any]]) -> int:
    count = 0
    for row in records:
        labels = set((row.get("consumer_classification") or {}).get("labels") or [])
        if labels.intersection(QUALIFYING_DEMAND_SIGNALS):
            count += 1
    return count


def evidence_quality_metrics(records: list[dict[str, Any]]) -> dict[str, Any]:
    unique_ids = set()
    sources: dict[str, int] = {}
    zip_units = set()
    zip_cities = set()
    city_units = set()
    coord_units = set()
    for row in records:
        unique_ids.add(str(row.get("content_hash") or row.get("id") or row.get("external_id") or id(row)))
        source = str(row.get("source_platform") or row.get("source") or row.get("connector") or "unknown")
        sources[source] = sources.get(source, 0) + 1
        zip_code = normalize_zip(row.get("postal_code") or row.get("zip_code"))
        city = resolve_city(row.get("city"))
        if zip_code:
            zip_units.add(f"zip:{zip_code}")
            if zip_code in ZIP_TO_CITY:
                zip_cities.add(ZIP_TO_CITY[zip_code].lower())
            elif city:
                zip_cities.add(city.lower())
        elif city:
            city_units.add(city.lower())
        elif row.get("lat") is not None and row.get("lng") is not None:
            try:
                lat = round(float(row.get("lat")), 5)
                lng = round(float(row.get("lng")), 5)
            except (TypeError, ValueError):
                continue
            coord_units.add(f"coord:{lat:.5f},{lng:.5f}")
    # Distinct ZIPs stay distinct. A city-only label does not add a second unit
    # when that city is already represented by one of its ZIPs.
    geo_units = set(zip_units)
    geo_units.update(f"city:{city}" for city in city_units if city not in zip_cities)
    # Coordinate-only records remain distinct places even when other rows have a ZIP or city.
    geo_units.update(coord_units)
    return {
        "sample_size": len(records),
        "unique_evidence_count": len(unique_ids),
        "qualifying_demand_signal_count": qualifying_signal_count(records),
        "general_dissatisfaction_count": sum(
            1
            for row in records
            if "general_dissatisfaction" in ((row.get("consumer_classification") or {}).get("labels") or [])
        ),
        "source_diversity": {
            "distinct_source_count": len(sources),
            "source_breakdown": sources,
        },
        "geographic_coverage": {
            "distinct_geo_units": len(geo_units),
            "geo_units": sorted(geo_units),
            "radius_matched_count": len(records),
        },
    }


def sufficiency_level(metrics: dict[str, Any]) -> str:
    sample = int(metrics.get("sample_size") or 0)
    signals = int(metrics.get("qualifying_demand_signal_count") or 0)
    unique = int(metrics.get("unique_evidence_count") or 0)
    sources = int((metrics.get("source_diversity") or {}).get("distinct_source_count") or 0)
    geo_units = int((metrics.get("geographic_coverage") or {}).get("distinct_geo_units") or 0)
    strong = SUFFICIENCY_THRESHOLDS["strong_evidence"]
    directional = SUFFICIENCY_THRESHOLDS["directional"]
    exploratory = SUFFICIENCY_THRESHOLDS["exploratory"]
    if (
        sample >= strong["min_sample_size"]
        and signals >= strong["min_qualifying_signals"]
        and unique >= strong["min_unique_evidence"]
        and sources >= strong["min_source_diversity"]
        and geo_units >= strong["min_geographic_units"]
    ):
        return "strong_evidence"
    if (
        sample >= directional["min_sample_size"]
        and signals >= directional["min_qualifying_signals"]
        and unique >= directional["min_unique_evidence"]
    ):
        return "directional"
    if sample >= exploratory["min_sample_size"] and signals >= exploratory["min_qualifying_signals"]:
        return "exploratory"
    return "insufficient_evidence"


def sufficiency_block(records: list[dict[str, Any]]) -> dict[str, Any]:
    metrics = evidence_quality_metrics(records)
    level = sufficiency_level(metrics)
    return {
        "level": level,
        "label": EVIDENCE_SUFFICIENCY_LABELS[level],
        "ranking_unlock": level in RANKING_UNLOCK_LEVELS,
        "calibration_status": CALIBRATION_STATUS,
        "thresholds": SUFFICIENCY_THRESHOLDS,
        "qualifying_demand_signals": list(QUALIFYING_DEMAND_SIGNALS),
        "general_dissatisfaction_is_not_a_qualifying_demand_signal": True,
        **metrics,
    }
