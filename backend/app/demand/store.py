"""Persistence helpers for consumer feedback and surveys."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.demand.privacy import redact_record
from app.models import ConsumerFeedbackRecord, ConsumerSurvey, ConsumerSurveyResponse, new_id


def existing_hashes(db: Session, org_id: str) -> set[str]:
    from app.demand.connectors import dedupe_key, dedupe_match_keys

    rows = db.query(ConsumerFeedbackRecord).filter(ConsumerFeedbackRecord.org_id == org_id).all()
    hashes: set[str] = set()
    for row in rows:
        if row.content_hash:
            hashes.add(row.content_hash)
        payload = dict(row.payload or {})
        raw_stamp = payload.get("date") or payload.get("reviewed_at") or payload.get("collected_at") or ""
        hashes.update(dedupe_match_keys(payload, raw_stamp=raw_stamp))
        hashes.add(dedupe_key(payload, stamp=str(raw_stamp)))
        if raw_stamp in (None, ""):
            hashes.add(dedupe_key(payload, stamp=""))
    return hashes


def save_feedback_records(db: Session, org_id: str, records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    saved = []
    known = existing_hashes(db, org_id)
    for record in records:
        record, _counts = redact_record(dict(record), enabled=True)
        content_hash = record.get("content_hash")
        if not content_hash or content_hash in known:
            continue
        source_id = record.get("id")
        if source_id not in (None, "") and record.get("external_id") in (None, ""):
            record["external_id"] = str(source_id)
        # Database primary keys are server-generated and tenant-safe. Upload `id`
        # values stay on the payload as external identifiers only.
        row = ConsumerFeedbackRecord(
            id=new_id(),
            org_id=org_id,
            content_hash=content_hash,
            evidence_class=record.get("evidence_class") or "authorized_customer_review",
            data_origin=record.get("data_origin") or "authorized_import",
            commercially_eligible=bool(record.get("commercially_eligible")),
            payload=record,
        )
        record["id"] = row.id
        db.add(row)
        known.add(content_hash)
        saved.append(record)
    db.commit()
    return saved


def list_feedback_records(db: Session, org_id: str) -> list[dict[str, Any]]:
    rows = (
        db.query(ConsumerFeedbackRecord)
        .filter(ConsumerFeedbackRecord.org_id == org_id)
        .order_by(ConsumerFeedbackRecord.created_at.desc())
        .all()
    )
    out = []
    for row in rows:
        payload, _counts = redact_record(dict(row.payload or {}), enabled=True)
        payload["id"] = row.id
        payload["commercially_eligible"] = row.commercially_eligible
        out.append(payload)
    return out


def create_survey(db: Session, org_id: str, payload: dict[str, Any]) -> ConsumerSurvey:
    survey = ConsumerSurvey(
        org_id=org_id,
        title=payload["title"],
        industry=payload.get("industry") or "any",
        city=payload.get("city"),
        postal_code=payload.get("postal_code"),
        lat=payload.get("lat"),
        lng=payload.get("lng"),
        questions=payload.get("questions") or default_questions(),
        disclosure=payload.get("disclosure")
        or (
            "Your responses may be analyzed commercially to understand unmet local demand. "
            "Do not include sensitive personal information. Distribution is manual and founder-controlled."
        ),
        distribution_mode="manual_founder_controlled",
    )
    db.add(survey)
    db.commit()
    db.refresh(survey)
    return survey


def default_questions() -> list[dict[str, Any]]:
    return [
        {"id": "frustration", "prompt": "What frustrated you about finding or using this service?", "tier_hint": "general_dissatisfaction"},
        {"id": "unmet_need", "prompt": "What did you need that local businesses did not provide?", "tier_hint": "explicit_unmet_needs"},
        {"id": "recommendation", "prompt": "Are you asking others to recommend a provider?", "tier_hint": "active_recommendation_requests"},
        {"id": "intent", "prompt": "Do you plan to purchase or book this service soon?", "tier_hint": "purchasing_intent"},
        {"id": "wtp", "prompt": "What would you be willing to pay?", "tier_hint": "stated_willingness_to_pay"},
        {"id": "quote", "prompt": "Did you request a quote or have trouble booking?", "tier_hint": "quote_requests"},
        {"id": "purchase", "prompt": "Have you already purchased this service?", "tier_hint": "verified_purchases"},
        {"id": "repeat", "prompt": "Have you purchased this service more than once?", "tier_hint": "repeat_purchasing_behavior"},
    ]


def survey_to_dict(survey: ConsumerSurvey) -> dict[str, Any]:
    return {
        "id": survey.id,
        "title": survey.title,
        "industry": survey.industry,
        "city": survey.city,
        "postal_code": survey.postal_code,
        "lat": survey.lat,
        "lng": survey.lng,
        "questions": survey.questions,
        "disclosure": survey.disclosure,
        "distribution_mode": survey.distribution_mode,
        "share_path": f"/surveys/{survey.id}",
        "automated_outreach": False,
        "created_at": survey.created_at.isoformat() if survey.created_at else None,
    }


def save_survey_response(db: Session, survey: ConsumerSurvey, payload: dict[str, Any]) -> ConsumerSurveyResponse:
    payload, _counts = redact_record(dict(payload), enabled=True)
    row = ConsumerSurveyResponse(survey_id=survey.id, org_id=survey.org_id, payload=payload)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row
