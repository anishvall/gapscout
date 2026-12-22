#!/usr/bin/env python3
"""Refresh the cached live geographic snapshot from public Census and Overture sources.

Usage:
    cd backend
    PYTHONPATH=. python scripts/fetch_live_geo.py

This command uses keyless Census bulk files, TIGERweb GeoJSON, and Overture
public GeoParquet. It does not call paid APIs and does not ingest reviews.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.geo_live.fetch import fetch_and_write  # noqa: E402


def main() -> int:
    manifest = fetch_and_write()
    print(json.dumps(manifest, indent=2))
    print(
        f"Wrote live geo snapshot with {manifest['record_counts']['competitors']} "
        f"Overture competitors at {manifest['retrieved_at']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
