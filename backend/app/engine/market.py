"""Market slicing on top of the existing Bay Area catalog and scoring engine.

Geographic filtering reuses `app.geo` haversine and city/ZIP centroids.
Opportunity scores reuse `app.intelligence.scoring.score_slice` so Scoring v2
can replace that module later without rewriting the skill wrappers.
"""

from __future__ import annotations

from typing import Any

from app.engine.dataset import ClassifiedDataset, load_classified_dataset, load_classified_dataset_cached
from app.engine.errors import LocationError
from app.engine.stats import rate_block
from app.geo import (
    CITIES,
    INDUSTRIES,
    city_centroid,
    city_from_zip,
    haversine_miles,
    normalize_city,
    normalize_industry,
    normalize_zip,
    zip_centroid,
)
from app.intelligence.scoring import cluster_complaints, cluster_requests, data_confidence, score_slice
from app.services.analysis import resolve_origin


def parse_location(location: str | None, zip_code: str | None = None) -> dict[str, Any]:
    raw = (location or "").strip()
    z = normalize_zip(zip_code) or normalize_zip(raw)
    city_part = raw
    if "," in raw:
        city_part = raw.split(",", 1)[0].strip()
    city = normalize_city(city_part) or (city_from_zip(z) if z else None)
    if not city and not z:
        raise LocationError(
            "unknown_location",
            f"Could not resolve location {location!r} against the current catalog.",
            details={"location": location, "zip_code": zip_code, "catalog_cities": list(CITIES)},
        )
    resolved_city, origin = resolve_origin(city, z)
    if origin is None and resolved_city:
        origin = city_centroid(resolved_city) if resolved_city in CITIES else None
    if origin is None and z:
        origin = zip_centroid(z)
    return {
        "raw": raw or zip_code,
        "city": resolved_city or city,
        "zip_code": z,
        "origin": {"lat": origin[0], "lng": origin[1]} if origin else None,
        "geo_provider": "catalog_haversine",
        "geo_provider_note": (
            "Uses the existing Bay Area city/ZIP catalog and haversine distance. "
            "Live Overture/Census adapters are reserved for feature/live-market-data."
        ),
    }


def _in_radius(review: dict[str, Any], origin: dict[str, float] | None, city: str | None, radius_miles: float) -> bool:
    if origin and review.get("lat") is not None and review.get("lng") is not None:
        return haversine_miles(origin["lat"], origin["lng"], review["lat"], review["lng"]) <= radius_miles
    if city:
        return review.get("city") == city
    return True


def filter_slice(
    dataset: ClassifiedDataset,
    *,
    location: str | None,
    zip_code: str | None,
    radius_miles: float,
    industry: str | None,
) -> dict[str, Any]:
    parsed = parse_location(location, zip_code)
    industry_slug = normalize_industry(industry) if industry else "any"
    if industry and industry_slug is None:
        industry_slug = "any"
    reviews = []
    for review in dataset.reviews:
        if industry_slug and industry_slug != "any" and review["industry"] != industry_slug:
            continue
        if _in_radius(review, parsed["origin"], parsed["city"], radius_miles):
            reviews.append(review)
    biz_ids = {r["business_id"] for r in reviews}
    businesses = [b for b in dataset.businesses if b["id"] in biz_ids]
    return {
        "location": parsed,
        "industry": industry_slug or "any",
        "radius_miles": radius_miles,
        "reviews": reviews,
        "businesses": businesses,
    }


def score_industries(
    reviews: list[dict[str, Any]],
    businesses: list[dict[str, Any]],
    *,
    is_synthetic: bool,
    duplicate_rate: float,
    budget: float | None,
    industry: str,
) -> list[dict[str, Any]]:
    slugs = list(INDUSTRIES.keys()) if industry == "any" else [industry]
    opportunities = []
    for slug in slugs:
        slice_reviews = [r for r in reviews if r["industry"] == slug]
        slice_biz = [b for b in businesses if b["industry"] == slug]
        if not slice_reviews:
            continue
        scored = score_slice(
            industry=slug,
            reviews=slice_reviews,
            businesses=slice_biz,
            is_synthetic=is_synthetic,
            duplicate_rate=duplicate_rate,
            budget=budget,
        )
        n = scored["sample_size"]
        scored["confidence_intervals"] = {
            "request_rate": rate_block(scored["request_count"], n, "explicit request rate"),
            "travel_gap_rate": rate_block(scored["travel_gap_count"], n, "travel-gap rate"),
            "negative_rate": rate_block(scored["negative_count"], n, "negative sentiment rate"),
            "wtp_rate": rate_block(scored["wtp_count"], n, "willingness-to-pay rate"),
        }
        opportunities.append(scored)
    opportunities.sort(key=lambda o: o["opportunity_score"], reverse=True)
    return opportunities


def competitor_rows(reviews: list[dict[str, Any]], businesses: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_biz: dict[str, list[dict[str, Any]]] = {}
    for review in reviews:
        by_biz.setdefault(review["business_id"], []).append(review)
    rows = []
    for business in businesses:
        items = by_biz.get(business["id"], [])
        if not items:
            continue
        rated = [r["rating"] for r in items if r.get("rating") is not None]
        neg = sum(1 for r in items if r["classification"].get("sentiment") == "negative")
        weakness_counts: dict[str, int] = {}
        evidence_ids: list[str] = []
        for review in items:
            for weakness in review["classification"].get("competitor_weaknesses") or []:
                label = weakness.get("label") or weakness.get("category") or "unspecified"
                weakness_counts[label] = weakness_counts.get(label, 0) + 1
            if review["classification"].get("complaints") or review["classification"].get("sentiment") == "negative":
                evidence_ids.append(review["id"])
        rows.append(
            {
                **business,
                "review_count": len(items),
                "avg_rating": round(sum(rated) / len(rated), 2) if rated else None,
                "negative_share": round(neg / len(items), 3),
                "complaint_mentions": sum(len(r["classification"].get("complaints") or []) for r in items),
                "top_weaknesses": sorted(weakness_counts.items(), key=lambda x: x[1], reverse=True)[:5],
                "evidence_review_ids": evidence_ids[:12],
                "observation": (
                    f"{neg} of {len(items)} sampled reviews are negative; "
                    f"leading themes: {', '.join(k for k, _ in sorted(weakness_counts.items(), key=lambda x: x[1], reverse=True)[:3]) or 'none'}."
                ),
            }
        )
    rows.sort(key=lambda x: (x["negative_share"], x["complaint_mentions"]), reverse=True)
    return rows


def geographic_summary(
    reviews: list[dict[str, Any]],
    businesses: list[dict[str, Any]],
    location: dict[str, Any],
    radius_miles: float,
) -> dict[str, Any]:
    city_counts: dict[str, int] = {}
    travel = []
    for review in reviews:
        city_counts[review.get("city") or "unknown"] = city_counts.get(review.get("city") or "unknown", 0) + 1
        minutes = review["classification"].get("travel_minutes")
        if minutes and minutes >= 20:
            travel.append({"review_id": review["id"], "minutes": minutes, "city": review.get("city")})
    origin = location.get("origin") or {}
    points = []
    for business in businesses:
        if business.get("lat") is None or business.get("lng") is None:
            continue
        distance = None
        if origin:
            distance = round(haversine_miles(origin["lat"], origin["lng"], business["lat"], business["lng"]), 2)
        points.append(
            {
                "id": business["id"],
                "name": business["name"],
                "city": business["city"],
                "industry": business["industry"],
                "lat": business["lat"],
                "lng": business["lng"],
                "distance_miles": distance,
                "is_synthetic": business["is_synthetic"],
            }
        )
    points.sort(key=lambda p: p["distance_miles"] if p["distance_miles"] is not None else 9999)
    n = len(reviews)
    return {
        "geo_provider": location.get("geo_provider"),
        "geo_provider_note": location.get("geo_provider_note"),
        "origin": origin,
        "radius_miles": radius_miles,
        "review_count": n,
        "business_count": len(businesses),
        "cities": sorted(city_counts.items(), key=lambda x: x[1], reverse=True),
        "travel_gaps": travel[:40],
        "travel_gap_interval": rate_block(len(travel), n, "reviews mentioning 20+ minute travel"),
        "points": points[:80],
        "supply_density_per_city": [
            {
                "city": city,
                "reviews": count,
                "businesses": sum(1 for b in businesses if b.get("city") == city),
            }
            for city, count in sorted(city_counts.items(), key=lambda x: x[1], reverse=True)
        ],
    }


def prepare_market(payload: dict[str, Any]) -> dict[str, Any]:
    """Build a classified, geographically filtered market slice from a skill/CLI payload."""
    if payload.get("prepared_market"):
        return payload["prepared_market"]

    records = payload.get("reviews") or payload.get("records")
    dataset_path = payload.get("dataset_path") or payload.get("dataset")
    provider_name = payload.get("provider") or "deterministic"
    if records:
        dataset = load_classified_dataset(records=records, provider_name=provider_name)
    elif dataset_path:
        dataset = load_classified_dataset_cached(str(dataset_path), provider_name)
    else:
        dataset = load_classified_dataset_cached(str(load_default_path()), provider_name)

    location = payload.get("location") or payload.get("city") or "San Jose, CA"
    radius = float(payload.get("radius_miles") or payload.get("radius") or 15)
    industry = payload.get("industry") or "any"
    sliced = filter_slice(
        dataset,
        location=location,
        zip_code=payload.get("zip_code"),
        radius_miles=radius,
        industry=industry,
    )
    reviews = sliced["reviews"]
    businesses = sliced["businesses"]
    dup_rate = 0.0
    total = dataset.record_count + dataset.duplicate_count
    if total:
        dup_rate = dataset.duplicate_count / total
    budget = payload.get("budget")
    budget_f = float(budget) if budget not in (None, "") else None
    opportunities = score_industries(
        reviews,
        businesses,
        is_synthetic=dataset.is_synthetic,
        duplicate_rate=dup_rate,
        budget=budget_f,
        industry=sliced["industry"],
    )
    newest = None
    for review in reviews:
        ts = review.get("reviewed_at")
        if ts and (newest is None or ts > newest):
            newest = ts
    confidence = data_confidence(
        sample_size=len(reviews),
        business_count=len(businesses),
        is_synthetic=dataset.is_synthetic,
        duplicate_rate=dup_rate,
        newest=newest,
    )
    if not reviews:
        confidence["limitations"] = ["No reviews matched this market and industry selection."] + list(
            confidence.get("limitations") or []
        )
    return {
        "dataset": {
            "path": dataset.path,
            "name": dataset.name,
            "source_type": dataset.source_type,
            "is_synthetic": dataset.is_synthetic,
            "data_origin": dataset.data_origin,
            "licensing": dataset.licensing,
            "record_count": dataset.record_count,
            "duplicate_count": dataset.duplicate_count,
            "provenance_note": dataset.provenance_note,
        },
        "query": {
            "location": location,
            "radius_miles": radius,
            "industry": sliced["industry"],
            "budget": budget_f,
            "opportunities": int(payload.get("opportunities") or payload.get("top_n") or 5),
        },
        "location": sliced["location"],
        "reviews": reviews,
        "businesses": businesses,
        "opportunities": opportunities,
        "complaints": cluster_complaints(reviews),
        "requests": cluster_requests(reviews),
        "competitors": competitor_rows(reviews, businesses),
        "geography": geographic_summary(reviews, businesses, sliced["location"], radius),
        "confidence": confidence,
        "sample_size": len(reviews),
        "business_count": len(businesses),
        "is_synthetic": dataset.is_synthetic,
        "data_origin": dataset.data_origin,
        "licensing": dataset.licensing,
    }


def load_default_path() -> str:
    from app.engine.dataset import default_dataset_path

    return str(default_dataset_path())


def evidence_records(market: dict[str, Any], review_ids: list[str], limit: int = 25) -> list[dict[str, Any]]:
    wanted = set(review_ids[:limit])
    out = []
    for review in market.get("reviews") or []:
        if review["id"] not in wanted:
            continue
        out.append(
            {
                "review_id": review["id"],
                "business_name": review.get("business_name"),
                "city": review.get("city"),
                "industry": review.get("industry"),
                "rating": review.get("rating"),
                "text": review.get("text"),
                "source": review.get("source"),
                "source_url": review.get("source_url"),
                "data_origin": review.get("data_origin") or market.get("data_origin"),
                "explicit_statements": (review.get("classification") or {}).get("explicit_statements") or [],
                "inferred_conclusions": (review.get("classification") or {}).get("inferred_conclusions") or [],
            }
        )
    return out
