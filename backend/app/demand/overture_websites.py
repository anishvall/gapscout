"""Look up published website URLs for committed San Jose Overture place IDs."""

from __future__ import annotations

import gzip
import json
from typing import Any

from app.config import DATA_DIR
from app.geo_live.fetch import discover_overture_release

SNAPSHOT_COMPETITORS = DATA_DIR / "live_geo" / "competitors.jsonl.gz"


def load_san_jose_places() -> list[dict[str, Any]]:
    rows = []
    with gzip.open(SNAPSHOT_COMPETITORS, "rt", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get("city") == "San Jose":
                rows.append(row)
    return rows


def fetch_overture_websites(place_ids: list[str], *, release: str | None = None) -> dict[str, Any]:
    import duckdb

    release = release or discover_overture_release()
    parquet = f"s3://overturemaps-us-west-2/release/{release}/theme=places/type=place/*"
    con = duckdb.connect()
    con.execute("INSTALL httpfs; LOAD httpfs;")
    con.execute("SET s3_region='us-west-2';")
    wanted = set(place_ids)
    # Bound the scan to the Bay Area bbox already used by the live geographic snapshot.
    query = f"""
        SELECT
            id,
            names.primary AS name,
            websites
        FROM read_parquet('{parquet}', hive_partitioning=true)
        WHERE bbox.xmin BETWEEN -122.20 AND -121.70
          AND bbox.ymin BETWEEN 36.85 AND 37.50
          AND websites IS NOT NULL
          AND confidence >= 0.5
    """
    rows = con.execute(query).fetchall()
    mapping: dict[str, str] = {}
    multi = 0
    for pid, _name, websites in rows:
        if str(pid) not in wanted:
            continue
        urls = []
        if isinstance(websites, list):
            urls = [str(item) for item in websites if item]
        elif websites:
            urls = [str(websites)]
        http_urls = [u for u in urls if u.startswith("http://") or u.startswith("https://")]
        if not http_urls:
            continue
        if len(http_urls) > 1:
            multi += 1
        mapping[str(pid)] = http_urls[0]
    return {
        "release": release,
        "source_url": f"s3://overturemaps-us-west-2/release/{release}/theme=places/type=place/",
        "requested_ids": len(place_ids),
        "matched_with_website": len(mapping),
        "multi_website_places": multi,
        "websites": mapping,
    }
