"""Query helpers for real public geographic intelligence.

These functions never read review tables. Review analysis may attach the
returned payload under ``geographic_intelligence`` without mixing origins.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.geo import CITIES, INDUSTRIES, city_from_zip, normalize_city, normalize_industry, normalize_zip
from app.geo_live.licenses import DATA_ORIGIN_REAL_PUBLIC, attribution_footer
from app.geo_live.quality import quality_summary
from app.geo_live.relevance import mapping_tables_payload, relationship_breakdown
from app.geo_live.scope import (
    filter_competitors_for_scope,
    population_for_scope,
    resolve_geographic_scope,
    scoped_density,
)
from app.geo_live.snapshot import SnapshotMissing, load_snapshot
from app.models import GeoBoundary, GeoCompetitor, GeoIndustryStat, GeoMarket, GeoSnapshot, new_id


def _origin_guard(row: dict[str, Any]) -> dict[str, Any]:
    if row.get("data_origin") != DATA_ORIGIN_REAL_PUBLIC:
        raise ValueError("Refusing to serve a geographic record that is not real_public")
    if row.get("is_synthetic"):
        raise ValueError("Refusing to serve a synthetic record as real geographic intelligence")
    return row


def geographic_status() -> dict[str, Any]:
    try:
        snap = load_snapshot()
    except SnapshotMissing as exc:
        return {
            "available": False,
            "data_origin": DATA_ORIGIN_REAL_PUBLIC,
            "reason": str(exc),
        }
    manifest = snap["manifest"]
    return {
        "available": True,
        "data_origin": DATA_ORIGIN_REAL_PUBLIC,
        "snapshot_id": manifest.get("snapshot_id"),
        "retrieved_at": manifest.get("retrieved_at"),
        "record_counts": manifest.get("record_counts"),
        "sources": manifest.get("sources"),
        "limitations": manifest.get("limitations"),
        "attribution_footer": snap["attribution_footer"],
        "separation_rule": manifest.get("separation_rule"),
        "data_quality": manifest.get("data_quality"),
        "source_release": manifest.get("source_release"),
        "geographic_coverage_limitations": manifest.get("geographic_coverage_limitations"),
        "category_mapping_tables": manifest.get("category_mapping_tables") or mapping_tables_payload(),
    }


def list_markets() -> dict[str, Any]:
    snap = load_snapshot()
    markets = [_origin_guard(dict(m)) for m in snap["markets"]]
    return {
        "data_origin": DATA_ORIGIN_REAL_PUBLIC,
        "review_data_origin": None,
        "markets": markets,
        "provenance": geographic_status(),
        "disclaimer": "Real public geographic statistics. These figures are not consumer reviews.",
    }


def get_market(city: str | None = None, zip_code: str | None = None) -> dict[str, Any]:
    snap = load_snapshot()
    resolved = normalize_city(city) or city_from_zip(zip_code) or city
    if not resolved or resolved not in CITIES:
        raise KeyError(f"Unknown catalog city: {city or zip_code}")
    market = next(m for m in snap["markets"] if m["city"] == resolved)
    stats = [s for s in snap["industry_stats"] if s["city"] == resolved]
    z = normalize_zip(zip_code)
    zip_feature = None
    if z:
        zip_feature = next(
            (f for f in snap["zip_boundaries"]["features"] if f["properties"].get("zip_code") == z),
            None,
        )
    city_feature = next(
        (f for f in snap["boundaries"]["features"] if f["properties"].get("city") == resolved),
        None,
    )
    payload = {
        "data_origin": DATA_ORIGIN_REAL_PUBLIC,
        "market": _origin_guard(dict(market)),
        "industry_stats": [_origin_guard(dict(s)) for s in stats],
        "boundary": city_feature,
        "zip_boundary": zip_feature,
        "provenance": geographic_status(),
        "disclaimer": "Real public geographic statistics. These figures are not consumer reviews.",
        "unavailable_metrics": _unavailable_metrics(market),
        "geographic_scope": market.get("geographic_scope"),
        "data_quality": market.get("data_quality"),
    }
    if z:
        # A ZIP request must not silently reuse citywide denominators.
        scoped = geographic_intelligence(city=resolved, zip_code=z, industry="any")
        payload["citywide_reference"] = {
            "city": market["city"],
            "population": market.get("population"),
            "note": "Citywide ACS figures are reference only and are not the ZIP denominator.",
        }
        payload["market"] = {**scoped["market"], "data_origin": DATA_ORIGIN_REAL_PUBLIC}
        payload["geographic_scope"] = scoped["geographic_scope"]
        payload["population_methodology"] = scoped["population_methodology"]
        payload["unavailable_metrics"] = scoped["unavailable_metrics"]
        payload["data_quality"] = scoped["data_quality"]
        payload["zip_intelligence"] = scoped
    return payload


def list_competitors(
    *,
    city: str | None = None,
    zip_code: str | None = None,
    industry: str | None = None,
    radius_miles: float | None = None,
    lat: float | None = None,
    lng: float | None = None,
    relationship: str | None = None,
    limit: int = 400,
) -> dict[str, Any]:
    snap = load_snapshot()
    slug = normalize_industry(industry) if industry else "any"
    scope = resolve_geographic_scope(
        city=city,
        zip_code=zip_code,
        radius_miles=radius_miles,
        lat=lat,
        lng=lng,
        zip_features=snap["zip_boundaries"]["features"],
        city_features=snap["boundaries"]["features"],
    )
    rows = []
    scoped = filter_competitors_for_scope(
        snap["competitors"],
        scope,
        zip_features=snap["zip_boundaries"]["features"],
        city_features=snap["boundaries"]["features"],
    )
    for rec in scoped:
        _origin_guard(rec)
        if slug and slug != "any" and rec.get("industry") != slug:
            continue
        if relationship and rec.get("relationship") != relationship:
            continue
        rows.append(rec)
    total = len(rows)
    clipped = _spatial_sample(rows, max(1, min(limit, 2000)))
    return {
        "data_origin": DATA_ORIGIN_REAL_PUBLIC,
        "city": scope.get("city"),
        "zip_code": scope.get("zip_code"),
        "industry": slug or "any",
        "geographic_scope": scope,
        "total": total,
        "broad_mapped_provider_count": total if not relationship else None,
        "direct_competitor_count": sum(1 for rec in rows if rec.get("relationship") == "direct_competitor"),
        "relationship_breakdown": relationship_breakdown(rows),
        "data_quality": quality_summary(rows),
        "returned": len(clipped),
        "truncated": total > len(clipped),
        "competitors": clipped,
        "disclaimer": (
            "Real Overture Maps competitor locations. These places have no GapScout reviews attached. "
            "They are not synthetic demonstration businesses."
        ),
        "provenance": geographic_status(),
    }


def geographic_intelligence(
    *,
    city: str | None = None,
    zip_code: str | None = None,
    industry: str | None = None,
    radius_miles: float | None = None,
    lat: float | None = None,
    lng: float | None = None,
) -> dict[str, Any]:
    snap = load_snapshot()
    slug = normalize_industry(industry) if industry else "any"
    scope = resolve_geographic_scope(
        city=city,
        zip_code=zip_code,
        radius_miles=radius_miles,
        lat=lat,
        lng=lng,
        zip_features=snap["zip_boundaries"]["features"],
        city_features=snap["boundaries"]["features"],
    )
    competitors = filter_competitors_for_scope(
        snap["competitors"],
        scope,
        zip_features=snap["zip_boundaries"]["features"],
        city_features=snap["boundaries"]["features"],
    )
    if slug and slug != "any":
        industry_rows = [c for c in competitors if c.get("industry") == slug]
    else:
        industry_rows = competitors
    denom = population_for_scope(
        scope,
        markets=snap["markets"],
        zip_features=snap["zip_boundaries"]["features"],
    )
    scope = {
        **scope,
        "denominator_scope": denom.get("denominator_scope"),
        "exact": bool(denom.get("exact")) and scope["scope_type"] in {"city", "zip"},
        "estimation": None
        if denom.get("exact")
        else {
            "methodology": denom.get("methodology"),
            "uncertainty_note": denom.get("uncertainty_note"),
        },
    }
    broad = len(industry_rows)
    direct = sum(1 for c in industry_rows if c.get("relationship") == "direct_competitor")
    density = scoped_density(denom.get("population"), broad, denom.get("area_sq_mi"))
    city_market = next((m for m in snap["markets"] if m["city"] == scope.get("city")), None)
    # Citywide ACS fields are returned only for city scope.
    market_view = {
        "city": scope.get("city"),
        "data_origin": DATA_ORIGIN_REAL_PUBLIC,
        "population": denom.get("population"),
        "median_household_income": denom.get("median_household_income")
        if scope["scope_type"] == "city"
        else None,
        "median_age": denom.get("median_age") if scope["scope_type"] == "city" else None,
        "population_growth_pct": denom.get("population_growth_pct") if scope["scope_type"] == "city" else None,
        "area_sq_mi": denom.get("area_sq_mi"),
        "overture_business_count": len(competitors),
        "broad_mapped_provider_count": broad,
        "direct_competitor_count": direct,
        "relationship_breakdown": relationship_breakdown(industry_rows),
        **density,
        "direct_businesses_per_10k_residents": scoped_density(denom.get("population"), direct, denom.get("area_sq_mi"))[
            "businesses_per_10k_residents"
        ],
    }
    if scope["scope_type"] == "city" and city_market:
        market_view["population_growth_vintages"] = city_market.get("population_growth_vintages")
        market_view["median_household_income_topcoded"] = city_market.get("median_household_income_topcoded")
        market_view["age_distribution"] = city_market.get("age_distribution")
    unavailable = []
    for key in ("population", "median_household_income", "median_age", "population_growth_pct", "area_sq_mi"):
        if market_view.get(key) is None:
            unavailable.append(
                {
                    "metric": key,
                    "available": False,
                    "value": None,
                    "reason": denom.get("uncertainty_note") or "Metric unavailable for this geographic scope.",
                }
            )
    boundary = None
    if scope["scope_type"] == "zip":
        boundary = next(
            (f for f in snap["zip_boundaries"]["features"] if f["properties"].get("zip_code") == scope.get("zip_code")),
            None,
        )
    elif scope.get("city"):
        boundary = next(
            (f for f in snap["boundaries"]["features"] if f["properties"].get("city") == scope.get("city")),
            None,
        )
    return {
        "available": True,
        "data_origin": DATA_ORIGIN_REAL_PUBLIC,
        "review_signals_are_separate": True,
        "geographic_scope": scope,
        "population_methodology": {
            "methodology": denom.get("methodology"),
            "exact": denom.get("exact"),
            "uncertainty_note": denom.get("uncertainty_note"),
            "zcta_ids": denom.get("zcta_ids"),
        },
        "market": market_view,
        "industry": slug or "any",
        "competitor_total": broad,
        "direct_competitor_count": direct,
        "relationship_breakdown": relationship_breakdown(industry_rows),
        "competitor_preview": _spatial_sample(industry_rows, 25),
        "boundary": boundary,
        "data_quality": quality_summary(industry_rows),
        "unavailable_metrics": unavailable,
        "category_mapping_tables": mapping_tables_payload(),
        "attribution_footer": attribution_footer(),
        "disclaimer": (
            "Geographic intelligence is real public data. Opportunity scores on this analysis still come from "
            "the selected review dataset and are labeled separately."
        ),
        "scoring_note": (
            "Geographic context is separate from review scoring. Real population and provider density "
            "are displayed as context and are not silently mixed into review-derived scores."
        ),
        "citywide_reference": city_market
        if scope["scope_type"] != "city"
        else None,
    }


def _spatial_sample(rows: list[dict[str, Any]], limit: int) -> list[dict[str, Any]]:
    """Keep a geographically spread preview instead of the first N ingest rows."""
    if len(rows) <= limit:
        return rows
    lats = [float(r.get("lat") or 0) for r in rows]
    lngs = [float(r.get("lng") or 0) for r in rows]
    min_lat, max_lat = min(lats), max(lats)
    min_lng, max_lng = min(lngs), max(lngs)
    grid = max(2, int(limit ** 0.5))
    buckets: dict[tuple[int, int], list[dict[str, Any]]] = {}
    lat_span = (max_lat - min_lat) or 1e-9
    lng_span = (max_lng - min_lng) or 1e-9
    for rec in rows:
        gy = min(grid - 1, int(((float(rec.get("lat") or 0) - min_lat) / lat_span) * grid))
        gx = min(grid - 1, int(((float(rec.get("lng") or 0) - min_lng) / lng_span) * grid))
        buckets.setdefault((gy, gx), []).append(rec)
    sampled: list[dict[str, Any]] = []
    # Round-robin across occupied cells so dense downtown blocks do not crowd out other neighborhoods.
    while len(sampled) < limit and buckets:
        empty = []
        for key, cell in buckets.items():
            if not cell:
                empty.append(key)
                continue
            sampled.append(cell.pop(0))
            if len(sampled) == limit:
                break
        for key in empty:
            buckets.pop(key, None)
        buckets = {k: v for k, v in buckets.items() if v}
    return sampled[:limit]


def boundaries_payload(include_zips: bool = True) -> dict[str, Any]:
    snap = load_snapshot()
    payload = {
        "data_origin": DATA_ORIGIN_REAL_PUBLIC,
        "cities": snap["boundaries"],
        "provenance": geographic_status(),
    }
    if include_zips:
        payload["zips"] = snap["zip_boundaries"]
    return payload


def market_intelligence_for_analysis(
    city: str | None,
    zip_code: str | None,
    industry: str | None,
    radius_miles: float | None = None,
    center: tuple[float, float] | None = None,
) -> dict[str, Any]:
    try:
        # Analysis always carries a radius. Use that scope instead of citywide substitution.
        return geographic_intelligence(
            city=city,
            zip_code=zip_code,
            industry=industry,
            radius_miles=radius_miles,
            lat=center[0] if center else None, lng=center[1] if center else None,
        )
    except (SnapshotMissing, KeyError, StopIteration):
        return {
            "available": False,
            "data_origin": DATA_ORIGIN_REAL_PUBLIC,
            "reason": "Live geographic snapshot is unavailable or the selected market is outside the cached catalog.",
        }


def _unavailable_metrics(market: dict[str, Any]) -> list[dict[str, Any]]:
    missing = []
    for key in (
        "population",
        "median_household_income",
        "population_growth_pct",
        "median_age",
        "population_density_per_sq_mi",
        "business_density_per_sq_mi",
        "businesses_per_10k_residents",
    ):
        if market.get(key) is None:
            missing.append({"metric": key, "available": False, "value": None, "reason": "Source value missing"})
    if market.get("median_household_income_topcoded"):
        missing.append(
            {
                "metric": "median_household_income",
                "available": True,
                "value": market.get("median_household_income"),
                "reason": "ACS median household income is top-coded at 250001.",
            }
        )
    return missing


def persist_snapshot(db: Session) -> GeoSnapshot | None:
    """Copy the cached snapshot into dedicated real-public tables."""
    try:
        snap = load_snapshot()
    except SnapshotMissing:
        return None
    manifest = snap["manifest"]
    existing = db.query(GeoSnapshot).filter(GeoSnapshot.snapshot_id == manifest["snapshot_id"]).first()
    if existing:
        return existing

    db.query(GeoCompetitor).delete()
    db.query(GeoIndustryStat).delete()
    db.query(GeoBoundary).delete()
    db.query(GeoMarket).delete()
    db.query(GeoSnapshot).delete()

    row = GeoSnapshot(
        id=new_id(),
        snapshot_id=manifest["snapshot_id"],
        data_origin=DATA_ORIGIN_REAL_PUBLIC,
        retrieved_at=manifest["retrieved_at"],
        record_counts=manifest.get("record_counts") or {},
        sources=manifest.get("sources") or [],
        attribution_footer=manifest.get("attribution_footer") or attribution_footer(),
        limitations=manifest.get("limitations") or [],
        fetch_commands=manifest.get("fetch_commands") or [],
    )
    db.add(row)
    db.flush()

    for market in snap["markets"]:
        db.add(
            GeoMarket(
                id=new_id(),
                snapshot_id=row.id,
                city=market["city"],
                data_origin=DATA_ORIGIN_REAL_PUBLIC,
                payload=market,
            )
        )
    for stat in snap["industry_stats"]:
        db.add(
            GeoIndustryStat(
                id=new_id(),
                snapshot_id=row.id,
                city=stat["city"],
                industry=stat["industry"],
                data_origin=DATA_ORIGIN_REAL_PUBLIC,
                payload=stat,
            )
        )
    for feat in snap["boundaries"]["features"]:
        db.add(
            GeoBoundary(
                id=new_id(),
                snapshot_id=row.id,
                kind="city",
                name=feat["properties"]["city"],
                data_origin=DATA_ORIGIN_REAL_PUBLIC,
                geojson=feat,
            )
        )
    for feat in snap["zip_boundaries"]["features"]:
        db.add(
            GeoBoundary(
                id=new_id(),
                snapshot_id=row.id,
                kind="zip",
                name=feat["properties"]["zip_code"],
                data_origin=DATA_ORIGIN_REAL_PUBLIC,
                geojson=feat,
            )
        )
    for rec in snap["competitors"]:
        db.add(
            GeoCompetitor(
                id=new_id(),
                snapshot_id=row.id,
                overture_id=rec["overture_id"],
                name=rec["name"],
                industry=rec["industry"],
                city=rec["city"],
                zip_code=rec.get("zip_code"),
                address=rec.get("address"),
                lat=rec.get("lat"),
                lng=rec.get("lng"),
                basic_category=rec.get("basic_category"),
                taxonomy_primary=rec.get("taxonomy_primary"),
                confidence=rec.get("confidence"),
                data_origin=DATA_ORIGIN_REAL_PUBLIC,
                is_synthetic=False,
            )
        )
    db.commit()
    db.refresh(row)
    return row
