"""Load the committed San Jose real-demand snapshot."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.config import DATA_DIR

SNAPSHOT_DIR = DATA_DIR / "real_demand"
SNAPSHOT_FILE = SNAPSHOT_DIR / "san_jose_real_demand.json"


class RealDemandSnapshotMissing(FileNotFoundError):
    pass


def real_demand_snapshot_path() -> Path:
    return SNAPSHOT_FILE


def snapshot_available() -> bool:
    return SNAPSHOT_FILE.exists()


@lru_cache(maxsize=1)
def load_real_demand_snapshot(path: str | None = None) -> dict[str, Any]:
    target = Path(path) if path else SNAPSHOT_FILE
    if not target.exists():
        raise RealDemandSnapshotMissing(
            f"Real demand snapshot missing: {target}. Run: cd backend && PYTHONPATH=. python scripts/fetch_real_demand_sj.py"
        )
    payload = json.loads(target.read_text(encoding="utf-8"))
    dataset = payload.get("dataset") or {}
    if dataset.get("data_origin") != "real_public":
        raise ValueError("Real demand snapshot is not tagged data_origin=real_public")
    if dataset.get("commercial_rights") is not True:
        raise ValueError("Real demand snapshot is missing commercial_rights=true")
    return payload


def clear_snapshot_cache() -> None:
    load_real_demand_snapshot.cache_clear()


def is_real_demand_dataset(path: str | Path | None) -> bool:
    if path is None:
        return False
    target = Path(path)
    if not target.exists() or target.suffix.lower() != ".json":
        return False
    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    dataset = payload.get("dataset") if isinstance(payload, dict) else None
    return isinstance(dataset, dict) and dataset.get("dataset_kind") == "real_demand_snapshot"
