"""Load, normalize, deduplicate, and classify review datasets without a database."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.config import DATA_DIR
from app.engine.errors import DatasetError
from app.engine.licensing import (
    SYNTHETIC_DEMO,
    classify_dataset_origin,
    classify_record_origin,
    licensing_for_origin,
)
from app.intelligence.provider import get_nlp_provider
from app.services.ingestion import _normalize_record, content_hash, parse_csv, parse_json

DEFAULT_DATASET = DATA_DIR / "synthetic_bay_area_reviews.json"


@dataclass
class ClassifiedDataset:
    path: str | None
    name: str
    source_type: str
    is_synthetic: bool
    data_origin: str
    licensing: dict[str, Any]
    reviews: list[dict[str, Any]]
    businesses: list[dict[str, Any]]
    duplicate_count: int
    provenance_note: str
    record_count: int = 0
    origin_counts: dict[str, int] = field(default_factory=dict)
    extras: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.record_count = len(self.reviews)


def default_dataset_path() -> Path:
    return DEFAULT_DATASET


def _read_payload(path: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    raw = path.read_bytes()
    suffix = path.suffix.lower()
    meta: dict[str, Any] = {}
    if suffix == ".csv":
        return parse_csv(raw), meta
    if suffix == ".json":
        payload = json.loads(raw.decode("utf-8"))
        if isinstance(payload, dict):
            meta = payload.get("dataset") or {}
        return parse_json(raw), meta
    raise DatasetError("unsupported_dataset", f"Unsupported dataset type: {path.suffix}", details={"path": str(path)})


def _business_key(name: str, city: str) -> str:
    return f"{name.strip().lower()}|{city.strip().lower()}"


def classify_records(
    records: list[dict[str, Any]],
    *,
    provider_name: str | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], int]:
    provider = get_nlp_provider(provider_name)
    seen: set[str] = set()
    reviews: list[dict[str, Any]] = []
    businesses: dict[str, dict[str, Any]] = {}
    duplicates = 0

    for raw in records:
        rec = _normalize_record(raw)
        if rec is None:
            continue
        origin = classify_record_origin(raw)
        rec_synthetic = origin == SYNTHETIC_DEMO
        digest = content_hash(rec["business_name"], rec["city"], rec["text"], rec["reviewed_at_raw"])
        if digest in seen:
            duplicates += 1
            continue
        seen.add(digest)
        review_id = str(rec.get("external_id") or f"rev-{digest[:12]}")
        classification = provider.classify(rec["text"], rec["rating"], rec["industry"])
        review = {
            "id": review_id,
            "text": rec["text"],
            "rating": rec["rating"],
            "reviewed_at": rec["reviewed_at"],
            "source": rec["source"],
            "source_url": rec["source_url"],
            "city": rec["city"],
            "zip_code": rec["zip_code"],
            "industry": rec["industry"],
            "lat": rec["lat"],
            "lng": rec["lng"],
            "is_synthetic": rec_synthetic,
            "business_id": _business_key(rec["business_name"], rec["city"]),
            "business_name": rec["business_name"],
            "classification": classification,
            "data_origin": origin,
            "commercial_rights": raw.get("commercial_rights", raw.get("commercial_use_permitted")),
            "commercial_use_permitted": raw.get("commercial_use_permitted", raw.get("commercial_rights")),
        }
        reviews.append(review)
        bkey = review["business_id"]
        if bkey not in businesses:
            businesses[bkey] = {
                "id": bkey,
                "name": rec["business_name"],
                "industry": rec["industry"],
                "city": rec["city"],
                "zip_code": rec["zip_code"],
                "lat": rec["lat"],
                "lng": rec["lng"],
                "is_synthetic": rec_synthetic,
                "data_origin": origin,
            }
        elif rec_synthetic:
            businesses[bkey]["is_synthetic"] = True
    return reviews, list(businesses.values()), duplicates


def load_classified_dataset(
    path: str | Path | None = None,
    *,
    records: list[dict[str, Any]] | None = None,
    provider_name: str | None = None,
) -> ClassifiedDataset:
    meta: dict[str, Any] = {}
    dataset_path: Path | None = None
    if records is None:
        dataset_path = Path(path) if path is not None else DEFAULT_DATASET
        if not dataset_path.exists():
            raise DatasetError("dataset_missing", f"Dataset not found: {dataset_path}", details={"path": str(dataset_path)})
        records, meta = _read_payload(dataset_path)
    if not records:
        raise DatasetError("dataset_empty", "Dataset contains no review records.")

    reviews, businesses, duplicates = classify_records(records, provider_name=provider_name)
    if not reviews:
        raise DatasetError("dataset_unusable", "No records survived normalization.")
    origin_counts = dict(Counter(review["data_origin"] for review in reviews))
    origin = classify_dataset_origin([review["data_origin"] for review in reviews])
    licensing = licensing_for_origin(origin)
    is_synthetic = origin == SYNTHETIC_DEMO
    source_type = meta.get("source_type") or (
        "synthetic_seed" if origin == SYNTHETIC_DEMO else origin
    )
    name = meta.get("name") or (dataset_path.name if dataset_path is not None else "inline-records")
    provenance = meta.get("disclaimer") or licensing["attribution"]
    return ClassifiedDataset(
        path=str(dataset_path) if dataset_path is not None else None,
        name=name,
        source_type=source_type,
        is_synthetic=is_synthetic,
        data_origin=origin,
        licensing=licensing,
        reviews=reviews,
        businesses=businesses,
        duplicate_count=duplicates,
        provenance_note=provenance,
        origin_counts=origin_counts,
        extras={"meta": meta, "provider": provider_name if provider_name is not None else "deterministic"},
    )


@lru_cache(maxsize=8)
def load_classified_dataset_cached(path: str, provider_name: str = "deterministic") -> ClassifiedDataset:
    return load_classified_dataset(path, provider_name=provider_name)
