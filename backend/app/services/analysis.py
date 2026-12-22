from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session, joinedload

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
from app.intelligence.engine import DEFAULT_SCORING_VERSION, normalize_scoring_version, score_slice_with_versions
from app.intelligence.scoring import cluster_complaints, cluster_requests
from app.intelligence.scoring_v2 import data_confidence_v2
from app.models import Analysis, Business, Dataset, Review, ReviewClassification


def _review_dict(review: Review) -> dict[str, Any]:
    clf = review.classification
    classification = {
        "sentiment": clf.sentiment if clf else "neutral",
        "sentiment_score": clf.sentiment_score if clf else 0.0,
        "aspects": clf.aspects if clf else {},
        "complaints": clf.complaints if clf else [],
        "requests": clf.requests if clf else [],
        "unmet_needs": clf.unmet_needs if clf else [],
        "purchase_intent": clf.purchase_intent if clf else "unknown",
        "willingness_to_pay": clf.willingness_to_pay if clf else False,
        "travel_minutes": clf.travel_minutes if clf else None,
        "competitor_weaknesses": clf.competitor_weaknesses if clf else [],
        "explicit_statements": clf.explicit_statements if clf else [],
        "inferred_conclusions": clf.inferred_conclusions if clf else [],
    }
    return {
        "id": review.id,
        "text": review.text,
        "rating": review.rating,
        "reviewed_at": review.reviewed_at,
        "source": review.source,
        "source_url": review.source_url,
        "city": review.city,
        "zip_code": review.zip_code,
        "industry": review.industry,
        "lat": review.lat,
        "lng": review.lng,
        "is_synthetic": review.is_synthetic,
        "business_id": review.business_id,
        "business_name": review.business.name if review.business else None,
        "dataset_id": review.dataset_id,
        "expires_at": review.expires_at.isoformat() if review.expires_at else None,
        "classification": classification,
    }


def resolve_origin(city: str | None, zip_code: str | None) -> tuple[str | None, tuple[float, float] | None]:
    z = normalize_zip(zip_code)
    c = normalize_city(city) or (city_from_zip(z) if z else None) or city
    origin = None
    if z:
        origin = zip_centroid(z)
    if origin is None and c:
        origin = city_centroid(c) if c in CITIES else None
    return c, origin


def filter_reviews(
    db: Session,
    *,
    org_id: str,
    dataset_id: str | None,
    city: str | None,
    zip_code: str | None,
    radius_miles: float,
    industry: str | None,
) -> tuple[list[Review], list[Business], Dataset | None]:
    q = (
        db.query(Review)
        .options(joinedload(Review.classification), joinedload(Review.business))
        .filter(Review.org_id == org_id)
    )
    dataset = None
    if dataset_id:
        dataset = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.org_id == org_id).first()
        if dataset is None:
            return [], [], None
        q = q.filter(Review.dataset_id == dataset_id)
    industry_slug = normalize_industry(industry) if industry else "any"
    if industry_slug and industry_slug != "any":
        q = q.filter(Review.industry == industry_slug)

    reviews = q.all()
    resolved_city, origin = resolve_origin(city, zip_code)
    filtered: list[Review] = []
    for r in reviews:
        if origin and r.lat is not None and r.lng is not None:
            if haversine_miles(origin[0], origin[1], r.lat, r.lng) <= radius_miles:
                filtered.append(r)
        elif resolved_city:
            if r.city == resolved_city:
                filtered.append(r)
        else:
            filtered.append(r)

    biz_ids = {r.business_id for r in filtered}
    businesses = (
        db.query(Business).filter(Business.org_id == org_id, Business.id.in_(biz_ids)).all() if biz_ids else []
    )
    if dataset is None and filtered:
        dataset = db.query(Dataset).filter(Dataset.id == filtered[0].dataset_id, Dataset.org_id == org_id).first()
    return filtered, businesses, dataset


def run_analysis(
    db: Session,
    analysis: Analysis,
    *,
    scoring_version: str | None = None,
    population: float | None = None,
    population_source: str | None = None,
) -> Analysis:
    reviews, businesses, dataset = filter_reviews(
        db,
        org_id=analysis.org_id,
        dataset_id=analysis.dataset_id,
        city=analysis.city,
        zip_code=analysis.zip_code,
        radius_miles=analysis.radius_miles or 10.0,
        industry=analysis.industry,
    )
    review_dicts = [_review_dict(r) for r in reviews]
    biz_dicts = [
        {
            "id": b.id,
            "name": b.name,
            "industry": b.industry,
            "city": b.city,
            "zip_code": b.zip_code,
            "lat": b.lat,
            "lng": b.lng,
            "is_synthetic": b.is_synthetic,
        }
        for b in businesses
    ]
    is_synthetic = bool(dataset.is_synthetic) if dataset else any(r.is_synthetic for r in reviews)
    dup_rate = 0.0
    if dataset and (dataset.record_count + dataset.duplicate_count) > 0:
        dup_rate = dataset.duplicate_count / (dataset.record_count + dataset.duplicate_count)

    industry_slug = normalize_industry(analysis.industry) or "any"
    industries = list(INDUSTRIES.keys()) if industry_slug == "any" else [industry_slug]
    version = normalize_scoring_version(scoring_version)
    pop_source = population_source or ("analysis_request" if population else None)

    opportunities = []
    for slug in industries:
        slice_reviews = [r for r in review_dicts if r["industry"] == slug]
        slice_biz = [b for b in biz_dicts if b["industry"] == slug]
        if not slice_reviews:
            continue
        scored = score_slice_with_versions(
            industry=slug,
            reviews=slice_reviews,
            businesses=slice_biz,
            is_synthetic=is_synthetic,
            duplicate_rate=dup_rate,
            budget=analysis.budget,
            min_earnings=analysis.min_earnings,
            max_employees=analysis.max_employees,
            population=population,
            population_source=pop_source,
            scoring_version=version,
        )
        opportunities.append(scored)

    opportunities.sort(
        key=lambda o: o["opportunity_score"] if isinstance(o.get("opportunity_score"), (int, float)) else -1.0,
        reverse=True,
    )
    filtered_opps = [
        o
        for o in opportunities
        if o["filters"]["fits_budget"] and o["filters"]["fits_earnings"] and o["filters"]["fits_employees"]
    ]
    # If filters eliminate everything, keep ranked list but mark filter miss.
    ranked = filtered_opps or opportunities

    complaints = cluster_complaints(review_dicts)
    requests = cluster_requests(review_dicts)

    competitor_rows = []
    by_biz: dict[str, list[dict[str, Any]]] = {}
    for r in review_dicts:
        by_biz.setdefault(r["business_id"], []).append(r)
    for b in biz_dicts:
        rows = by_biz.get(b["id"], [])
        if not rows:
            continue
        neg = sum(1 for r in rows if r["classification"]["sentiment"] == "negative")
        complaints_n = sum(len(r["classification"]["complaints"]) for r in rows)
        avg_rating = (
            sum(r["rating"] for r in rows if r["rating"] is not None) / max(sum(1 for r in rows if r["rating"] is not None), 1)
        )
        weakness_counts: dict[str, int] = {}
        for r in rows:
            for w in r["classification"]["competitor_weaknesses"]:
                weakness_counts[w["label"]] = weakness_counts.get(w["label"], 0) + 1
        competitor_rows.append(
            {
                **b,
                "review_count": len(rows),
                "avg_rating": round(avg_rating, 2) if rows else None,
                "negative_share": round(neg / len(rows), 3),
                "complaint_mentions": complaints_n,
                "top_weaknesses": sorted(weakness_counts.items(), key=lambda x: x[1], reverse=True)[:5],
                "evidence_review_ids": [r["id"] for r in rows[:12]],
            }
        )
    competitor_rows.sort(key=lambda x: x["negative_share"], reverse=True)

    geo_points = [
        {
            "id": b["id"],
            "name": b["name"],
            "city": b["city"],
            "lat": b["lat"],
            "lng": b["lng"],
            "industry": b["industry"],
            "is_synthetic": b["is_synthetic"],
        }
        for b in biz_dicts
        if b.get("lat") is not None
    ]

    sample_size = len(review_dicts)
    from app.intelligence.scoring import data_confidence
    from app.intelligence.scoring_v2 import _as_datetime, _geo_quality

    newest = None
    dated = 0
    oldest = None
    for r in review_dicts:
        ts = _as_datetime(r.get("reviewed_at"))
        if ts:
            dated += 1
            if newest is None or ts > newest:
                newest = ts
            if oldest is None or ts < oldest:
                oldest = ts
    span_days = (newest - oldest).total_seconds() / 86400.0 if newest and oldest else None
    timestamp_coverage = (dated / sample_size) if sample_size else 0.0
    confidence_v1 = data_confidence(
        sample_size=sample_size,
        business_count=len(biz_dicts),
        is_synthetic=is_synthetic,
        duplicate_rate=dup_rate,
        newest=newest,
    )
    unavailable_metrics = []
    if population is None:
        unavailable_metrics.append("providers_per_10k")
    confidence_v2 = data_confidence_v2(
        sample_size=sample_size,
        business_count=len(biz_dicts),
        is_synthetic=is_synthetic,
        duplicate_rate=dup_rate,
        newest=newest,
        timestamp_coverage=timestamp_coverage,
        observation_span_days=span_days,
        geo_quality=_geo_quality(review_dicts),
        unavailable_metrics=unavailable_metrics,
    )
    confidence = confidence_v1 if version == "v1" else confidence_v2
    if sample_size == 0:
        confidence["limitations"] = ["No reviews matched this market and industry selection."] + confidence.get(
            "limitations", []
        )
    limitations = list(confidence.get("limitations") or [])
    if is_synthetic:
        limitations.insert(0, "SYNTHETIC DEMONSTRATION DATA is in use. Do not treat findings as real market research.")

    findings = []
    for opp in ranked[:8]:
        findings.append(
            {
                "id": f"opp-{opp['industry']}",
                "kind": "opportunity",
                "title": f"{opp['industry_label']} opportunity score {opp['opportunity_score']}",
                "summary": (
                    f"{opp['sample_size']} reviews across {opp['competitor_count']} businesses. "
                    f"Unmet demand index {opp['submetrics']['unmet_demand_index']}. "
                    f"Scoring {opp.get('scoring_version', version)}."
                ),
                "confidence": opp["confidence_score"],
                "sample_size": opp["sample_size"],
                "evidence_review_ids": opp["evidence_review_ids"],
                "evidence_type": "mixed",
                "is_synthetic": is_synthetic,
            }
        )
    for c in complaints[:6]:
        findings.append(
            {
                "id": f"complaint-{c['category']}",
                "kind": "complaint",
                "title": c["label"],
                "summary": f"{c['count']} explicit complaint mentions in the selected slice.",
                "confidence": confidence.get("score"),
                "sample_size": sample_size,
                "evidence_review_ids": c["review_ids"],
                "evidence_type": "explicit",
                "is_synthetic": is_synthetic,
            }
        )
    for req in requests[:6]:
        findings.append(
            {
                "id": f"request-{req['kind']}",
                "kind": "request",
                "title": f"Customer requests: {req['kind'].replace('_', ' ')}",
                "summary": f"{req['count']} explicit request or travel-gap signals.",
                "confidence": confidence.get("score"),
                "sample_size": sample_size,
                "evidence_review_ids": req["review_ids"],
                "evidence_type": "explicit",
                "is_synthetic": is_synthetic,
            }
        )

    analysis.record_count = sample_size
    analysis.status = "complete"
    analysis.limitations = limitations
    analysis.updated_at = datetime.now(timezone.utc)
    analysis.results = {
        "is_synthetic": is_synthetic,
        "dataset": {
            "id": dataset.id if dataset else None,
            "name": dataset.name if dataset else None,
            "source_type": dataset.source_type if dataset else None,
            "provenance_note": dataset.provenance_note if dataset else None,
            "is_synthetic": is_synthetic,
        },
        "market": {
            "city": analysis.city,
            "zip_code": analysis.zip_code,
            "radius_miles": analysis.radius_miles,
            "industry": analysis.industry,
            "population": population,
            "population_status": "supplied" if population else "unavailable",
        },
        "sample_size": sample_size,
        "business_count": len(biz_dicts),
        "scoring_version": version,
        "default_scoring_version": DEFAULT_SCORING_VERSION,
        "confidence": confidence,
        "confidence_v1": confidence_v1,
        "confidence_v2": confidence_v2,
        "limitations": limitations,
        "opportunities": ranked,
        "all_opportunities": opportunities,
        "complaints": complaints,
        "requests": requests,
        "competitors": competitor_rows,
        "geo_points": geo_points,
        "findings": findings,
        "filters_applied": {
            "budget": analysis.budget,
            "min_earnings": analysis.min_earnings,
            "max_employees": analysis.max_employees,
            "matched_after_filters": len(filtered_opps),
        },
        "disclaimer": (
            "SYNTHETIC DEMONSTRATION DATA"
            if is_synthetic
            else "Imported authorized dataset"
        ),
        "implementation_status": {
            "analysis_pipeline": "Fully implemented and tested",
            "nlp_provider": "Fully implemented and tested",
            "opportunity_score": "Fully implemented and tested",
            "scoring_v1": "Preserved for comparison",
            "scoring_v2": "Fully implemented and tested",
            "profitability_estimates": "Simulated functionality",
            "dataset": "Synthetic data" if is_synthetic else "Fully implemented and tested",
            "geographic_intelligence": "Real public data",
        },
        "review_data_origin": "synthetic_demo" if is_synthetic else "authorized_import",
        "geographic_intelligence": _geographic_block(analysis),
    }
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    return analysis


def _geographic_block(analysis: Analysis) -> dict[str, Any]:
    from app.services.geo_intel import market_intelligence_for_analysis

    block = market_intelligence_for_analysis(analysis.city, analysis.zip_code, analysis.industry)
    from app.engine.public_supply import public_supply
    _, origin = resolve_origin(analysis.city, analysis.zip_code)
    block["context_scope"] = "city"
    if origin:
        block["radius_supply"] = public_supply(
            {"lat": origin[0], "lng": origin[1]}, analysis.radius_miles or 10.0,
            normalize_industry(analysis.industry) if analysis.industry else "any",
        )
    block["attached_without_blending_reviews"] = True
    return block


def evidence_for_reviews(db: Session, org_id: str, review_ids: list[str]) -> list[dict[str, Any]]:
    if not review_ids:
        return []
    rows = (
        db.query(Review)
        .options(joinedload(Review.classification), joinedload(Review.business), joinedload(Review.dataset))
        .filter(Review.org_id == org_id, Review.id.in_(review_ids))
        .all()
    )
    out = []
    for r in rows:
        d = _review_dict(r)
        d["provenance"] = {
            "dataset_id": r.dataset_id,
            "dataset_name": r.dataset.name if r.dataset else None,
            "source": r.source,
            "source_url": r.source_url,
            "is_synthetic": r.is_synthetic,
            "expires_at": r.expires_at.isoformat() if r.expires_at else None,
            "license_note": r.dataset.license_note if r.dataset else None,
            "provenance_note": r.dataset.provenance_note if r.dataset else None,
        }
        d["explicit_statements"] = d["classification"]["explicit_statements"]
        d["inferred_conclusions"] = d["classification"]["inferred_conclusions"]
        out.append(d)
    return out
