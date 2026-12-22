from __future__ import annotations

import re
from typing import Any

from sqlalchemy.orm import Session

from app.geo import CITIES, INDUSTRIES, normalize_city, normalize_industry
from app.services.analysis import _review_dict, filter_reviews


def parse_query(query: str) -> dict[str, Any]:
    q = query.lower()
    city = None
    for name in CITIES:
        if name.lower() in q:
            city = name
            break
    industry = None
    for slug, meta in INDUSTRIES.items():
        if meta["label"].lower() in q or slug.replace("_", " ") in q:
            industry = slug
            break
        if any(kw in q for kw in meta["keywords"]):
            industry = slug
            break
    intent = "general"
    if re.search(r"complain|complaint|wrong|frustrat", q):
        intent = "complaints"
    elif re.search(r"request|asking|need|struggling to find|do not provide|don't provide", q):
        intent = "requests"
    elif re.search(r"travel|drive|outside their neighborhood", q):
        intent = "travel"
    elif re.search(r"few providers|growing demand|underserved", q):
        intent = "underserved"
    return {"city": city, "industry": industry or "any", "intent": intent, "raw": query}


def run_demand_query(
    db: Session,
    *,
    org_id: str,
    query: str,
    dataset_id: str | None,
) -> dict[str, Any]:
    parsed = parse_query(query)
    if not dataset_id:
        from app.models import Dataset

        ds = (
            db.query(Dataset)
            .filter(Dataset.org_id == org_id)
            .order_by(Dataset.record_count.desc(), Dataset.created_at.desc())
            .first()
        )
        dataset_id = ds.id if ds else None
    reviews, businesses, dataset = filter_reviews(
        db,
        org_id=org_id,
        dataset_id=dataset_id,
        city=parsed["city"],
        zip_code=None,
        radius_miles=25.0 if parsed["city"] else 80.0,
        industry=parsed["industry"],
    )
    rows = [_review_dict(r) for r in reviews]
    intent = parsed["intent"]
    matched = []
    for r in rows:
        clf = r["classification"]
        if intent == "complaints" and clf.get("complaints"):
            matched.append(r)
        elif intent == "requests" and (clf.get("requests") or clf.get("unmet_needs")):
            matched.append(r)
        elif intent == "travel" and (clf.get("travel_minutes") or 0) >= 15:
            matched.append(r)
        elif intent == "underserved" and (clf.get("requests") or (clf.get("travel_minutes") or 0) >= 20):
            matched.append(r)
        elif intent == "general":
            matched.append(r)
    if not matched:
        matched = rows

    is_synthetic = bool(dataset.is_synthetic) if dataset else any(r.is_synthetic for r in reviews)
    evidence_ids = [r["id"] for r in matched[:25]]
    return {
        "query": query,
        "parsed": parsed,
        "sample_size": len(rows),
        "match_count": len(matched),
        "business_count": len(businesses),
        "is_synthetic": is_synthetic,
        "disclaimer": (
            "SYNTHETIC DEMONSTRATION DATA — answers describe the demo dataset only."
            if is_synthetic
            else "Answers are computed from the tenant's imported reviews."
        ),
        "answer": _summarize(parsed, matched, rows, is_synthetic),
        "evidence_review_ids": evidence_ids,
        "limitations": [
            "Natural-language queries are parsed with deterministic rules over structured classifications.",
            "The assistant cites review records and does not invent demand.",
            *(
                ["Synthetic demonstration data is in use."]
                if is_synthetic
                else []
            ),
        ],
    }


def _summarize(parsed: dict[str, Any], matched: list[dict[str, Any]], rows: list[dict[str, Any]], synthetic: bool) -> str:
    city = parsed.get("city") or "the selected Bay Area market"
    industry = parsed.get("industry") or "any"
    label = INDUSTRIES.get(industry, {}).get("label", "all tracked industries")
    prefix = "Based on SYNTHETIC demonstration reviews, " if synthetic else "Based on imported reviews, "
    if not rows:
        return prefix + f"no records matched {city} / {label}."
    complaints = sum(1 for r in matched if r["classification"].get("complaints"))
    requests = sum(1 for r in matched if r["classification"].get("requests"))
    travel = sum(1 for r in matched if (r["classification"].get("travel_minutes") or 0) >= 20)
    return (
        prefix
        + f"{len(matched)} of {len(rows)} reviews in {city} ({label}) matched the question. "
        + f"{complaints} contain categorized complaints, {requests} contain explicit requests, "
        + f"and {travel} mention travel of 20+ minutes. Inspect the cited reviews before acting."
    )
