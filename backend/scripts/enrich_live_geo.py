#!/usr/bin/env python3
"""Reclassify and quality-flag the cached live geographic snapshot."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.geo_live.enrich import enrich_snapshot  # noqa: E402
from app.geo_live.fetch import write_snapshot  # noqa: E402
from app.geo_live.snapshot import clear_snapshot_cache, load_snapshot  # noqa: E402


def main() -> int:
    clear_snapshot_cache()
    snapshot = enrich_snapshot(load_snapshot())
    write_snapshot(snapshot)
    quality = snapshot["manifest"]["data_quality"]
    print(
        f"Enriched {quality['record_count']} competitors; "
        f"duplicates={quality['duplicate_candidate_count']} "
        f"unknown_status={quality['unknown_operating_status_count']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
