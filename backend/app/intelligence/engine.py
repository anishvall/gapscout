"""Select and compare Scoring v1 and Scoring v2."""

from __future__ import annotations

from typing import Any

from app.intelligence.scoring import WEIGHTS, score_slice as score_slice_v1
from app.intelligence.scoring_v2 import SCORING_VERSION as V2, score_slice_v2

DEFAULT_SCORING_VERSION = "v2"
SUPPORTED_VERSIONS = ("v1", "v2")


def normalize_scoring_version(value: str | None) -> str:
    raw = (value or DEFAULT_SCORING_VERSION).strip().lower()
    if raw in {"1", "v1", "scoring_v1"}:
        return "v1"
    if raw in {"2", "v2", "scoring_v2"}:
        return "v2"
    return DEFAULT_SCORING_VERSION


def _compact(scored: dict[str, Any]) -> dict[str, Any]:
    return {
        "scoring_version": scored.get("scoring_version", "v1"),
        "opportunity_score": scored.get("opportunity_score"),
        "confidence_score": scored.get("confidence_score"),
        "components": scored.get("components"),
        "weights": scored.get("weights"),
        "active_weights": scored.get("active_weights"),
        "unavailable_metrics": scored.get("unavailable_metrics"),
        "submetrics": scored.get("submetrics"),
        "sample_size": scored.get("sample_size"),
        "competitor_count": scored.get("competitor_count"),
        "request_count": scored.get("request_count"),
        "interest_rate": scored.get("interest_rate"),
        "purchasing_rate": scored.get("purchasing_rate"),
        "consumer_interest": scored.get("consumer_interest"),
        "stated_willingness_to_pay": scored.get("stated_willingness_to_pay"),
        "validated_purchasing_demand": scored.get("validated_purchasing_demand"),
        "evidence_tiers": scored.get("evidence_tiers"),
        "rate_estimates": scored.get("rate_estimates"),
        "transaction_validated_purchasing": scored.get("transaction_validated_purchasing"),
        "provider_density": scored.get("provider_density"),
        "estimates": scored.get("estimates"),
        "explanations": scored.get("explanations"),
        "confidence": scored.get("confidence"),
    }


def _delta(a: Any, b: Any) -> float | None:
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return round(float(b) - float(a), 1)
    return None


def compare_scores(v1: dict[str, Any], v2: dict[str, Any]) -> dict[str, Any]:
    component_deltas = {}
    v1_components = v1.get("components") or {}
    v2_components = v2.get("components") or {}
    for key in WEIGHTS:
        component_deltas[key] = {
            "v1": v1_components.get(key),
            "v2": v2_components.get(key),
            "delta_v2_minus_v1": _delta(v1_components.get(key), v2_components.get(key)),
        }
    return {
        "opportunity_score": {
            "v1": v1.get("opportunity_score"),
            "v2": v2.get("opportunity_score"),
            "delta_v2_minus_v1": _delta(v1.get("opportunity_score"), v2.get("opportunity_score")),
        },
        "confidence_score": {
            "v1": v1.get("confidence_score"),
            "v2": v2.get("confidence_score"),
            "delta_v2_minus_v1": _delta(v1.get("confidence_score"), v2.get("confidence_score")),
        },
        "components": component_deltas,
        "notes": [
            "Scoring v1 is preserved unchanged for comparison.",
            "Scoring v2 is rate-normalized and excludes estimated profitability from the measured opportunity score.",
            "A large v1 vs v2 insufficient-supply gap on equal rates usually indicates v1 volume scaling.",
        ],
    }


def score_slice_with_versions(
    *,
    industry: str,
    reviews: list[dict[str, Any]],
    businesses: list[dict[str, Any]],
    is_synthetic: bool,
    duplicate_rate: float = 0.0,
    budget: float | None = None,
    min_earnings: float | None = None,
    max_employees: int | None = None,
    population: float | None = None,
    population_source: str | None = None,
    scoring_version: str | None = None,
) -> dict[str, Any]:
    version = normalize_scoring_version(scoring_version)
    v1 = score_slice_v1(
        industry=industry,
        reviews=reviews,
        businesses=businesses,
        is_synthetic=is_synthetic,
        duplicate_rate=duplicate_rate,
        budget=budget,
        min_earnings=min_earnings,
        max_employees=max_employees,
    )
    v1 = {**v1, "scoring_version": "v1"}
    v2 = score_slice_v2(
        industry=industry,
        reviews=reviews,
        businesses=businesses,
        is_synthetic=is_synthetic,
        duplicate_rate=duplicate_rate,
        budget=budget,
        min_earnings=min_earnings,
        max_employees=max_employees,
        population=population,
        population_source=population_source,
    )
    comparison = compare_scores(v1, v2)
    primary = v1 if version == "v1" else v2
    out = dict(primary)
    out["scoring_version"] = version
    out["default_scoring_version"] = DEFAULT_SCORING_VERSION
    out["scoring_v1"] = _compact(v1)
    out["scoring_v2"] = _compact(v2)
    out["score_comparison"] = comparison
    # Keep v2 diagnostics available even when the displayed engine is v1.
    if version == "v1":
        out["explanations"] = v2.get("explanations")
        out["unavailable_metrics"] = v2.get("unavailable_metrics")
        out["consumer_interest"] = v2.get("consumer_interest")
        out["stated_willingness_to_pay"] = v2.get("stated_willingness_to_pay")
        out["validated_purchasing_demand"] = v2.get("validated_purchasing_demand")
        out["evidence_tiers"] = v2.get("evidence_tiers")
        out["rate_estimates"] = v2.get("rate_estimates")
        out["transaction_validated_purchasing"] = v2.get("transaction_validated_purchasing")
        out["provider_density"] = v2.get("provider_density")
        out["active_weights"] = v1.get("weights")
        out["v1_limitations_note"] = (
            "Displayed scores use preserved Scoring v1. Inspect scoring_v2 and score_comparison for the corrected engine."
        )
    return out
