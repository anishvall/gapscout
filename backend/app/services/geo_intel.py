"""Query helpers for real public geographic intelligence.

These functions never read review tables. Review analysis may attach the
returned payload under ``geographic_intelligence`` without mixing origins.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.geo import CITIES, INDUSTRIES, city_from_zip, normalize_city, normalize_industry, normalize_zip
from app.geo_live.licenses import DATA_ORIGIN_REAL_PUBLIC, attribution_footer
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
    return {
        "data_origin": DATA_ORIGIN_REAL_PUBLIC,
        "market": _origin_guard(dict(market)),
        "industry_stats": [_origin_guard(dict(s)) for s in stats],
        "boundary": city_feature,
        "zip_boundary": zip_feature,
        "provenance": geographic_status(),
        "disclaimer": "Real public geographic statistics. These figures are not consumer reviews.",
        "unavailable_metrics": _unavailable_metrics(market),
    }


def list_competitors(
    *,
    city: str | None = None,
    zip_code: str | None = None,
    industry: str | None = None,
    limit: int = 400,
) -> dict[str, Any]:
    snap = load_snapshot()
    resolved = normalize_city(city) or city_from_zip(zip_code) or city
    slug = normalize_industry(industry) if industry else "any"
    z = normalize_zip(zip_code)
    rows = []
    for rec in snap["competitors"]:
        _origin_guard(rec)
        if resolved and rec.get("city") != resolved:
            continue
        if z and rec.get("zip_code") != z:
            continue
        if slug and slug != "any" and rec.get("industry") != slug:
            continue
        rows.append(rec)
    total = len(rows)
    clipped = _spatial_sample(rows, max(1, min(limit, 2000)))
    return {
        "data_origin": DATA_ORIGIN_REAL_PUBLIC,
        "city": resolved,
        "zip_code": z,
        "industry": slug or "any",
        "total": total,
        "returned": len(clipped),
        "truncated": total > len(clipped),
        "competitors": clipped,
        "disclaimer": (
            "Real Overture Maps competitor locations. These places have no GapScout reviews attached. "
            "They are not synthetic demonstration businesses."
        ),
        "provenance": geographic_status(),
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


def market_intelligence_for_analysis(city: str | None, zip_code: str | None, industry: str | None) -> dict[str, Any]:
    try:
        market = get_market(city=city, zip_code=zip_code)
    except (SnapshotMissing, KeyError, StopIteration):
        return {
            "available": False,
            "data_origin": DATA_ORIGIN_REAL_PUBLIC,
            "reason": "Live geographic snapshot is unavailable or the selected market is outside the cached catalog.",
        }
    slug = normalize_industry(industry) if industry else "any"
    stats = market["industry_stats"]
    selected = None
    if slug and slug != "any":
        selected = next((s for s in stats if s["industry"] == slug), None)
    competitors = list_competitors(city=market["market"]["city"], zip_code=zip_code, industry=slug, limit=250)
    return {
        "available": True,
        "data_origin": DATA_ORIGIN_REAL_PUBLIC,
        "review_signals_are_separate": True,
        "market": market["market"],
        "industry_stat": selected,
        "industry_stats": stats if slug == "any" else ([selected] if selected else []),
        "competitor_total": competitors["total"],
        "competitor_preview": competitors["competitors"][:25],
        "boundary": market["boundary"],
        "unavailable_metrics": market["unavailable_metrics"],
        "attribution_footer": attribution_footer(),
        "disclaimer": (
            "Geographic intelligence is real public data. Opportunity scores on this analysis still come from "
            "the selected review dataset and are labeled separately."
        ),
        "scoring_note": (
            "The original scoring engine is unchanged in this release. Real population and provider density "
            "are displayed as context and are not silently mixed into review-derived scores."
        ),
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
