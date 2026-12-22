"""Scoring v2 — rate-normalized, coverage-aware Market Opportunity Score.

Scoring v1 remains in ``app.intelligence.scoring`` and is not modified.
v2 exists to correct methodological flaws identified in independent review:

* raw review volume must not inflate demand or insufficient-supply scores
* overlapping labels on one review must not count as independent demand units
* missing metrics stay unavailable instead of receiving silent defaults
* estimated profitability stays separate from measured demand
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any

from app.geo import INDUSTRIES, city_centroid
from app.intelligence.scoring import WEIGHTS as FOUNDER_WEIGHTS

SCORING_VERSION = "v2"

# Measured opportunity uses founder weights excluding modeled profitability.
MEASURED_COMPONENT_KEYS = (
    "consumer_demand",
    "insufficient_supply",
    "willingness_to_pay",
    "customer_dissatisfaction",
    "demand_growth",
    "ease_of_market_entry",
)

# Continuous Beta-style shrinkage for every n >= 1. There is no sample-size cutoff.
PRIOR_STRENGTH = 12.0
INTEREST_PRIOR = 0.08
PURCHASING_PRIOR = 0.04
DISSATISFACTION_PRIOR = 0.20
GROWTH_WINDOW_DAYS = 90
GROWTH_MIN_PER_WINDOW = 8
TIMESTAMP_COVERAGE_MIN = 0.50
# Uncalibrated planning assumption pending industry-specific validation.
# 8 providers / 10k residents maps scarcity to 0. Not a census statistic.
# Coffee shops, auto repair, and specialty wellness need different benchmarks.
DENSITY_SCARCITY_ZERO_AT = 8.0
DENSITY_SCARCITY_STATUS = "uncalibrated_planning_assumption"
DENSITY_SCARCITY_NOTE = (
    "8 providers per 10,000 residents is an uncalibrated planning assumption pending "
    "industry-specific validation. Coffee shops, automotive repair, and specialty wellness "
    "require different provider-density benchmarks."
)
PROVIDER_RELIEF_FULL_AT = 12.0

EVIDENCE_TIER_DEFS = (
    (1, "general_consumer_interest", "General consumer interest"),
    (2, "explicit_customer_requests", "Explicit customer requests"),
    (3, "active_purchasing_searches", "Active purchasing searches"),
    (4, "stated_willingness_to_pay", "Stated willingness to pay"),
    (5, "quote_requests", "Quote requests"),
    (6, "financial_commitments", "Financial commitments"),
    (7, "verified_transactions", "Verified transactions"),
    (8, "repeat_transactions", "Repeat transactions"),
)
TRANSACTION_TIER_KEYS = ("verified_transactions", "repeat_transactions")
UNCOLLECTED_TIER_KEYS = (
    "quote_requests",
    "financial_commitments",
    "verified_transactions",
    "repeat_transactions",
)
REJECTED_EVIDENCE_STRINGS = {
    "",
    "false",
    "0",
    "no",
    "null",
    "none",
    "n",
    "off",
    "undefined",
    "nil",
}


def _clamp(value: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, value))


def _as_datetime(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError:
            return None
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    return None


def _observed_rate(hits: int, n: int) -> float | None:
    if n <= 0:
        return None
    return hits / n


def _estimated_rate(hits: int, n: int, prior: float) -> float | None:
    """Continuous posterior mean for all n >= 1. Converges to hits/n as n grows."""
    if n <= 0:
        return None
    return (hits + prior * PRIOR_STRENGTH) / (n + PRIOR_STRENGTH)


def _clean_evidence_token(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text or text.lower() in REJECTED_EVIDENCE_STRINGS:
        return None
    return text


def _structured_evidence_record(value: Any) -> dict[str, Any] | None:
    return value if isinstance(value, dict) else None


def _positive_verified_flag(record: dict[str, Any]) -> bool:
    # Only the actual boolean True qualifies. Strings, ints, and truthy objects do not.
    return record.get("verified") is True or record.get("confirmed") is True


def _valid_quote_or_commitment(value: Any) -> bool:
    record = _structured_evidence_record(value)
    if record is None:
        return False
    if not _positive_verified_flag(record):
        return False
    if _clean_evidence_token(record.get("provenance_source")) is None:
        return False
    evidence_id = _clean_evidence_token(record.get("evidence_id") or record.get("quote_id") or record.get("commitment_id"))
    return evidence_id is not None


def _valid_transaction_record(value: Any, *, repeat: bool = False) -> bool:
    record = _structured_evidence_record(value)
    if record is None:
        return False
    if record.get("verified") is not True:
        return False
    if _clean_evidence_token(record.get("provenance_source")) is None:
        return False
    if _clean_evidence_token(record.get("transaction_id")) is None:
        return False
    if repeat:
        count = record.get("repeat_count")
        if not isinstance(count, int) or isinstance(count, bool) or count < 2:
            return False
    return True


def _review_evidence_value(review: dict[str, Any], key: str) -> Any:
    # NLP classification alone cannot establish purchasing or transaction evidence.
    return review.get(key)


def _rate_pair(hits: int, n: int, prior: float) -> dict[str, float | None]:
    observed = _observed_rate(hits, n)
    estimated = _estimated_rate(hits, n, prior)
    return {
        "observed_rate": None if observed is None else round(observed, 6),
        "estimated_rate": None if estimated is None else round(estimated, 6),
        "prior": prior,
        "prior_strength": PRIOR_STRENGTH,
        "shrinkage_weight": None if n <= 0 else round(PRIOR_STRENGTH / (n + PRIOR_STRENGTH), 6),
    }


def _review_signals(review: dict[str, Any]) -> dict[str, Any]:
    clf = review.get("classification") or {}
    requests = clf.get("requests") or []
    complaints = clf.get("complaints") or []
    travel = clf.get("travel_minutes") or 0
    intent = clf.get("purchase_intent") or "unknown"
    wtp = bool(clf.get("willingness_to_pay"))
    negative = clf.get("sentiment") == "negative"
    request_kinds = {(req.get("kind") or "") for req in requests}
    interest = bool(requests) or travel >= 20 or intent == "high"
    purchasing = wtp  # stated WTP only; never treated as a completed purchase
    search = "unmet_search" in request_kinds
    dissatisfaction = negative or bool(complaints)
    quote_request = _valid_quote_or_commitment(_review_evidence_value(review, "quote_request"))
    financial_commitment = _valid_quote_or_commitment(_review_evidence_value(review, "financial_commitment"))
    verified_transaction = _valid_transaction_record(_review_evidence_value(review, "verified_transaction"))
    repeat_transaction = _valid_transaction_record(_review_evidence_value(review, "repeat_transaction"), repeat=True)
    labels = []
    if requests:
        labels.append("request")
    if travel >= 20:
        labels.append("travel_gap")
    if intent == "high":
        labels.append("purchase_intent_high")
    if wtp:
        labels.append("willingness_to_pay")
    if complaints:
        labels.append("complaint")
    if negative:
        labels.append("negative")
    return {
        "interest": interest,
        "purchasing": purchasing,
        "dissatisfaction": dissatisfaction,
        "complaint": bool(complaints),
        "negative": negative,
        "wtp": wtp,
        "request": bool(requests),
        "search": search,
        "quote_request": quote_request,
        "financial_commitment": financial_commitment,
        "verified_transaction": verified_transaction,
        "repeat_transaction": repeat_transaction,
        "travel_gap": travel >= 20,
        "intent_high": intent == "high",
        "price_complaint": any(c.get("category") == "pricing" for c in complaints),
        "labels": labels,
        "raw_label_count": len(labels),
        "overlapping": len(labels) > 1,
    }


def _geo_quality(reviews: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(reviews)
    if n == 0:
        return {
            "with_coordinates": 0,
            "coverage": 0.0,
            "coarse_or_imputed": True,
            "unique_points": 0,
        }
    coords: list[tuple[float, float]] = []
    coarse = 0
    for review in reviews:
        lat, lng = review.get("lat"), review.get("lng")
        if lat is None or lng is None:
            continue
        coords.append((round(float(lat), 5), round(float(lng), 5)))
        centroid = city_centroid(review.get("city") or "")
        if centroid and abs(float(lat) - centroid[0]) < 0.002 and abs(float(lng) - centroid[1]) < 0.002:
            coarse += 1
    unique_points = len(set(coords))
    coverage = len(coords) / n
    coarse_or_imputed = coverage < 1.0 or unique_points <= 1 or (coarse / max(len(coords), 1) >= 0.8)
    return {
        "with_coordinates": len(coords),
        "coverage": round(coverage, 4),
        "coarse_or_imputed": coarse_or_imputed,
        "unique_points": unique_points,
        "centroid_like_count": coarse,
    }


def data_confidence_v2(
    *,
    sample_size: int,
    business_count: int,
    is_synthetic: bool,
    duplicate_rate: float,
    newest: datetime | None,
    timestamp_coverage: float,
    observation_span_days: float | None,
    geo_quality: dict[str, Any],
    unavailable_metrics: list[str],
) -> dict[str, Any]:
    size_factor = min(1.0, sample_size / 200.0)
    diversity = min(1.0, business_count / 4.0)
    ts_factor = max(0.0, min(1.0, timestamp_coverage))
    geo_coverage = float(geo_quality.get("coverage") or 0.0)
    geo_factor = geo_coverage * (0.65 if geo_quality.get("coarse_or_imputed") else 1.0)
    if observation_span_days is None:
        span_factor = 0.0
    else:
        span_factor = min(1.0, max(0.0, observation_span_days) / 90.0)
    freshness = 0.55 if newest is None else 1.0
    if newest is not None:
        age_days = (datetime.now(timezone.utc) - newest).days
        if age_days > 730:
            freshness = 0.55
        elif age_days > 365:
            freshness = 0.75
        elif age_days > 180:
            freshness = 0.9
    dup_penalty = max(0.0, 1.0 - duplicate_rate)
    raw = 100.0 * (
        0.34 * size_factor
        + 0.12 * diversity
        + 0.16 * ts_factor
        + 0.12 * geo_factor
        + 0.10 * span_factor
        + 0.10 * freshness
        + 0.06 * dup_penalty
    )
    unavailable_penalty = min(0.25, 0.05 * len(unavailable_metrics))
    raw *= 1.0 - unavailable_penalty
    if is_synthetic:
        raw *= 0.72
    limitations = []
    if sample_size < 30:
        limitations.append("Sample size is small; treat rankings as directional only.")
    if sample_size < 100:
        limitations.append("Fewer than 100 reviews in this slice; confidence is reduced.")
    if timestamp_coverage < 1.0:
        limitations.append(
            f"Timestamp coverage is {timestamp_coverage:.0%}; missing review dates reduce confidence."
        )
    if timestamp_coverage < TIMESTAMP_COVERAGE_MIN:
        limitations.append("Fewer than half of reviews have timestamps; growth cannot be treated as measured.")
    if observation_span_days is None:
        limitations.append("Observation span is unknown because review timestamps are missing.")
    elif observation_span_days < 90:
        limitations.append(
            f"Observation span is {observation_span_days:.0f} days; short windows reduce confidence."
        )
    if geo_quality.get("coverage", 0) < 1.0:
        limitations.append("Some reviews lack geographic coordinates; geographic coverage is incomplete.")
    if geo_quality.get("coarse_or_imputed"):
        limitations.append("Geographic coordinates are missing or coarse (city/ZIP centroid-level).")
    if is_synthetic:
        limitations.append("This analysis uses clearly labeled SYNTHETIC demonstration data, not live consumer reviews.")
    if business_count < 2:
        limitations.append("Fewer than two businesses in this slice; competitor comparisons are limited.")
    if duplicate_rate > 0.05:
        limitations.append("Duplicate reviews were detected and removed before scoring.")
    if unavailable_metrics:
        limitations.append(
            "Unavailable metrics were excluded from the measured opportunity score: "
            + ", ".join(unavailable_metrics)
            + "."
        )
    limitations.append("Complaint volume is not treated as proof of market demand.")
    limitations.append("Consumer interest is reported separately from stated willingness-to-pay.")
    limitations.append("Stated intent is never treated as a completed or verified transaction.")
    limitations.append("Profitability and startup-cost figures are labeled ESTIMATE, not verified financials.")
    return {
        "score": round(_clamp(raw), 1),
        "sample_size": sample_size,
        "business_count": business_count,
        "is_synthetic": is_synthetic,
        "timestamp_coverage": round(timestamp_coverage, 4),
        "observation_span_days": None if observation_span_days is None else round(observation_span_days, 1),
        "geo_quality": geo_quality,
        "unavailable_metrics": unavailable_metrics,
        "unavailable_penalty": round(unavailable_penalty, 4),
        "limitations": limitations,
        "factors": {
            "size_factor": round(size_factor, 4),
            "diversity": round(diversity, 4),
            "timestamp_coverage": round(ts_factor, 4),
            "geo_factor": round(geo_factor, 4),
            "span_factor": round(span_factor, 4),
            "freshness": round(freshness, 4),
            "dup_penalty": round(dup_penalty, 4),
        },
    }


def _calendar_growth(
    reviews: list[dict[str, Any]],
    signals: list[dict[str, Any]],
) -> dict[str, Any]:
    dated: list[tuple[datetime, dict[str, Any], dict[str, Any]]] = []
    for review, signal in zip(reviews, signals):
        ts = _as_datetime(review.get("reviewed_at"))
        if ts is not None:
            dated.append((ts, review, signal))
    n = len(reviews)
    coverage = (len(dated) / n) if n else 0.0
    base = {
        "available": False,
        "score": None,
        "status": "unavailable",
        "reason": None,
        "window_days": GROWTH_WINDOW_DAYS,
        "timestamp_coverage": round(coverage, 4),
        "recent_n": 0,
        "prior_n": 0,
        "recent_interest_rate": None,
        "prior_interest_rate": None,
        "supporting_review_ids": [],
    }
    if n == 0:
        base["reason"] = "No reviews in slice."
        return base
    if coverage < TIMESTAMP_COVERAGE_MIN:
        base["reason"] = (
            f"Timestamp coverage {coverage:.0%} is below {TIMESTAMP_COVERAGE_MIN:.0%}; "
            "comparable calendar growth is unavailable."
        )
        return base
    if len(dated) < GROWTH_MIN_PER_WINDOW * 2:
        base["reason"] = "Fewer than 16 dated reviews; comparable calendar windows cannot be formed."
        return base

    dated.sort(key=lambda row: row[0])
    anchor = dated[-1][0]
    recent_start = anchor - timedelta(days=GROWTH_WINDOW_DAYS)
    prior_start = anchor - timedelta(days=GROWTH_WINDOW_DAYS * 2)
    recent = [row for row in dated if recent_start < row[0] <= anchor]
    prior = [row for row in dated if prior_start < row[0] <= recent_start]
    base["recent_n"] = len(recent)
    base["prior_n"] = len(prior)
    base["anchor"] = anchor.isoformat()
    base["recent_window"] = {"start": recent_start.isoformat(), "end": anchor.isoformat()}
    base["prior_window"] = {"start": prior_start.isoformat(), "end": recent_start.isoformat()}

    if len(recent) < GROWTH_MIN_PER_WINDOW or len(prior) < GROWTH_MIN_PER_WINDOW:
        base["reason"] = (
            f"Comparable {GROWTH_WINDOW_DAYS}-day windows need at least {GROWTH_MIN_PER_WINDOW} "
            f"dated reviews each; recent={len(recent)}, prior={len(prior)}."
        )
        return base

    def interest_rate(rows: list[tuple[datetime, dict[str, Any], dict[str, Any]]]) -> float:
        hits = sum(1 for _, _, signal in rows if signal["interest"])
        return hits / len(rows)

    recent_rate = interest_rate(recent)
    prior_rate = interest_rate(prior)
    change = recent_rate - prior_rate
    score = _clamp(50.0 + 200.0 * change)
    ids = [review["id"] for _, review, signal in recent + prior if signal["interest"]]
    return {
        "available": True,
        "score": round(score, 1),
        "status": "measured",
        "reason": None,
        "window_days": GROWTH_WINDOW_DAYS,
        "timestamp_coverage": round(coverage, 4),
        "recent_n": len(recent),
        "prior_n": len(prior),
        "recent_interest_rate": round(recent_rate, 4),
        "prior_interest_rate": round(prior_rate, 4),
        "change": round(change, 4),
        "anchor": anchor.isoformat(),
        "recent_window": base["recent_window"],
        "prior_window": base["prior_window"],
        "supporting_review_ids": ids[:40],
        "formula": "G = clamp(50 + 200 * (recent_interest_rate - prior_interest_rate))",
    }


def _explanation(
    *,
    name: str,
    score: float | None,
    available: bool,
    formula: str,
    inputs: dict[str, Any],
    normalized_rates: dict[str, Any] | None = None,
    weights: dict[str, Any] | None = None,
    penalties: list[str] | None = None,
    unavailable_fields: list[str] | None = None,
    supporting_review_ids: list[str] | None = None,
    notes: list[str] | None = None,
) -> dict[str, Any]:
    narrative_score = "unavailable" if score is None else f"{score:.1f}/100"
    return {
        "component": name,
        "available": available,
        "score": score,
        "formula": formula,
        "inputs": inputs,
        "normalized_rates": normalized_rates or {},
        "weights": weights or {},
        "penalties": penalties or [],
        "unavailable_fields": unavailable_fields or [],
        "supporting_review_ids": (supporting_review_ids or [])[:40],
        "notes": notes or [],
        "summary": f"{name.replace('_', ' ')} is {narrative_score}. {formula}",
    }


def score_slice_v2(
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
) -> dict[str, Any]:
    n = len(reviews)
    bcount = len(businesses)
    meta = INDUSTRIES.get(industry, {})
    signals = [_review_signals(r) for r in reviews]

    interest_ids = [r["id"] for r, s in zip(reviews, signals) if s["interest"]]
    purchasing_ids = [r["id"] for r, s in zip(reviews, signals) if s["purchasing"]]
    dissat_ids = [r["id"] for r, s in zip(reviews, signals) if s["dissatisfaction"]]
    overlap_ids = [r["id"] for r, s in zip(reviews, signals) if s["overlapping"]]
    request_n = sum(1 for s in signals if s["request"])
    travel_n = sum(1 for s in signals if s["travel_gap"])
    intent_n = sum(1 for s in signals if s["intent_high"])
    wtp_n = sum(1 for s in signals if s["wtp"])
    neg_n = sum(1 for s in signals if s["negative"])
    complaint_n = sum(1 for s in signals if s["complaint"])
    interest_n = len(interest_ids)
    purchasing_n = len(purchasing_ids)
    search_n = sum(1 for s in signals if s["search"])
    quote_n = sum(1 for s in signals if s["quote_request"])
    commitment_n = sum(1 for s in signals if s["financial_commitment"])
    verified_n = sum(1 for s in signals if s["verified_transaction"])
    repeat_n = sum(1 for s in signals if s["repeat_transaction"])
    collected_uncollected = {
        "quote_requests": any(isinstance(r.get("quote_request"), dict) for r in reviews),
        "financial_commitments": any(isinstance(r.get("financial_commitment"), dict) for r in reviews),
        "verified_transactions": any(isinstance(r.get("verified_transaction"), dict) for r in reviews),
        "repeat_transactions": any(isinstance(r.get("repeat_transaction"), dict) for r in reviews),
    }
    dissat_n = len(dissat_ids)
    raw_label_sum = sum(s["raw_label_count"] for s in signals)
    price_complaints = sum(1 for s in signals if s["price_complaint"])

    timestamps = [_as_datetime(r.get("reviewed_at")) for r in reviews]
    dated = [ts for ts in timestamps if ts is not None]
    timestamp_coverage = (len(dated) / n) if n else 0.0
    newest = max(dated) if dated else None
    oldest = min(dated) if dated else None
    observation_span_days = (newest - oldest).total_seconds() / 86400.0 if newest and oldest else None
    geo_quality = _geo_quality(reviews)

    interest_rates = _rate_pair(interest_n, n, INTEREST_PRIOR)
    purchasing_rates = _rate_pair(purchasing_n, n, PURCHASING_PRIOR)
    dissat_rates = _rate_pair(dissat_n, n, DISSATISFACTION_PRIOR)
    request_rates = _rate_pair(request_n, n, INTEREST_PRIOR)
    search_rates = _rate_pair(search_n, n, INTEREST_PRIOR)
    # Measured scores use observed rates so pure volume scaling cannot change them.
    # Estimated rates are continuous posterior means reported separately.
    interest_rate = None if interest_rates["observed_rate"] is None else float(interest_rates["observed_rate"])
    purchasing_rate = None if purchasing_rates["observed_rate"] is None else float(purchasing_rates["observed_rate"])
    dissat_rate = None if dissat_rates["observed_rate"] is None else float(dissat_rates["observed_rate"])
    request_rate = None if request_rates["observed_rate"] is None else float(request_rates["observed_rate"])

    unavailable: list[str] = []
    unavailable_fields: list[str] = []

    # --- Consumer interest / demand (rate-based, one unit per review) ---
    if interest_rate is None:
        consumer_demand = None
        unavailable.append("consumer_demand")
    else:
        consumer_demand = round(_clamp(interest_rate * 140.0), 1)

    # --- Stated willingness to pay, separate from interest and from transactions ---
    if purchasing_rate is None:
        wtp_score = None
        unavailable.append("willingness_to_pay")
    else:
        wtp_score = round(_clamp(purchasing_rate * 220.0), 1)

    if dissat_rate is None:
        dissatisfaction = None
        unavailable.append("customer_dissatisfaction")
    else:
        dissatisfaction = round(_clamp(dissat_rate * 140.0), 1)

    # --- Population-adjusted provider density ---
    population_available = population is not None and population > 0
    providers_per_10k = None
    density_status = "unavailable"
    density_basis = "population_missing"
    if population_available:
        providers_per_10k = 10000.0 * bcount / float(population)
        density_status = "measured"
        density_basis = population_source or "supplied_population"
    else:
        unavailable_fields.append("population")
        unavailable_fields.append("providers_per_10k")

    # --- Insufficient supply: rate + density, never raw request volume ---
    if interest_rate is None:
        insufficient_supply = None
        unavailable.append("insufficient_supply")
        supply_formula = "unavailable because sample size is 0"
        scarcity = None
        provider_relief = None
    elif population_available and providers_per_10k is not None:
        scarcity = _clamp(100.0 * max(0.0, 1.0 - providers_per_10k / DENSITY_SCARCITY_ZERO_AT))
        interest_points = _clamp(interest_rate * 200.0)
        insufficient_supply = round(_clamp(0.65 * interest_points + 0.35 * scarcity), 1)
        supply_formula = (
            "S = clamp(0.65 * clamp(observed_interest_rate * 200) + 0.35 * scarcity); "
            "scarcity = clamp(100 * max(0, 1 - providers_per_10k / 8)); "
            "8/10k is an uncalibrated planning assumption pending industry-specific validation"
        )
        provider_relief = None
    else:
        # Fallback uses provider COUNT only as a saturating relief term.
        # Request volume never enters the formula, so 4x reviews cannot inflate S.
        provider_relief = min(1.0, bcount / PROVIDER_RELIEF_FULL_AT)
        insufficient_supply = round(
            _clamp(interest_rate * 200.0 * (1.15 - 0.50 * provider_relief)),
            1,
        )
        scarcity = None
        supply_formula = (
            "population unavailable: S = clamp(interest_rate * 200 * (1.15 - 0.50 * min(1, b/12))); "
            "fallback is flagged and does not use raw request counts"
        )
        unavailable.append("providers_per_10k")

    growth = _calendar_growth(reviews, signals)
    if not growth["available"]:
        unavailable.append("demand_growth")
        growth_score = None
    else:
        growth_score = growth["score"]

    # Profitability is always an ESTIMATE and never enters measured opportunity.
    base_profit = 55.0
    if meta:
        earn_high = meta.get("owner_earnings_high", 100000)
        base_profit = min(80.0, 35 + earn_high / 5000)
    if n:
        profitability = _clamp(
            base_profit + (wtp_n / n) * 30 - (price_complaints / n) * 10
        )
    else:
        profitability = None
    profitability_score = None if profitability is None else round(profitability, 1)

    capital = meta.get("capital_intensity", 0.5) if meta else 0.5
    ease = round(_clamp(100 - capital * 70 - min(bcount, 12) * 2.5), 1)

    components: dict[str, float | None] = {
        "consumer_demand": consumer_demand,
        "insufficient_supply": insufficient_supply,
        "willingness_to_pay": wtp_score,
        "customer_dissatisfaction": dissatisfaction,
        "demand_growth": growth_score,
        "estimated_profitability": profitability_score,
        "ease_of_market_entry": ease,
    }

    measured_available = {
        key: components[key]
        for key in MEASURED_COMPONENT_KEYS
        if components.get(key) is not None
    }
    founder_measured_weights = {k: FOUNDER_WEIGHTS[k] for k in MEASURED_COMPONENT_KEYS}
    weight_mass = sum(founder_measured_weights[k] for k in measured_available)
    if weight_mass <= 0:
        active_weights = {k: 0.0 for k in MEASURED_COMPONENT_KEYS}
        opportunity = None
        unavailable.append("opportunity_score")
    else:
        active_weights = {
            k: (founder_measured_weights[k] / weight_mass if k in measured_available else 0.0)
            for k in MEASURED_COMPONENT_KEYS
        }
        opportunity = round(
            _clamp(sum(measured_available[k] * active_weights[k] for k in measured_available)),
            1,
        )

    saturation = None if n == 0 else round(_clamp(min(100.0, bcount * 12 + (n / max(bcount, 1)) * 0.4)), 1)
    vulnerability = None if n == 0 else round(_clamp((complaint_n / n) * 130), 1)
    frustration = None if n == 0 else round(_clamp((neg_n / n) * 140), 1)
    unmet = None if interest_rate is None else round(_clamp(interest_rate * 180), 1)

    confidence = data_confidence_v2(
        sample_size=n,
        business_count=bcount,
        is_synthetic=is_synthetic,
        duplicate_rate=duplicate_rate,
        newest=newest,
        timestamp_coverage=timestamp_coverage,
        observation_span_days=observation_span_days,
        geo_quality=geo_quality,
        unavailable_metrics=sorted(set(unavailable)),
    )

    startup_low = meta.get("startup_cost_low")
    startup_high = meta.get("startup_cost_high")
    earnings_low = meta.get("owner_earnings_low")
    earnings_high = meta.get("owner_earnings_high")
    employees = meta.get("typical_employees")
    fits_budget = True if budget is None or startup_low is None else startup_low <= budget
    fits_earnings = True if min_earnings is None or earnings_high is None else earnings_high >= min_earnings
    fits_employees = True if max_employees is None or employees is None else employees <= max_employees

    complaint_counter: Counter[str] = Counter()
    request_texts: list[str] = []
    evidence_ids: list[str] = []
    for review, signal in zip(reviews, signals):
        for complaint in review["classification"].get("complaints") or []:
            complaint_counter[complaint.get("label") or complaint.get("category")] += 1
        for req in review["classification"].get("requests") or []:
            request_texts.append(req.get("text") or "")
        if signal["interest"] or signal["purchasing"] or signal["dissatisfaction"]:
            evidence_ids.append(review["id"])

    smoothing_note = (
        "Measured scores use observed per-review rates. "
        "Estimated rates use continuous shrinkage (k + prior*12) / (n + 12) for every n >= 1 "
        "and converge toward the observed rate as n grows."
    )

    def _tier_payload(key: str, label: str, tier: int, hits: int | None, rates: dict[str, Any] | None, collected: bool) -> dict[str, Any]:
        if not collected:
            return {
                "tier": tier,
                "key": key,
                "label": label,
                "status": "unavailable",
                "review_count": None,
                "observed_rate": None,
                "estimated_rate": None,
                "transaction_validated": False,
                "note": "This evidence category is not collected in the current review pipeline.",
            }
        return {
            "tier": tier,
            "key": key,
            "label": label,
            "status": "measured",
            "review_count": hits,
            "observed_rate": None if not rates else rates.get("observed_rate"),
            "estimated_rate": None if not rates else rates.get("estimated_rate"),
            "transaction_validated": key in TRANSACTION_TIER_KEYS,
            "note": (
                "Transaction-validated purchasing evidence."
                if key in TRANSACTION_TIER_KEYS
                else "Review-derived statement or search signal. Not a completed purchase."
            ),
        }

    evidence_tiers = [
        _tier_payload("general_consumer_interest", "General consumer interest", 1, interest_n, interest_rates, n > 0),
        _tier_payload("explicit_customer_requests", "Explicit customer requests", 2, request_n, request_rates, n > 0),
        _tier_payload("active_purchasing_searches", "Active purchasing searches", 3, search_n, search_rates, n > 0),
        _tier_payload("stated_willingness_to_pay", "Stated willingness to pay", 4, purchasing_n, purchasing_rates, n > 0),
        _tier_payload(
            "quote_requests",
            "Quote requests",
            5,
            quote_n,
            _rate_pair(quote_n, n, PURCHASING_PRIOR),
            collected_uncollected["quote_requests"],
        ),
        _tier_payload(
            "financial_commitments",
            "Financial commitments",
            6,
            commitment_n,
            _rate_pair(commitment_n, n, PURCHASING_PRIOR),
            collected_uncollected["financial_commitments"],
        ),
        _tier_payload(
            "verified_transactions",
            "Verified transactions",
            7,
            verified_n,
            _rate_pair(verified_n, n, PURCHASING_PRIOR),
            collected_uncollected["verified_transactions"],
        ),
        _tier_payload(
            "repeat_transactions",
            "Repeat transactions",
            8,
            repeat_n,
            _rate_pair(repeat_n, n, PURCHASING_PRIOR),
            collected_uncollected["repeat_transactions"],
        ),
    ]
    transaction_validated = any(
        tier["status"] == "measured" and tier["key"] in TRANSACTION_TIER_KEYS and (tier["review_count"] or 0) > 0
        for tier in evidence_tiers
    )
    stated_wtp = {
        "kind": "stated_willingness_to_pay",
        "review_count": purchasing_n,
        "rate": None if purchasing_rate is None else round(purchasing_rate, 4),
        "observed_rate": purchasing_rates["observed_rate"],
        "estimated_rate": purchasing_rates["estimated_rate"],
        "score": wtp_score,
        "includes": ["explicit_willingness_to_pay"],
        "transaction_validated": False,
        "note": "Stated willingness-to-pay language. Distinct from requests, complaints, and completed purchases.",
    }

    explanations = {
        "consumer_demand": _explanation(
            name="consumer_demand",
            score=consumer_demand,
            available=consumer_demand is not None,
            formula="D = clamp(observed_interest_rate * 140); observed interest is the share of reviews with a request, 20+ minute travel, or high stated intent, capped at one unit per review. Estimated interest uses continuous shrinkage.",
            inputs={
                "n": n,
                "interest_reviews": interest_n,
                "request_reviews": request_n,
                "travel_gap_reviews": travel_n,
                "high_intent_reviews": intent_n,
                "raw_label_sum_before_dedup": raw_label_sum,
                "overlapping_multi_label_reviews": len(overlap_ids),
            },
            normalized_rates={
                "observed_interest_rate": interest_rates["observed_rate"],
                "estimated_interest_rate": interest_rates["estimated_rate"],
            },
            supporting_review_ids=interest_ids,
            notes=[
                smoothing_note,
                "Overlapping labels on one review contribute at most one interest unit.",
                "Stated willingness-to-pay is excluded from consumer interest and scored separately.",
            ],
        ),
        "insufficient_supply": _explanation(
            name="insufficient_supply",
            score=insufficient_supply,
            available=insufficient_supply is not None,
            formula=supply_formula,
            inputs={
                "provider_count": bcount,
                "population": population if population_available else None,
                "providers_per_10k": None if providers_per_10k is None else round(providers_per_10k, 4),
                "density_status": density_status,
                "density_basis": density_basis,
                "scarcity": None if scarcity is None else round(scarcity, 2),
                "provider_relief": None if provider_relief is None else round(provider_relief, 4),
                "scarcity_zero_at_providers_per_10k": DENSITY_SCARCITY_ZERO_AT,
                "scarcity_threshold_status": DENSITY_SCARCITY_STATUS,
                "scarcity_threshold_note": DENSITY_SCARCITY_NOTE,
            },
            normalized_rates={
                "observed_interest_rate": interest_rates["observed_rate"],
                "estimated_interest_rate": interest_rates["estimated_rate"],
            },
            unavailable_fields=[] if population_available else ["population", "providers_per_10k"],
            supporting_review_ids=interest_ids,
            notes=[
                "Insufficient supply uses observed interest RATE and provider density, not raw request counts.",
                "Multiplying review volume while holding rates and providers constant does not change S.",
                DENSITY_SCARCITY_NOTE,
            ],
        ),
        "willingness_to_pay": _explanation(
            name="willingness_to_pay",
            score=wtp_score,
            available=wtp_score is not None,
            formula="W = clamp(observed_stated_wtp_rate * 220); the observed rate is the share of reviews with explicit willingness-to-pay language.",
            inputs={"n": n, "wtp_reviews": purchasing_n, "high_intent_reviews": intent_n},
            normalized_rates={
                "observed_stated_wtp_rate": purchasing_rates["observed_rate"],
                "estimated_stated_wtp_rate": purchasing_rates["estimated_rate"],
            },
            supporting_review_ids=purchasing_ids,
            notes=[
                "Stated willingness-to-pay is not a verified transaction.",
                "Classifier purchase_intent is reported with consumer interest because it is correlated with requests.",
                "Completed purchases are never inferred from statements of intent.",
            ],
        ),
        "customer_dissatisfaction": _explanation(
            name="customer_dissatisfaction",
            score=dissatisfaction,
            available=dissatisfaction is not None,
            formula="U = clamp(dissatisfaction_rate * 140); a review counts once if it is negative or contains a complaint.",
            inputs={"n": n, "dissatisfied_reviews": dissat_n, "negative_reviews": neg_n, "complaint_reviews": complaint_n},
            normalized_rates={
                "observed_dissatisfaction_rate": dissat_rates["observed_rate"],
                "estimated_dissatisfaction_rate": dissat_rates["estimated_rate"],
            },
            supporting_review_ids=dissat_ids,
            notes=["Negative sentiment and complaints on the same review are not double-counted."],
        ),
        "demand_growth": _explanation(
            name="demand_growth",
            score=growth_score,
            available=bool(growth["available"]),
            formula=growth.get("formula")
            or "Growth is unavailable unless two equal-length calendar windows have sufficient dated coverage.",
            inputs={
                "window_days": GROWTH_WINDOW_DAYS,
                "recent_n": growth.get("recent_n"),
                "prior_n": growth.get("prior_n"),
                "recent_window": growth.get("recent_window"),
                "prior_window": growth.get("prior_window"),
                "reason": growth.get("reason"),
            },
            normalized_rates={
                "recent_interest_rate": growth.get("recent_interest_rate"),
                "prior_interest_rate": growth.get("prior_interest_rate"),
            },
            unavailable_fields=[] if growth["available"] else ["demand_growth"],
            supporting_review_ids=growth.get("supporting_review_ids") or [],
            notes=["v2 does not split reviews into older/newer halves by count."],
        ),
        "estimated_profitability": _explanation(
            name="estimated_profitability",
            score=profitability_score,
            available=profitability_score is not None,
            formula="P = clamp(base_profit + 30*(wtp_n/n) - 10*(price_complaints/n)); labeled ESTIMATE and excluded from measured opportunity.",
            inputs={
                "base_profit": base_profit,
                "wtp_reviews": wtp_n,
                "price_complaints": price_complaints,
                "n": n,
            },
            notes=["ESTIMATE / modeled prior. Not a measured demand signal."],
        ),
        "ease_of_market_entry": _explanation(
            name="ease_of_market_entry",
            score=ease,
            available=True,
            formula="E = clamp(100 - 70 * capital_intensity - 2.5 * min(b, 12)); catalog planning factor.",
            inputs={"capital_intensity": capital, "provider_count": bcount},
            notes=["Catalog-based planning factor, not a measured consumer-demand signal."],
        ),
        "opportunity_score": _explanation(
            name="opportunity_score",
            score=opportunity,
            available=opportunity is not None,
            formula="Measured opportunity is the weighted sum of available measured components after dropping unavailable metrics and renormalizing founder weights. Estimated profitability is excluded.",
            inputs={"available_measured_components": list(measured_available.keys())},
            weights={
                "founder_weights": FOUNDER_WEIGHTS,
                "active_measured_weights": {k: round(v, 4) for k, v in active_weights.items()},
                "excluded_from_measured_score": ["estimated_profitability"],
            },
            unavailable_fields=sorted(set(unavailable)),
            notes=[
                "Sample-size effects change confidence, not the measured opportunity score.",
                "No silent midpoint default is substituted for a missing component.",
            ],
        ),
        "data_confidence": _explanation(
            name="data_confidence",
            score=confidence["score"],
            available=True,
            formula="Confidence combines sample size, provider diversity, timestamp coverage, geographic coverage, observation span, freshness, duplicate rate, unavailable-metric penalties, and a synthetic-data discount.",
            inputs=confidence["factors"],
            penalties=confidence["limitations"],
            unavailable_fields=confidence["unavailable_metrics"],
        ),
    }

    reviews_per_30d = None
    if observation_span_days and observation_span_days > 0:
        reviews_per_30d = round(n / (observation_span_days / 30.0), 2)

    return {
        "scoring_version": SCORING_VERSION,
        "industry": industry,
        "industry_label": meta.get("label", industry),
        "opportunity_score": opportunity,
        "confidence_score": confidence["score"],
        "components": components,
        "weights": FOUNDER_WEIGHTS,
        "active_weights": {k: round(v, 4) for k, v in active_weights.items()},
        "measured_components": list(MEASURED_COMPONENT_KEYS),
        "unavailable_metrics": sorted(set(unavailable)),
        "submetrics": {
            "market_saturation": saturation,
            "competitor_vulnerability": vulnerability,
            "customer_frustration_index": frustration,
            "unmet_demand_index": unmet,
            "data_confidence": confidence["score"],
        },
        "sample_size": n,
        "competitor_count": bcount,
        "request_count": request_n,
        "travel_gap_count": travel_n,
        "wtp_count": wtp_n,
        "negative_count": neg_n,
        "interest_count": interest_n,
        "purchasing_count": purchasing_n,
        "overlap_review_count": len(overlap_ids),
        "request_rate": None if request_rate is None else round(request_rate, 4),
        "interest_rate": None if interest_rate is None else round(interest_rate, 4),
        "purchasing_rate": None if purchasing_rate is None else round(purchasing_rate, 4),
        "rate_estimates": {
            "interest": interest_rates,
            "requests": request_rates,
            "active_purchasing_searches": search_rates,
            "stated_willingness_to_pay": purchasing_rates,
            "dissatisfaction": dissat_rates,
            "methodology": "continuous_shrinkage",
            "formula": "(hits + prior * 12) / (n + 12)",
            "measured_scores_use": "observed_rate",
        },
        "consumer_interest": {
            "kind": "general_consumer_interest",
            "review_count": interest_n,
            "rate": None if interest_rate is None else round(interest_rate, 4),
            "observed_rate": interest_rates["observed_rate"],
            "estimated_rate": interest_rates["estimated_rate"],
            "score": consumer_demand,
            "includes": ["requests", "travel_gap_20_plus", "stated_high_intent"],
            "note": "Soft interest and requests. Not stated willingness-to-pay and not a completed purchase.",
        },
        "stated_willingness_to_pay": stated_wtp,
        "validated_purchasing_demand": {
            **stated_wtp,
            "kind": "validated_purchasing_demand",
            "deprecated": True,
            "alias_of": "stated_willingness_to_pay",
            "note": "Deprecated alias for stated_willingness_to_pay. WTP language is not transaction-validated demand.",
        },
        "evidence_tiers": evidence_tiers,
        "transaction_validated_purchasing": {
            "available": any(tier["status"] == "measured" for tier in evidence_tiers if tier["key"] in TRANSACTION_TIER_KEYS),
            "validated": transaction_validated,
            "note": "Purchasing is transaction-validated only when verified_transactions or repeat_transactions are available.",
        },
        "provider_density": {
            "provider_count": bcount,
            "population": population if population_available else None,
            "population_status": "supplied" if population_available else "unavailable",
            "population_source": density_basis,
            "providers_per_10k": None if providers_per_10k is None else round(providers_per_10k, 4),
            "status": density_status,
            "scarcity_zero_at_providers_per_10k": DENSITY_SCARCITY_ZERO_AT,
            "scarcity_threshold_status": DENSITY_SCARCITY_STATUS,
            "scarcity_threshold_note": DENSITY_SCARCITY_NOTE,
        },
        "observation": {
            "timestamp_coverage": round(timestamp_coverage, 4),
            "oldest": oldest.isoformat() if oldest else None,
            "newest": newest.isoformat() if newest else None,
            "span_days": None if observation_span_days is None else round(observation_span_days, 1),
            "reviews_per_30d": reviews_per_30d,
            "geo_quality": geo_quality,
        },
        "growth": growth,
        "top_complaints": complaint_counter.most_common(6),
        "sample_requests": request_texts[:8],
        "evidence_review_ids": evidence_ids[:40],
        "estimates": {
            "startup_cost_low": startup_low,
            "startup_cost_high": startup_high,
            "owner_earnings_low": earnings_low,
            "owner_earnings_high": earnings_high,
            "typical_employees": employees,
            "profitability_score": profitability_score,
            "profitability_label": "ESTIMATE",
            "included_in_measured_opportunity": False,
            "estimate_label": "ESTIMATE — industry planning ranges, not verified financials",
        },
        "filters": {
            "fits_budget": fits_budget,
            "fits_earnings": fits_earnings,
            "fits_employees": fits_employees,
        },
        "confidence": confidence,
        "explanations": explanations,
        "validation_experiments": [
            "Interview 10 local customers about the top unmet request.",
            "Mystery-shop two incumbents for the leading complaint category.",
            "Price-test the willingness-to-pay signal with a landing page.",
        ],
        "is_synthetic": is_synthetic,
        "disclaimer": (
            "SYNTHETIC DEMONSTRATION DATA — scores describe patterns in the demo dataset only."
            if is_synthetic
            else "Scores are statistical summaries of imported reviews and are not guarantees of business outcomes."
        ),
    }
