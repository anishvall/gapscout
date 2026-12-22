"""Attach relevance, quality, and provenance fields to a live geo snapshot."""

from __future__ import annotations

from typing import Any

from app.geo import INDUSTRIES
from app.geo_live.metrics import businesses_per_10k
from app.geo_live.quality import flag_duplicate_candidates, quality_summary
from app.geo_live.relevance import classify_competitor, mapping_tables_payload, relationship_breakdown
from app.geo_live.scope import feature_centroid


def enrich_competitor(record: dict[str, Any]) -> dict[str, Any]:
    rec = dict(record)
    rec["source_basic_category"] = rec.get("source_basic_category") or rec.get("basic_category")
    rec["source_taxonomy_primary"] = rec.get("source_taxonomy_primary") or rec.get("taxonomy_primary")
    rec["source_categories"] = rec.get("source_categories") or [
        value for value in [rec.get("basic_category"), rec.get("taxonomy_primary")] if value
    ]
    rec["mapped_industry"] = rec.get("mapped_industry") or rec.get("industry")
    classified = classify_competitor(rec, rec.get("industry"))
    rec.update(classified)
    rec["data_origin"] = "real_public"
    rec["is_synthetic"] = False
    return rec


def enrich_snapshot(snapshot: dict[str, Any]) -> dict[str, Any]:
    competitors = [enrich_competitor(rec) for rec in snapshot["competitors"]]
    competitors = flag_duplicate_candidates(competitors)
    snapshot["competitors"] = competitors

    for feat in snapshot["zip_boundaries"]["features"]:
        centroid = feature_centroid(feat)
        if centroid:
            feat["properties"]["intpt_lat"] = round(centroid[0], 6)
            feat["properties"]["intpt_lng"] = round(centroid[1], 6)

    markets = []
    for market in snapshot["markets"]:
        city_rows = [c for c in competitors if c.get("city") == market["city"]]
        quality = quality_summary(city_rows)
        updated = dict(market)
        updated["broad_mapped_provider_count"] = len(city_rows)
        updated["direct_competitor_count"] = sum(1 for c in city_rows if c.get("relationship") == "direct_competitor")
        updated["relationship_breakdown"] = relationship_breakdown(city_rows)
        updated["data_quality"] = quality
        updated["geographic_scope"] = {
            "scope_type": "city",
            "origin": market.get("centroid"),
            "origin_source": "gazetteer_or_tiger_centroid",
            "radius_miles": None,
            "boundary_id": market.get("place_geoid"),
            "denominator_scope": "city",
            "exact": True,
            "estimation": None,
        }
        markets.append(updated)
    snapshot["markets"] = markets

    stats = []
    for stat in snapshot["industry_stats"]:
        rows = [c for c in competitors if c.get("city") == stat["city"] and c.get("industry") == stat["industry"]]
        market = next(m for m in markets if m["city"] == stat["city"])
        direct = sum(1 for c in rows if c.get("relationship") == "direct_competitor")
        updated = dict(stat)
        updated["broad_mapped_provider_count"] = len(rows)
        updated["overture_count"] = len(rows)
        updated["direct_competitor_count"] = direct
        updated["relationship_breakdown"] = relationship_breakdown(rows)
        updated["direct_businesses_per_10k_residents"] = businesses_per_10k(direct, market.get("population"))
        updated["data_quality"] = quality_summary(rows)
        updated["geographic_scope"] = market["geographic_scope"]
        stats.append(updated)
    snapshot["industry_stats"] = stats

    manifest = dict(snapshot["manifest"])
    quality = quality_summary(competitors)
    manifest["data_quality"] = quality
    manifest["category_mapping_tables"] = mapping_tables_payload()
    manifest["source_release"] = {
        "overture_places": next(
            (s.get("dataset_vintage") for s in manifest.get("sources") or [] if s.get("source_id") == "overture_places"),
            None,
        ),
        "census_acs": next(
            (s.get("dataset_vintage") for s in manifest.get("sources") or [] if s.get("source_id") == "census_acs"),
            None,
        ),
        "census_cbp": next(
            (s.get("dataset_vintage") for s in manifest.get("sources") or [] if s.get("source_id") == "census_cbp"),
            None,
        ),
        "retrieved_at": manifest.get("retrieved_at"),
    }
    limitations = list(manifest.get("limitations") or [])
    extra = [
        "Broad mapped provider counts include substitutes and adjacent categories; qualified direct counts use relationship=direct_competitor.",
        "Car washes are classified as indirect competitors for mobile detailing unless mobile detailing evidence is present.",
        "Bakeries are classified as close substitutes for ice cream and dessert shops unless frozen-dessert evidence is present.",
        "Radius population is estimated from catalog ZCTA centroids or marked unavailable; citywide ACS population is never silently reused for a radius query.",
        "Catalog ZIP coverage is incomplete, so ZIP and radius denominators are limited to cached ZCTAs.",
    ]
    for item in extra:
        if item not in limitations:
            limitations.append(item)
    manifest["limitations"] = limitations
    manifest["geographic_coverage_limitations"] = [
        "City metrics use incorporated-place boundaries.",
        "ZIP metrics use cached catalog ZCTAs only.",
        "Radius metrics count competitors by haversine distance and estimate population from catalog ZCTA centroids.",
        "Lat/lng queries without a radius use a labeled 1-mile neighborhood.",
    ]
    snapshot["manifest"] = manifest
    return snapshot
