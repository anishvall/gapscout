"""Market Opportunity Score (0-100) using founder initial weights.

Complaint volume alone is never treated as proof of demand. Scores are
discounted by sample size, synthetic-data flags, and review-volume bias.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Any

from app.geo import INDUSTRIES

WEIGHTS = {
    "consumer_demand": 0.25,
    "insufficient_supply": 0.20,
    "willingness_to_pay": 0.15,
    "customer_dissatisfaction": 0.15,
    "demand_growth": 0.10,
    "estimated_profitability": 0.10,
    "ease_of_market_entry": 0.05,
}


def _clamp(value: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, value))


def data_confidence(
    *,
    sample_size: int,
    business_count: int,
    is_synthetic: bool,
    duplicate_rate: float,
    newest: datetime | None,
) -> dict[str, Any]:
    size_factor = min(1.0, sample_size / 200.0)
    diversity = min(1.0, business_count / 4.0)
    freshness = 1.0
    if newest is not None:
        age_days = (datetime.now(timezone.utc) - newest.replace(tzinfo=newest.tzinfo or timezone.utc)).days
        if age_days > 730:
            freshness = 0.55
        elif age_days > 365:
            freshness = 0.75
        elif age_days > 180:
            freshness = 0.9
    dup_penalty = max(0.0, 1.0 - duplicate_rate)
    raw = 100.0 * (0.5 * size_factor + 0.2 * diversity + 0.2 * freshness + 0.1 * dup_penalty)
    if is_synthetic:
        raw *= 0.72  # demonstration data cannot support real-world certainty
    limitations = []
    if sample_size < 30:
        limitations.append("Sample size is small; treat rankings as directional only.")
    if sample_size < 100:
        limitations.append("Fewer than 100 reviews in this slice; confidence is reduced.")
    if is_synthetic:
        limitations.append("This analysis uses clearly labeled SYNTHETIC demonstration data, not live consumer reviews.")
    if business_count < 2:
        limitations.append("Fewer than two businesses in this slice; competitor comparisons are limited.")
    if duplicate_rate > 0.05:
        limitations.append("Duplicate reviews were detected and removed before scoring.")
    limitations.append("Complaint volume is not treated as proof of market demand.")
    limitations.append("Profitability and startup-cost figures are labeled estimates, not verified financials.")
    return {
        "score": round(_clamp(raw), 1),
        "sample_size": sample_size,
        "business_count": business_count,
        "is_synthetic": is_synthetic,
        "limitations": limitations,
    }


def _demand_growth(reviews: list[dict[str, Any]]) -> float:
    dated = [r for r in reviews if r.get("reviewed_at")]
    if len(dated) < 8:
        return 40.0  # unknown growth stays near midpoint, not inflated
    dated.sort(key=lambda r: r["reviewed_at"])
    mid = len(dated) // 2
    older, newer = dated[:mid], dated[mid:]

    def demand_rate(rows: list[dict[str, Any]]) -> float:
        if not rows:
            return 0.0
        hits = sum(
            1
            for r in rows
            if r["classification"].get("requests") or r["classification"].get("travel_minutes")
        )
        return hits / len(rows)

    old_r, new_r = demand_rate(older), demand_rate(newer)
    if old_r == 0:
        return 55.0 if new_r > 0 else 40.0
    change = (new_r - old_r) / max(old_r, 0.05)
    return _clamp(50 + change * 40)


def score_slice(
    *,
    industry: str,
    reviews: list[dict[str, Any]],
    businesses: list[dict[str, Any]],
    is_synthetic: bool,
    duplicate_rate: float = 0.0,
    budget: float | None = None,
    min_earnings: float | None = None,
    max_employees: int | None = None,
) -> dict[str, Any]:
    n = len(reviews)
    bcount = len(businesses)
    meta = INDUSTRIES.get(industry, {})
    newest = None
    for r in reviews:
        ts = r.get("reviewed_at")
        if ts and (newest is None or ts > newest):
            newest = ts

    request_n = sum(1 for r in reviews if r["classification"].get("requests"))
    travel_n = sum(1 for r in reviews if (r["classification"].get("travel_minutes") or 0) >= 20)
    intent_n = sum(1 for r in reviews if r["classification"].get("purchase_intent") == "high")
    wtp_n = sum(1 for r in reviews if r["classification"].get("willingness_to_pay"))
    neg_n = sum(1 for r in reviews if r["classification"].get("sentiment") == "negative")
    complaint_n = sum(1 for r in reviews if r["classification"].get("complaints"))

    demand_rate = (request_n + travel_n + 0.5 * intent_n) / max(n, 1)
    consumer_demand = _clamp(demand_rate * 140)

    # Insufficient supply: demand signals relative to provider count.
    providers = max(bcount, 1)
    supply_gap = (request_n + travel_n) / providers
    insufficient_supply = _clamp(min(100.0, supply_gap * 18 + (12 if bcount <= 3 else 0)))

    wtp_score = _clamp((wtp_n / max(n, 1)) * 220)
    dissatisfaction = _clamp(((neg_n + complaint_n) / max(n * 2, 1)) * 160)
    growth = _demand_growth(reviews)

    # Profitability is an industry baseline estimate, adjusted by WTP and price complaints.
    price_complaints = sum(
        1
        for r in reviews
        if any(c.get("category") == "pricing" for c in r["classification"].get("complaints") or [])
    )
    base_profit = 55.0
    if meta:
        earn_high = meta.get("owner_earnings_high", 100000)
        base_profit = min(80.0, 35 + earn_high / 5000)
    profitability = _clamp(base_profit + (wtp_n / max(n, 1)) * 30 - (price_complaints / max(n, 1)) * 10)

    capital = meta.get("capital_intensity", 0.5) if meta else 0.5
    ease = _clamp(100 - capital * 70 - min(bcount, 12) * 2.5)

    components = {
        "consumer_demand": round(consumer_demand, 1),
        "insufficient_supply": round(insufficient_supply, 1),
        "willingness_to_pay": round(wtp_score, 1),
        "customer_dissatisfaction": round(dissatisfaction, 1),
        "demand_growth": round(growth, 1),
        "estimated_profitability": round(profitability, 1),
        "ease_of_market_entry": round(ease, 1),
    }
    opportunity = sum(components[k] * WEIGHTS[k] for k in WEIGHTS)

    # Sample-size shrinkage toward 50 when evidence is thin.
    shrink = min(1.0, n / 80.0)
    opportunity = 50 + (opportunity - 50) * shrink

    saturation = _clamp(min(100.0, bcount * 12 + (n / max(bcount, 1)) * 0.4))
    vulnerability = _clamp((complaint_n / max(n, 1)) * 130)
    frustration = _clamp((neg_n / max(n, 1)) * 140)
    unmet = _clamp(((request_n + travel_n) / max(n, 1)) * 180)
    confidence = data_confidence(
        sample_size=n,
        business_count=bcount,
        is_synthetic=is_synthetic,
        duplicate_rate=duplicate_rate,
        newest=newest,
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
    for r in reviews:
        for c in r["classification"].get("complaints") or []:
            complaint_counter[c.get("label") or c.get("category")] += 1
        for req in r["classification"].get("requests") or []:
            request_texts.append(req.get("text") or "")
        if r["classification"].get("complaints") or r["classification"].get("requests") or r["classification"].get("travel_minutes"):
            evidence_ids.append(r["id"])

    return {
        "industry": industry,
        "industry_label": meta.get("label", industry),
        "opportunity_score": round(_clamp(opportunity), 1),
        "confidence_score": confidence["score"],
        "components": components,
        "weights": WEIGHTS,
        "submetrics": {
            "market_saturation": round(saturation, 1),
            "competitor_vulnerability": round(vulnerability, 1),
            "customer_frustration_index": round(frustration, 1),
            "unmet_demand_index": round(unmet, 1),
            "data_confidence": confidence["score"],
        },
        "sample_size": n,
        "competitor_count": bcount,
        "request_count": request_n,
        "travel_gap_count": travel_n,
        "wtp_count": wtp_n,
        "negative_count": neg_n,
        "top_complaints": complaint_counter.most_common(6),
        "sample_requests": request_texts[:8],
        "evidence_review_ids": evidence_ids[:40],
        "estimates": {
            "startup_cost_low": startup_low,
            "startup_cost_high": startup_high,
            "owner_earnings_low": earnings_low,
            "owner_earnings_high": earnings_high,
            "typical_employees": employees,
            "estimate_label": "ESTIMATE — industry planning ranges, not verified financials",
        },
        "filters": {
            "fits_budget": fits_budget,
            "fits_earnings": fits_earnings,
            "fits_employees": fits_employees,
        },
        "confidence": confidence,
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


def cluster_complaints(reviews: list[dict[str, Any]]) -> list[dict[str, Any]]:
    buckets: dict[str, dict[str, Any]] = {}
    for r in reviews:
        for c in r["classification"].get("complaints") or []:
            key = c.get("category") or "other"
            bucket = buckets.setdefault(
                key,
                {
                    "category": key,
                    "label": c.get("label") or key,
                    "count": 0,
                    "explicit_count": 0,
                    "review_ids": [],
                    "businesses": Counter(),
                    "cities": Counter(),
                },
            )
            bucket["count"] += 1
            if c.get("evidence_type") == "explicit":
                bucket["explicit_count"] += 1
            if r["id"] not in bucket["review_ids"]:
                bucket["review_ids"].append(r["id"])
            bucket["businesses"][r.get("business_name") or "unknown"] += 1
            bucket["cities"][r.get("city") or "unknown"] += 1
    clustered = []
    for bucket in buckets.values():
        clustered.append(
            {
                "category": bucket["category"],
                "label": bucket["label"],
                "count": bucket["count"],
                "explicit_count": bucket["explicit_count"],
                "review_ids": bucket["review_ids"][:50],
                "top_businesses": bucket["businesses"].most_common(5),
                "cities": bucket["cities"].most_common(8),
                "evidence_type": "explicit",
            }
        )
    clustered.sort(key=lambda x: x["count"], reverse=True)
    return clustered


def cluster_requests(reviews: list[dict[str, Any]]) -> list[dict[str, Any]]:
    buckets: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"kind": "", "count": 0, "examples": [], "review_ids": [], "cities": Counter()}
    )
    for r in reviews:
        for req in r["classification"].get("requests") or []:
            kind = req.get("kind") or "request"
            b = buckets[kind]
            b["kind"] = kind
            b["count"] += 1
            if len(b["examples"]) < 6:
                b["examples"].append(req.get("text"))
            if r["id"] not in b["review_ids"]:
                b["review_ids"].append(r["id"])
            b["cities"][r.get("city") or "unknown"] += 1
        travel = r["classification"].get("travel_minutes")
        if travel and travel >= 20:
            b = buckets["travel_gap"]
            b["kind"] = "travel_gap"
            b["count"] += 1
            if len(b["examples"]) < 6:
                b["examples"].append(f"Reported {travel} minute travel")
            if r["id"] not in b["review_ids"]:
                b["review_ids"].append(r["id"])
            b["cities"][r.get("city") or "unknown"] += 1
    out = []
    for b in buckets.values():
        if not b["kind"]:
            continue
        out.append(
            {
                "kind": b["kind"],
                "count": b["count"],
                "examples": b["examples"],
                "review_ids": b["review_ids"][:50],
                "cities": b["cities"].most_common(8),
                "evidence_type": "explicit",
            }
        )
    out.sort(key=lambda x: x["count"], reverse=True)
    return out
