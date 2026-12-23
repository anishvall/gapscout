"""Commercial-mode market preparation from the real-public San Jose snapshot.

Review-derived Scoring v2 components stay unavailable when no authorized
customer reviews are present. Civic and website signals are reported as their
own evidence classes.
"""

from __future__ import annotations

from collections import Counter
from typing import Any

from app.demand.intake import classify_public_signal
from app.demand.snapshot import load_real_demand_snapshot
from app.engine.errors import DatasetError
from app.engine.guardrails import parse_number
from app.engine.licensing import REAL_PUBLIC, licensing_for_origin
from app.engine.market import parse_location
from app.engine.public_supply import public_supply
from app.geo import INDUSTRIES, haversine_miles
from app.geo_live.snapshot import SnapshotMissing, load_snapshot
from app.intelligence.engine import score_slice_with_versions
from app.intelligence.scoring import data_confidence


def _in_radius(lat: Any, lng: Any, origin: dict[str, float], radius: float) -> bool:
    try:
        return haversine_miles(origin["lat"], origin["lng"], float(lat), float(lng)) <= radius
    except (TypeError, ValueError):
        return False


def _overture_businesses(origin: dict[str, float], radius: float, industry: str) -> list[dict[str, Any]]:
    try:
        snapshot = load_snapshot()
    except (SnapshotMissing, FileNotFoundError):
        return []
    out = []
    seen = set()
    for row in snapshot["competitors"]:
        if industry not in ("any", None, row.get("industry")):
            continue
        if not _in_radius(row.get("lat"), row.get("lng"), origin, radius):
            continue
        key = row.get("overture_id")
        if key and key in seen:
            continue
        if key:
            seen.add(key)
        out.append(
            {
                "id": key or row.get("name"),
                "name": row.get("name"),
                "industry": row.get("industry"),
                "city": row.get("city"),
                "zip_code": row.get("zip_code"),
                "lat": row.get("lat"),
                "lng": row.get("lng"),
                "is_synthetic": False,
                "data_origin": "real_public",
                "relationship": row.get("relationship"),
                "source": "overture_places",
            }
        )
    return out


def _score_public_industries(
    *,
    businesses: list[dict[str, Any]],
    industry: str,
    budget: float | None,
    population: float | None,
    data_origin: str,
) -> list[dict[str, Any]]:
    slugs = list(INDUSTRIES.keys()) if industry == "any" else [industry]
    opportunities = []
    for slug in slugs:
        slice_biz = [b for b in businesses if b.get("industry") == slug]
        scored = score_slice_with_versions(
            scoring_version="v2",
            industry=slug,
            reviews=[],
            businesses=slice_biz,
            is_synthetic=False,
            duplicate_rate=0.0,
            budget=budget,
            population=population,
            population_source="acs_2020_2024_san_jose_place" if population else None,
        )
        scored["data_origin"] = data_origin
        scored["record_origins"] = {}
        scored["review_sample_size"] = 0
        scored["confidence_intervals"] = {
            "request_rate": {"status": "unavailable", "reason": "No authorized customer reviews in this commercial slice."},
            "travel_gap_rate": {"status": "unavailable", "reason": "No authorized customer reviews in this commercial slice."},
            "negative_rate": {"status": "unavailable", "reason": "No authorized customer reviews in this commercial slice."},
            "wtp_rate": {"status": "unavailable", "reason": "No authorized customer reviews in this commercial slice."},
        }
        opportunities.append(scored)
    opportunities.sort(key=lambda o: (o.get("opportunity_score") is not None, o.get("opportunity_score") or 0), reverse=True)
    return opportunities


def _website_competitors(audits: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for audit in audits:
        gaps = []
        observed = bool(audit.get("reachable")) and not audit.get("skip_reason")
        if observed:
            if (audit.get("online_booking") or {}).get("status") == "unavailable":
                gaps.append("online_booking_unavailable")
            hours = audit.get("opening_hours") or {}
            if hours.get("status") == "unavailable":
                gaps.append("published_opening_hours_unavailable")
            elif hours.get("weekend_mentioned") is False:
                gaps.append("weekend_hours_not_published")
        elif not audit.get("reachable"):
            gaps.append("homepage_unreachable_or_skipped")
        rows.append(
            {
                "id": audit.get("id"),
                "name": audit.get("business_name"),
                "city": audit.get("city"),
                "industry": audit.get("industry"),
                "review_count": 0,
                "avg_rating": None,
                "negative_share": None,
                "complaint_mentions": 0,
                "top_weaknesses": [(gap, 1) for gap in gaps[:3]],
                "evidence_review_ids": [],
                "evidence_ids": [audit.get("id")],
                "record_origins": {"real_public": 1},
                "data_origin": "real_public",
                "observation": (
                    f"Public homepage audit for {audit.get('business_name')}: "
                    f"reachable={audit.get('reachable')}, "
                    f"booking={(audit.get('online_booking') or {}).get('status')}, "
                    f"hours={(audit.get('opening_hours') or {}).get('status')}. "
                    "These are service-availability observations, not review complaints."
                ),
                "website_audit": {
                    "url": audit.get("url"),
                    "robots": audit.get("robots"),
                    "http_status": audit.get("http_status"),
                    "skip_reason": audit.get("skip_reason"),
                },
            }
        )
    return rows


def prepare_real_public_market(payload: dict[str, Any]) -> dict[str, Any]:
    snapshot = load_real_demand_snapshot(payload.get("dataset_path") or payload.get("dataset"))
    dataset_meta = snapshot.get("dataset") or {}
    location = payload.get("location") if payload.get("location") is not None else payload.get("city")
    if location is None:
        location = "San Jose, CA"
    parsed = parse_location(location, payload.get("zip_code"))
    if parsed.get("city") != "San Jose":
        raise DatasetError(
            "real_demand_location_mismatch",
            "The committed real-public demand snapshot covers San Jose, CA only.",
            details={"location": location, "resolved_city": parsed.get("city"), "snapshot_city": "San Jose"},
        )
    radius = parse_number(
        payload.get("radius_miles") if payload.get("radius_miles") is not None else payload.get("radius"),
        name="radius_miles",
        default=15.0,
    )
    industry = payload.get("industry") if payload.get("industry") is not None else "any"
    if industry not in INDUSTRIES and industry != "any":
        industry = "any"
    budget = parse_number(payload.get("budget"), name="budget", default=None)
    opportunities_n = parse_number(
        payload.get("opportunities") if payload.get("opportunities") is not None else payload.get("top_n"),
        name="opportunities",
        default=5,
        as_int=True,
    )
    origin = parsed["origin"]
    civic_samples = [
        row
        for row in (snapshot.get("civic_311") or {}).get("sample_records") or []
        if _in_radius(row.get("lat"), row.get("lng"), origin, float(radius))
    ]
    audits = [
        row
        for row in snapshot.get("website_audits") or []
        if (industry in ("any", None) or row.get("industry") == industry)
        and (row.get("lat") is None or _in_radius(row.get("lat"), row.get("lng"), origin, float(radius)))
    ]
    businesses = _overture_businesses(origin, float(radius), industry)
    acs = snapshot.get("acs_household_context") or {}
    # Use committed live-geo ACS population for San Jose when the query city is San Jose.
    sj_population = None
    try:
        geo = load_snapshot()
        for market in geo.get("markets") or []:
            if market.get("city") == "San Jose":
                sj_population = market.get("population")
                break
    except (SnapshotMissing, FileNotFoundError):
        sj_population = None
    population_for_score = sj_population if parsed.get("city") == "San Jose" else None
    opportunities = _score_public_industries(
        businesses=businesses,
        industry=industry,
        budget=budget,
        population=population_for_score,
        data_origin=REAL_PUBLIC,
    )
    evidence = []
    for row in civic_samples:
        labeled = classify_public_signal(row)
        evidence.append({**row, **labeled, "text": row.get("text")})
    for row in audits:
        labeled = classify_public_signal(row)
        evidence.append(
            {
                **labeled,
                "id": row.get("id"),
                "business_name": row.get("business_name"),
                "source": row.get("source"),
                "source_url": row.get("source_url") or row.get("url"),
                "text": (
                    f"Public website availability audit for {row.get('business_name')}: "
                    f"HTTP {row.get('http_status')}, booking={(row.get('online_booking') or {}).get('status')}, "
                    f"hours={(row.get('opening_hours') or {}).get('status')}."
                ),
                "city": row.get("city"),
                "industry": row.get("industry"),
            }
        )
    geo_intel = public_supply(origin, float(radius), industry)
    licensing = licensing_for_origin(REAL_PUBLIC)
    licensing = {
        **licensing,
        "license": dataset_meta.get("license") or licensing.get("license"),
        "attribution": dataset_meta.get("attribution") or licensing.get("attribution"),
        "commercial_use": "allowed_with_attribution",
    }
    warnings = [
        "Commercial research used the San Jose real-public demand snapshot. Synthetic demonstration reviews were not loaded.",
        "No authorized customer reviews were present. Scoring v2 review-derived demand, willingness-to-pay, dissatisfaction, and growth metrics are unavailable.",
        "311 records are civic service requests, not customer reviews.",
        "Website audits record published homepage attributes after robots.txt checks. Missing fields are unavailable.",
        "Santa Clara County food-inspection data was evaluated and not ingested because the dataset license is unspecified.",
        f"ACS households in San Jose: {acs.get('households')}. This is demand context, not a review sample.",
    ]
    limitations = [
        "Zero synthetic consumer records were used.",
        "Customer-review evidence tiers remain unavailable until an authorized review export or first-party survey is supplied.",
        "Quote, commitment, and transaction tiers remain unavailable.",
        "Opportunity ranking in this commercial slice uses measured Scoring v2 components that do not require reviews, plus public supply counts. Review-derived demand is not imputed.",
        "California and Santa Clara County business-formation statistics are activity context, not San Jose consumer demand.",
    ]
    evidence_count = len(evidence)
    confidence = data_confidence(
        sample_size=0,
        business_count=len(businesses),
        is_synthetic=False,
        duplicate_rate=0.0,
        newest=None,
    )
    confidence["limitations"] = limitations + warnings
    confidence["data_origin"] = REAL_PUBLIC
    confidence["review_sample_size"] = 0
    confidence["real_public_evidence_count"] = evidence_count
    city_counts = Counter(b.get("city") or "unknown" for b in businesses)
    return {
        "dataset": {
            "path": str(payload.get("dataset_path") or payload.get("dataset") or dataset_meta.get("path") or ""),
            "name": dataset_meta.get("name"),
            "source_type": "real_public",
            "is_synthetic": False,
            "data_origin": REAL_PUBLIC,
            "licensing": licensing,
            "record_count": evidence_count,
            "duplicate_count": 0,
            "provenance_note": dataset_meta.get("attribution"),
            "origin_counts": {"real_public": evidence_count},
            "dataset_kind": "real_demand_snapshot",
            "retrieved_at": dataset_meta.get("retrieved_at"),
            "commercial_rights": True,
        },
        "query": {
            "location": location,
            "radius_miles": float(radius),
            "industry": industry,
            "budget": budget,
            "opportunities": int(opportunities_n),
            "allow_synthetic": bool(payload.get("allow_synthetic")),
            "allow_unknown": bool(payload.get("allow_unknown")),
            "allow_unverified_public": bool(payload.get("allow_unverified_public")),
        },
        "location": parsed,
        "reviews": [],
        "businesses": businesses,
        "opportunities": opportunities,
        "complaints": [],
        "requests": [],
        "competitors": _website_competitors(audits),
        "geographic_intelligence": geo_intel,
        "geography": {
            "geo_provider": parsed.get("geo_provider"),
            "geo_provider_note": parsed.get("geo_provider_note"),
            "origin": origin,
            "radius_miles": float(radius),
            "review_count": 0,
            "business_count": len(businesses),
            "cities": sorted(city_counts.items(), key=lambda x: x[1], reverse=True),
            "travel_gaps": [],
            "travel_gap_interval": {"status": "unavailable", "reason": "No authorized customer reviews."},
            "points": [
                {
                    "id": b["id"],
                    "name": b["name"],
                    "city": b["city"],
                    "industry": b["industry"],
                    "lat": b["lat"],
                    "lng": b["lng"],
                    "is_synthetic": False,
                    "data_origin": "real_public",
                }
                for b in businesses[:80]
            ],
            "geo_exclusions": {"missing_coordinates": 0, "insufficient_precision": 0, "outside_radius": 0, "total": 0},
            "supply_density_per_city": [
                {"city": city, "reviews": 0, "businesses": count} for city, count in city_counts.most_common()
            ],
        },
        "confidence": confidence,
        "sample_size": 0,
        "review_sample_size": 0,
        "real_public_evidence_count": evidence_count,
        "synthetic_records": 0,
        "business_count": len(businesses),
        "is_synthetic": False,
        "data_origin": REAL_PUBLIC,
        "retained_data_origin": REAL_PUBLIC,
        "pre_filter_data_origin": REAL_PUBLIC,
        "licensing": licensing,
        "origin_counts": {"real_public": evidence_count, "synthetic_demo": 0},
        "retained_origin_counts": {"real_public": evidence_count},
        "excluded_synthetic": 0,
        "excluded_synthetic_commercial": 0,
        "excluded_unknown_commercial": 0,
        "excluded_missing_commercial_rights": 0,
        "geo_exclusions": {"missing_coordinates": 0, "insufficient_precision": 0, "outside_radius": 0, "total": 0},
        "warnings": warnings,
        "allow_synthetic": bool(payload.get("allow_synthetic")),
        "allow_unknown": bool(payload.get("allow_unknown")),
        "allow_unverified_public": bool(payload.get("allow_unverified_public")),
        "real_demand": {
            "snapshot_id": dataset_meta.get("snapshot_id"),
            "retrieved_at": dataset_meta.get("retrieved_at"),
            "civic_311": snapshot.get("civic_311"),
            "building_permits": snapshot.get("building_permits"),
            "acs_household_context": acs,
            "bfs_california": snapshot.get("bfs_california"),
            "bfs_santa_clara_county": snapshot.get("bfs_santa_clara_county"),
            "website_audit_summary": snapshot.get("website_audit_summary"),
            "evidence": evidence,
            "sources": snapshot.get("sources") or [],
            "limitations": limitations,
        },
        "cost_usd": 0.0,
    }
