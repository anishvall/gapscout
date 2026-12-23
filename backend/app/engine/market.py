"""Market slicing on top of the existing Bay Area catalog and scoring engine.

Geographic filtering reuses `app.geo` haversine and city/ZIP centroids.
Research uses the versioned scoring engine and keeps public supply separate.
"""

from __future__ import annotations

from collections import Counter
from typing import Any

from app.engine.dataset import ClassifiedDataset, load_classified_dataset, load_classified_dataset_cached
from app.engine.errors import DatasetError, LocationError
from app.engine.guardrails import parse_number
from app.engine.licensing import (
    MIXED,
    SYNTHETIC_DEMO,
    UNKNOWN,
    classify_dataset_origin,
    commercial_eligibility,
    licensing_for_origin,
    provenance_warnings,
)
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
from app.intelligence.scoring import cluster_complaints, cluster_requests, data_confidence
from app.intelligence.engine import score_slice_with_versions
from app.engine.public_supply import public_supply
from app.services.analysis import resolve_origin


def parse_location(location: str | None, zip_code: str | None = None) -> dict[str, Any]:
    raw = (location or "").strip()
    explicit_zip = normalize_zip(zip_code) if zip_code not in (None, "") else None
    raw_zip = normalize_zip(raw) if raw and raw.replace("-", "").isdigit() else None
    z = explicit_zip if explicit_zip is not None else raw_zip
    city_part = raw
    if "," in raw:
        city_part = raw.split(",", 1)[0].strip()
    if z is not None and city_from_zip(z) is None:
        raise LocationError(
            "unsupported_zip",
            f"ZIP code {z} is not in the current catalog.",
            details={"location": location, "zip_code": z, "catalog_cities": list(CITIES)},
        )
    city = normalize_city(city_part) or (city_from_zip(z) if z else None)
    if city_part and city is None and z is None:
        raise LocationError(
            "unknown_location",
            f"Could not resolve location {location!r} against the current catalog.",
            details={"location": location, "zip_code": zip_code, "catalog_cities": list(CITIES)},
        )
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
    if origin is None:
        raise LocationError(
            "unresolved_location",
            f"Geographic resolution failed for {location!r}; refusing to include unrelated records.",
            details={"location": location, "zip_code": z, "city": city},
        )
    return {
        "raw": raw or zip_code,
        "city": resolved_city or city,
        "zip_code": z,
        "origin": {"lat": origin[0], "lng": origin[1]},
        "geo_provider": "catalog_haversine",
        "geo_provider_note": (
            "Uses the existing Bay Area city/ZIP catalog and haversine distance. "
            "Cached public supply is separate from review evidence."
        ),
    }


def _coordinate_status(review: dict[str, Any]) -> str | None:
    lat, lng = review.get("lat"), review.get("lng")
    if lat is None or lng is None:
        return "missing_coordinates"
    try:
        lat_f = float(lat)
        lng_f = float(lng)
    except (TypeError, ValueError):
        return "insufficient_precision"
    if not (-90.0 <= lat_f <= 90.0 and -180.0 <= lng_f <= 180.0):
        return "insufficient_precision"
    return None


def _in_radius(review: dict[str, Any], origin: dict[str, float], radius_miles: float) -> tuple[bool, str | None]:
    reason = _coordinate_status(review)
    if reason:
        return False, reason
    distance = haversine_miles(origin["lat"], origin["lng"], float(review["lat"]), float(review["lng"]))
    if distance <= radius_miles:
        return True, None
    return False, "outside_radius"


def filter_slice(
    dataset: ClassifiedDataset,
    *,
    location: str | None,
    zip_code: str | None,
    radius_miles: float,
    industry: str | None,
    allow_synthetic: bool = False,
    allow_unknown: bool = False,
    allow_unverified_public: bool = False,
) -> dict[str, Any]:
    parsed = parse_location(location, zip_code)
    industry_slug = normalize_industry(industry) if industry else "any"
    if industry and industry_slug is None:
        industry_slug = "any"
    reviews = []
    geo_exclusions = Counter()
    excluded_synthetic = 0
    excluded_unknown_commercial = 0
    excluded_missing_commercial_rights = 0
    pre_filter_origin = dataset.data_origin
    for review in dataset.reviews:
        eligible, reason = commercial_eligibility(
            review,
            allow_synthetic=allow_synthetic,
            allow_unknown=allow_unknown,
            allow_unverified_public=allow_unverified_public,
        )
        if not eligible:
            if reason == "excluded_synthetic_commercial":
                excluded_synthetic += 1
            elif reason == "excluded_unknown_commercial":
                excluded_unknown_commercial += 1
            elif reason == "excluded_missing_commercial_rights":
                excluded_missing_commercial_rights += 1
            continue
        if industry_slug and industry_slug != "any" and review["industry"] != industry_slug:
            continue
        inside, geo_reason = _in_radius(review, parsed["origin"], radius_miles)
        if not inside:
            geo_exclusions[geo_reason or "unresolved_geography"] += 1
            continue
        reviews.append(review)
    excluded_commercial = excluded_synthetic + excluded_unknown_commercial + excluded_missing_commercial_rights
    if not reviews and excluded_commercial:
        raise DatasetError(
            "no_commercial_records",
            "No commercially eligible records remain after applying provenance and licensing filters.",
            details={
                "excluded_synthetic_commercial": excluded_synthetic,
                "excluded_unknown_commercial": excluded_unknown_commercial,
                "excluded_missing_commercial_rights": excluded_missing_commercial_rights,
                "allow_synthetic": allow_synthetic,
                "allow_unknown": allow_unknown,
                "hint": "Pass --allow-synthetic and/or --allow-unknown for demo/test runs.",
            },
        )
    biz_ids = {r["business_id"] for r in reviews}
    businesses = [b for b in dataset.businesses if b["id"] in biz_ids]
    slice_origin = classify_dataset_origin([r.get("data_origin") or UNKNOWN for r in reviews]) if reviews else dataset.data_origin
    return {
        "location": parsed,
        "industry": industry_slug or "any",
        "radius_miles": radius_miles,
        "reviews": reviews,
        "businesses": businesses,
        "excluded_synthetic": excluded_synthetic,
        "excluded_synthetic_commercial": excluded_synthetic,
        "excluded_unknown_commercial": excluded_unknown_commercial,
        "excluded_missing_commercial_rights": excluded_missing_commercial_rights,
        "geo_exclusions": {
            "missing_coordinates": int(geo_exclusions.get("missing_coordinates", 0)),
            "insufficient_precision": int(geo_exclusions.get("insufficient_precision", 0)),
            "outside_radius": int(geo_exclusions.get("outside_radius", 0)),
            "total": int(sum(geo_exclusions.values())),
        },
        "slice_origin": slice_origin,
        "pre_filter_origin": pre_filter_origin,
        "retained_origin_counts": dict(Counter(r.get("data_origin") or UNKNOWN for r in reviews)),
        "allow_synthetic": allow_synthetic,
        "allow_unknown": allow_unknown,
        "allow_unverified_public": allow_unverified_public,
    }


def score_industries(
    reviews: list[dict[str, Any]],
    businesses: list[dict[str, Any]],
    *,
    is_synthetic: bool,
    duplicate_rate: float,
    budget: float | None,
    industry: str,
    data_origin: str,
) -> list[dict[str, Any]]:
    slugs = list(INDUSTRIES.keys()) if industry == "any" else [industry]
    opportunities = []
    for slug in slugs:
        slice_reviews = [r for r in reviews if r["industry"] == slug]
        slice_biz = [b for b in businesses if b["industry"] == slug]
        if not slice_reviews:
            continue
        scored = score_slice_with_versions(
            scoring_version="v2",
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
        scored["data_origin"] = data_origin
        scored["record_origins"] = dict(Counter(r.get("data_origin") or UNKNOWN for r in slice_reviews))
        scored["confidence_score"] = _cap_confidence(scored["confidence_score"], data_origin)
        opportunities.append(scored)
    opportunities.sort(key=lambda o: o["opportunity_score"], reverse=True)
    return opportunities


def _cap_confidence(score: float, data_origin: str) -> float:
    if data_origin == MIXED:
        return round(min(score * 0.85, 70.0), 1)
    if data_origin == UNKNOWN:
        return round(min(score * 0.60, 50.0), 1)
    return score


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
        weakness_labels = [k for k, _ in sorted(weakness_counts.items(), key=lambda x: x[1], reverse=True)[:3]]
        rows.append(
            {
                **business,
                "review_count": len(items),
                "avg_rating": round(sum(rated) / len(rated), 2) if rated else None,
                "negative_share": round(neg / len(items), 3),
                "complaint_mentions": sum(len(r["classification"].get("complaints") or []) for r in items),
                "top_weaknesses": sorted(weakness_counts.items(), key=lambda x: x[1], reverse=True)[:5],
                "evidence_review_ids": evidence_ids[:12],
                "record_origins": dict(Counter(r.get("data_origin") or UNKNOWN for r in items)),
                "observation": (
                    f"{neg} of {len(items)} sampled reviews are negative; "
                    f"leading themes: {', '.join(weakness_labels) if weakness_labels else 'none'}."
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
    geo_exclusions: dict[str, Any] | None = None,
) -> dict[str, Any]:
    city_counts: dict[str, int] = {}
    travel = []
    for review in reviews:
        city_counts[review.get("city") or "unknown"] = city_counts.get(review.get("city") or "unknown", 0) + 1
        minutes = review["classification"].get("travel_minutes")
        if minutes is not None and minutes >= 20:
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
                "data_origin": business.get("data_origin"),
            }
        )
    points.sort(key=lambda p: p["distance_miles"] if p["distance_miles"] is not None else 9999)
    n = len(reviews)
    exclusions = geo_exclusions or {
        "missing_coordinates": 0,
        "insufficient_precision": 0,
        "outside_radius": 0,
        "total": 0,
    }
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
        "geo_exclusions": exclusions,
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

    records = payload.get("reviews") if payload.get("reviews") is not None else payload.get("records")
    dataset_path = payload.get("dataset_path") if payload.get("dataset_path") is not None else payload.get("dataset")
    provider_name = payload.get("provider") if payload.get("provider") is not None else "deterministic"
    allow_synthetic = bool(payload.get("allow_synthetic"))
    if not records:
        from app.demand.snapshot import is_real_demand_dataset, real_demand_snapshot_path, snapshot_available

        if dataset_path and is_real_demand_dataset(dataset_path):
            from app.demand.commercial import prepare_real_public_market

            return prepare_real_public_market(payload)
        if dataset_path is None and not allow_synthetic and snapshot_available():
            from app.demand.commercial import prepare_real_public_market

            location = payload.get("location") if payload.get("location") is not None else payload.get("city")
            try:
                resolved = parse_location(location or "San Jose, CA", payload.get("zip_code"))
            except Exception:
                resolved = {}
            if resolved.get("city") == "San Jose":
                payload = {**payload, "dataset_path": str(real_demand_snapshot_path())}
                return prepare_real_public_market(payload)
    if records:
        dataset = load_classified_dataset(records=records, provider_name=provider_name)
    elif dataset_path:
        dataset = load_classified_dataset_cached(str(dataset_path), provider_name)
    else:
        dataset = load_classified_dataset_cached(str(load_default_path()), provider_name)

    location = payload.get("location") if payload.get("location") is not None else payload.get("city")
    if location is None:
        location = "San Jose, CA"
    radius = parse_number(
        payload.get("radius_miles") if payload.get("radius_miles") is not None else payload.get("radius"),
        name="radius_miles",
        default=15.0,
    )
    industry = payload.get("industry") if payload.get("industry") is not None else "any"
    allow_synthetic = bool(payload.get("allow_synthetic"))
    allow_unknown = bool(payload.get("allow_unknown"))
    allow_unverified_public = bool(payload.get("allow_unverified_public"))
    sliced = filter_slice(
        dataset,
        location=location,
        zip_code=payload.get("zip_code"),
        radius_miles=float(radius),
        industry=industry,
        allow_synthetic=allow_synthetic,
        allow_unknown=allow_unknown,
        allow_unverified_public=allow_unverified_public,
    )
    reviews = sliced["reviews"]
    businesses = sliced["businesses"]
    dup_rate = 0.0
    total = dataset.record_count + dataset.duplicate_count
    if total:
        dup_rate = dataset.duplicate_count / total
    budget = parse_number(payload.get("budget"), name="budget", default=None)
    slice_origin = sliced["slice_origin"]
    licensing = licensing_for_origin(slice_origin)
    is_synthetic_slice = slice_origin == SYNTHETIC_DEMO
    opportunities = score_industries(
        reviews,
        businesses,
        is_synthetic=is_synthetic_slice,
        duplicate_rate=dup_rate,
        budget=budget,
        industry=sliced["industry"],
        data_origin=slice_origin,
    )
    newest = None
    for review in reviews:
        ts = review.get("reviewed_at")
        if ts is not None and (newest is None or ts > newest):
            newest = ts
    confidence = data_confidence(
        sample_size=len(reviews),
        business_count=len(businesses),
        is_synthetic=is_synthetic_slice,
        duplicate_rate=dup_rate,
        newest=newest,
    )
    label_origin = slice_origin
    if sliced["pre_filter_origin"] == MIXED:
        label_origin = MIXED
    confidence["score"] = _cap_confidence(confidence["score"], label_origin if label_origin in {MIXED, UNKNOWN} else slice_origin)
    warnings = provenance_warnings(
        slice_origin,
        excluded_synthetic=sliced["excluded_synthetic"],
        excluded_unknown=sliced["excluded_unknown_commercial"],
        excluded_missing_rights=sliced["excluded_missing_commercial_rights"],
        allow_synthetic=allow_synthetic,
        allow_unknown=allow_unknown,
        allow_unverified_public=allow_unverified_public,
        pre_filter_origin=sliced["pre_filter_origin"],
    )
    warnings.append(
        "Commercial eligibility retained "
        f"{len(reviews)} records and excluded "
        f"{sliced['excluded_synthetic']} synthetic, "
        f"{sliced['excluded_unknown_commercial']} unknown-origin, and "
        f"{sliced['excluded_missing_commercial_rights']} records lacking commercial rights."
    )
    geo_exclusions = sliced["geo_exclusions"]
    if geo_exclusions["missing_coordinates"] or geo_exclusions["insufficient_precision"]:
        warnings.append(
            "Records missing coordinates or geographic precision were excluded: "
            f"{geo_exclusions['missing_coordinates']} missing coordinates, "
            f"{geo_exclusions['insufficient_precision']} insufficient precision."
        )
    limitations = list(confidence.get("limitations") or [])
    limitations.extend(warnings)
    if not reviews:
        limitations = ["No reviews matched this market and industry selection."] + limitations
    confidence["limitations"] = limitations
    confidence["data_origin"] = slice_origin
    opportunities_n = parse_number(payload.get("opportunities") if payload.get("opportunities") is not None else payload.get("top_n"), name="opportunities", default=5, as_int=True)
    origin_counts = dict(Counter(r.get("data_origin") or UNKNOWN for r in reviews))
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
            "origin_counts": dataset.origin_counts,
        },
        "query": {
            "location": location,
            "radius_miles": float(radius),
            "industry": sliced["industry"],
            "budget": budget,
            "opportunities": int(opportunities_n),
            "allow_synthetic": allow_synthetic,
            "allow_unknown": allow_unknown,
            "allow_unverified_public": allow_unverified_public,
        },
        "location": sliced["location"],
        "reviews": reviews,
        "businesses": businesses,
        "opportunities": opportunities,
        "complaints": cluster_complaints(reviews),
        "requests": cluster_requests(reviews),
        "competitors": competitor_rows(reviews, businesses),
        "geographic_intelligence": public_supply(sliced["location"]["origin"], float(radius), sliced["industry"]),
        "geography": geographic_summary(
            reviews, businesses, sliced["location"], float(radius), geo_exclusions
        ),
        "confidence": confidence,
        "sample_size": len(reviews),
        "business_count": len(businesses),
        "is_synthetic": is_synthetic_slice,
        "data_origin": label_origin,
        "retained_data_origin": slice_origin,
        "pre_filter_data_origin": sliced["pre_filter_origin"],
        "licensing": licensing_for_origin(label_origin),
        "origin_counts": origin_counts,
        "retained_origin_counts": sliced["retained_origin_counts"],
        "excluded_synthetic": sliced["excluded_synthetic"],
        "excluded_synthetic_commercial": sliced["excluded_synthetic_commercial"],
        "excluded_unknown_commercial": sliced["excluded_unknown_commercial"],
        "excluded_missing_commercial_rights": sliced["excluded_missing_commercial_rights"],
        "geo_exclusions": geo_exclusions,
        "warnings": warnings,
        "allow_synthetic": allow_synthetic,
        "allow_unknown": allow_unknown,
        "allow_unverified_public": allow_unverified_public,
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
                "data_origin": review.get("data_origin") if review.get("data_origin") is not None else market.get("data_origin"),
                "explicit_statements": (review.get("classification") or {}).get("explicit_statements") or [],
                "inferred_conclusions": (review.get("classification") or {}).get("inferred_conclusions") or [],
            }
        )
    return out
