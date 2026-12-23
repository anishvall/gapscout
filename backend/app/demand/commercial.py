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
from app.demand.website_audit import classify_website_observation
from app.engine.errors import DatasetError
from app.engine.guardrails import parse_number
from app.engine.licensing import REAL_PUBLIC, licensing_for_origin
from app.engine.market import parse_location
from app.engine.public_supply import public_supply
from app.geo import INDUSTRIES, haversine_miles
from app.geo_live.snapshot import SnapshotMissing, load_snapshot
from app.intelligence.engine import score_slice_with_versions
from app.intelligence.scoring import data_confidence
from app.services.geo_intel import geographic_intelligence


def snapshot_aggregate_statistics_count(snapshot: dict[str, Any]) -> int:
    acs = snapshot.get("acs_household_context") or {}
    return (
        len((snapshot.get("civic_311") or {}).get("by_service_type") or [])
        + len((snapshot.get("civic_311") or {}).get("by_department") or [])
        + len((snapshot.get("building_permits") or {}).get("by_permit_type") or [])
        + sum(
            1
            for key in ("households", "workers_16_plus", "renter_occupied", "housing_units", "work_from_home")
            if acs.get(key) is not None
        )
        + int((snapshot.get("bfs_california") or {}).get("row_count") or 0)
        + int((snapshot.get("bfs_santa_clara_county") or {}).get("row_count") or 0)
    )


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
            population_source="radius_scoped_zcta_aggregation" if population else None,
        )
        scored["data_origin"] = data_origin
        scored["record_origins"] = {}
        scored["review_sample_size"] = 0
        consumer_demand_measured = (scored.get("components") or {}).get("consumer_demand") is not None
        scored["ranking_eligibility"] = "eligible" if consumer_demand_measured else "ineligible_missing_consumer_demand"
        scored["ranking_eligible"] = consumer_demand_measured
        scored["evidence_coverage"] = {
            "authorized_customer_reviews": "unavailable",
            "stated_willingness_to_pay": "unavailable",
            "verified_transactions": "unavailable",
            "civic_service_requests": "present_not_consumer_demand",
            "public_service_availability": "present_not_consumer_demand",
            "acs_household_context": "present_not_consumer_demand",
        }
        scored["insufficient_data_explanation"] = (
            None
            if consumer_demand_measured
            else (
                "Commercial opportunity ranking is withheld because authorized customer-review demand "
                "evidence is unavailable. Ease-of-entry and supply counts alone are not a commercially "
                "actionable opportunity score."
            )
        )
        scored["commercial_opportunity_score"] = scored.get("opportunity_score") if consumer_demand_measured else None
        scored["preliminary_hypothesis"] = True if not consumer_demand_measured else False
        scored["confidence_intervals"] = {
            "request_rate": {"status": "unavailable", "reason": "No authorized customer reviews in this commercial slice."},
            "travel_gap_rate": {"status": "unavailable", "reason": "No authorized customer reviews in this commercial slice."},
            "negative_rate": {"status": "unavailable", "reason": "No authorized customer reviews in this commercial slice."},
            "wtp_rate": {"status": "unavailable", "reason": "No authorized customer reviews in this commercial slice."},
        }
        opportunities.append(scored)
    opportunities.sort(
        key=lambda o: (
            bool(o.get("ranking_eligible")),
            o.get("commercial_opportunity_score") is not None,
            o.get("commercial_opportunity_score") or 0,
            o.get("competitor_count") or 0,
        ),
        reverse=True,
    )
    return opportunities


def _website_competitors(audits: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for audit in audits:
        observation = classify_website_observation(audit)
        states = [
            observation["booking_observation"],
            observation["hours_observation"],
            observation["weekend_hours_observation"],
        ]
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
                "top_weaknesses": [],
                "observation_states": states,
                "observation_state": observation["observation_state"],
                "confirmed_weakness": False,
                "evidence_review_ids": [],
                "evidence_ids": [audit.get("id")],
                "record_origins": {"real_public": 1},
                "data_origin": "real_public",
                "observation": (
                    f"Public homepage audit for {audit.get('business_name')}: "
                    f"state={observation['observation_state']}, "
                    f"booking={observation['booking_observation']}, "
                    f"hours={observation['hours_observation']}. "
                    "These are service-availability observations, not review complaints or confirmed missing capabilities."
                ),
                "website_audit": {
                    "url": audit.get("url"),
                    "robots": audit.get("robots"),
                    "http_status": audit.get("http_status"),
                    "skip_reason": audit.get("skip_reason"),
                    **observation,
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
    try:
        scoped_geo = geographic_intelligence(
            city=parsed.get("city"),
            zip_code=parsed.get("zip_code"),
            industry=industry,
            radius_miles=float(radius),
            lat=origin.get("lat"),
            lng=origin.get("lng"),
        )
    except (SnapshotMissing, FileNotFoundError, ValueError):
        scoped_geo = {
            "available": False,
            "market": {"population": None},
            "population_methodology": {
                "methodology": None,
                "exact": False,
                "uncertainty_note": "Geographic snapshot unavailable; population is unavailable.",
            },
        }
    scoped_market = scoped_geo.get("market") or {}
    methodology = scoped_geo.get("population_methodology") or {}
    # Radius queries must use the Phase 2A radius denominator or stay unavailable.
    # Citywide San Jose ACS population is never substituted into a radius search.
    population_for_score = scoped_market.get("population")
    if (scoped_geo.get("geographic_scope") or {}).get("scope_type") == "city":
        population_for_score = scoped_market.get("population")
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
    geo_intel = {
        **geo_intel,
        "population": scoped_market.get("population"),
        "providers_per_10000": scoped_market.get("businesses_per_10k_residents"),
        "population_methodology": methodology,
        "geographic_scope": scoped_geo.get("geographic_scope"),
        "citywide_population_reference": ((scoped_geo.get("citywide_reference") or {}) or {}).get("population"),
        "limitation": (
            methodology.get("uncertainty_note")
            or geo_intel.get("limitation")
            or "Radius population uses the Phase 2A ZCTA-centroid methodology or is unavailable."
        ),
    }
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
        "Commercial opportunity ranking is withheld because authorized customer-review demand evidence is unavailable. Supply and ease-of-entry observations are preliminary hypotheses only.",
        "California and Santa Clara County business-formation statistics are activity context, not San Jose consumer demand.",
    ]
    evidence_count = len(evidence)
    civic_total = int((snapshot.get("civic_311") or {}).get("row_count") or 0)
    permit_total = int((snapshot.get("building_permits") or {}).get("row_count") or 0)
    audit_total = len(snapshot.get("website_audits") or [])
    civic_samples_all = (snapshot.get("civic_311") or {}).get("sample_records") or []
    aggregate_statistics_count = snapshot_aggregate_statistics_count(snapshot)
    retained_evidence_records = len(civic_samples_all) + audit_total
    geographically_matched_evidence = len(civic_samples) + len(audits)
    commercially_eligible_evidence = sum(
        1
        for row in [*civic_samples, *audits]
        if row.get("data_origin") == "real_public" and row.get("commercial_rights") is True
    )
    coverage = {
        "total_source_records_scanned": civic_total + permit_total + audit_total,
        "aggregate_statistics_count": aggregate_statistics_count,
        "retained_evidence_records": retained_evidence_records,
        "geographically_matched_evidence": geographically_matched_evidence,
        "commercially_eligible_evidence": commercially_eligible_evidence,
    }
    ranking_eligibility = "ineligible_missing_consumer_demand"
    insufficient_data_explanation = (
        "Commercial opportunity ranking is withheld because authorized customer-review demand "
        "evidence is unavailable. Ease-of-entry and supply counts alone are not a commercially "
        "actionable opportunity score."
    )
    evidence_coverage = {
        "authorized_customer_reviews": "unavailable",
        "first_party_surveys": "unavailable",
        "civic_service_requests": "present",
        "public_service_availability": "present",
        "acs_household_context": "present",
        "verified_transactions": "unavailable",
    }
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
            **coverage,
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
        "ranking_eligibility": ranking_eligibility,
        "ranking_eligible": False,
        "evidence_coverage": evidence_coverage,
        "insufficient_data_explanation": insufficient_data_explanation,
        "data_coverage": coverage,
        "geographic_market_overview": {
            "location": parsed,
            "radius_miles": float(radius),
            "population": scoped_market.get("population"),
            "population_methodology": methodology,
            "geographic_scope": scoped_geo.get("geographic_scope"),
            "business_count": len(businesses),
            "acs_household_context": acs,
        },
        "preliminary_opportunity_hypotheses": [
            {
                "industry": o.get("industry"),
                "industry_label": o.get("industry_label"),
                "competitor_count": o.get("competitor_count"),
                "ease_of_market_entry": (o.get("components") or {}).get("ease_of_market_entry"),
                "label": "preliminary_hypothesis",
                "ranked": False,
                "note": "Supply and structural observation only. Not a commercial opportunity score.",
            }
            for o in opportunities
        ],
        "consumer_demand_analysis": {
            "status": "unavailable",
            "authorized_customer_reviews": 0,
            "review_derived_tiers": "unavailable",
            "civic_and_website_signals_are_not_consumer_demand": True,
            "note": insufficient_data_explanation,
        },
        "evidence_backed_opportunity_ranking": {
            "status": "ineligible",
            "ranking_eligibility": ranking_eligibility,
            "items": [],
            "insufficient_data_explanation": insufficient_data_explanation,
        },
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
            "data_coverage": coverage,
            "scoped_geography": scoped_geo,
        },
        "cost_usd": 0.0,
    }
