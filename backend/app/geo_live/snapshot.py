"""Load the cached real-public geographic snapshot from disk."""

from __future__ import annotations

import gzip
import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.config import DATA_DIR
from app.geo_live.licenses import DATA_ORIGIN_REAL_PUBLIC, attribution_footer

SNAPSHOT_DIR = DATA_DIR / "live_geo"


class SnapshotMissing(FileNotFoundError):
    pass


def snapshot_dir() -> Path:
    return SNAPSHOT_DIR


def snapshot_available() -> bool:
    return (SNAPSHOT_DIR / "manifest.json").exists() and (SNAPSHOT_DIR / "markets.json").exists()


def _read_json(name: str) -> Any:
    path = SNAPSHOT_DIR / name
    if not path.exists():
        raise SnapshotMissing(f"Live geo snapshot file missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def load_snapshot() -> dict[str, Any]:
    if not snapshot_available():
        raise SnapshotMissing(
            "Live geographic snapshot is missing. Run: cd backend && PYTHONPATH=. python scripts/fetch_live_geo.py"
        )
    competitors: list[dict[str, Any]] = []
    gz_path = SNAPSHOT_DIR / "competitors.jsonl.gz"
    json_path = SNAPSHOT_DIR / "competitors.json"
    if gz_path.exists():
        with gzip.open(gz_path, "rt", encoding="utf-8") as fh:
            competitors = [json.loads(line) for line in fh if line.strip()]
    elif json_path.exists():
        competitors = json.loads(json_path.read_text(encoding="utf-8"))
    else:
        raise SnapshotMissing("Competitor snapshot missing")
    manifest = _read_json("manifest.json")
    if manifest.get("data_origin") != DATA_ORIGIN_REAL_PUBLIC:
        raise ValueError("Live geo snapshot is not tagged data_origin=real_public")
    snapshot = {
        "manifest": manifest,
        "markets": _read_json("markets.json"),
        "industry_stats": _read_json("industry_stats.json"),
        "competitors": competitors,
        "boundaries": _read_json("boundaries.geojson"),
        "zip_boundaries": _read_json("zip_boundaries.geojson"),
        "attribution_footer": manifest.get("attribution_footer") or attribution_footer(),
    }
    # Older caches may lack relationship fields; enrich in memory without rewriting disk.
    if competitors and "relationship" not in competitors[0]:
        from app.geo_live.enrich import enrich_snapshot

        snapshot = enrich_snapshot(snapshot)
        snapshot["attribution_footer"] = snapshot["manifest"].get("attribution_footer") or attribution_footer()
    return snapshot


def clear_snapshot_cache() -> None:
    load_snapshot.cache_clear()
