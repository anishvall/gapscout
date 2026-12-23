"""Public supply context only. No public place becomes review evidence."""
from collections import Counter
from math import isfinite

from app.geo import haversine_miles
from app.geo_live.relevance import classify_competitor
from app.geo_live.snapshot import SnapshotMissing, load_snapshot


def public_supply(origin, radius, industry):
    scope = dict(kind="radius", origin=origin, radius_miles=radius, industry=industry)
    result = dict(scope=scope, available=False, data_origin="real_public",
                  population=None, providers_per_10000=None,
                  limitation="Partial catalog coverage. Radius population unavailable. Counts are candidate places, not verified capacity.")
    try:
        snapshot = load_snapshot()
    except (SnapshotMissing, FileNotFoundError):
        return {**result, "reason": "Geographic snapshot unavailable"}
    counts = Counter()
    relationships = Counter()
    seen = set()
    missing = duplicates = unknown = 0
    for row in snapshot["competitors"]:
        if industry not in ("any", None, row["industry"]):
            continue
        lat, lng = row.get("lat"), row.get("lng")
        if lat is None or lng is None or not all(map(isfinite, (lat, lng))):
            missing += 1
            continue
        if haversine_miles(origin["lat"], origin["lng"], lat, lng) > radius:
            continue
        key = row.get("overture_id")
        if key and key in seen:
            duplicates += 1
            continue
        seen.add(key)
        counts[row["industry"]] += 1
        relationships[relationship(row)] += 1
        unknown += row.get("operating_status") in (None, "", "unknown")
    return dict(result, available=True, candidate_count=sum(counts.values()),
                relationship_counts=dict(relationships), direct_candidates=relationships["direct_competitor"],
                by_industry=dict(counts), duplicate_ids_removed=duplicates,
                unknown_status=unknown, catalog_rows_without_coordinates=missing,
                snapshot_id=snapshot["manifest"]["snapshot_id"],
                attribution=snapshot["attribution_footer"])


def relationship(row):
    return classify_competitor(row)["relationship"]
