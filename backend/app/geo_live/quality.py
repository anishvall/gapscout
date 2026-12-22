"""Data-quality flags and summary metrics for real public competitor records."""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

from app.geo import haversine_miles

DUP_DISTANCE_MILES = 0.05  # about 80 meters


def normalize_name(value: str | None) -> str:
    text = (value or "").lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def flag_duplicate_candidates(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Flag heuristic duplicates by normalized name plus proximity. Does not drop rows."""
    indexed = list(records)
    for rec in indexed:
        rec["duplicate_candidate"] = False
        rec["duplicate_of"] = None
        rec["duplicate_rule"] = None
    by_name: dict[str, list[dict[str, Any]]] = {}
    for rec in indexed:
        name = normalize_name(rec.get("name"))
        if name:
            by_name.setdefault(name, []).append(rec)
    for group in by_name.values():
        if len(group) < 2:
            continue
        for i, left in enumerate(group):
            if left.get("lat") is None or left.get("lng") is None:
                continue
            for right in group[i + 1 :]:
                if right.get("lat") is None or right.get("lng") is None:
                    continue
                if haversine_miles(float(left["lat"]), float(left["lng"]), float(right["lat"]), float(right["lng"])) <= DUP_DISTANCE_MILES:
                    left["duplicate_candidate"] = True
                    left["duplicate_of"] = left.get("overture_id")
                    left["duplicate_rule"] = "normalized_name_and_proximity_0.05_miles"
                    right["duplicate_candidate"] = True
                    right["duplicate_of"] = left.get("overture_id")
                    right["duplicate_rule"] = "normalized_name_and_proximity_0.05_miles"
    return indexed


def quality_summary(records: list[dict[str, Any]]) -> dict[str, Any]:
    confidence = Counter((rec.get("classification_confidence") or "unknown") for rec in records)
    relationships = Counter((rec.get("relationship") or "unclassified") for rec in records)
    return {
        "record_count": len(records),
        "duplicate_candidate_count": sum(1 for rec in records if rec.get("duplicate_candidate")),
        "unknown_operating_status_count": sum(1 for rec in records if not rec.get("operating_status")),
        "missing_coordinates_count": sum(1 for rec in records if rec.get("lat") is None or rec.get("lng") is None),
        "classification_confidence_distribution": {
            "high": confidence.get("high", 0),
            "medium": confidence.get("medium", 0),
            "low": confidence.get("low", 0),
            "unknown": confidence.get("unknown", 0),
        },
        "relationship_distribution": dict(relationships),
        "duplicate_rule": "normalized_name_and_proximity_0.05_miles",
    }
