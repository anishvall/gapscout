"""Customer feedback upload and first-party survey APIs."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.database import get_db
from app.demand.connectors import ingest_authorized_export, ingest_survey_response, rights_declaration_valid
from app.demand.geo_filter import filter_consumer_records, parse_optional_coordinate
from app.demand.parsers import ParseError, inspect_bytes
from app.demand.store import (
    create_survey,
    existing_hashes,
    list_feedback_records,
    save_feedback_records,
    save_survey_response,
    survey_to_dict,
)
from app.deps import get_current_user
from app.geo import INDUSTRIES
from app.models import ConsumerSurvey, User

router = APIRouter(tags=["consumer-demand"])


class RightsDeclaration(BaseModel):
    rights_holder_attestation: bool
    commercial_processing_permitted: bool
    ai_analysis_permitted: bool
    legal_basis: str
    declarant_name: str
    declarant_organization: str
    declared_at: str


class SurveyCreate(BaseModel):
    title: str
    industry: str
    city: str | None = "San Jose"
    postal_code: str | None = None
    lat: float | None = None
    lng: float | None = None
    questions: list[dict[str, Any]] | None = None
    disclosure: str | None = None

    @field_validator("lat", mode="before")
    @classmethod
    def _validate_lat(cls, value: Any) -> float | None:
        try:
            return parse_optional_coordinate(value, minimum=-90, maximum=90)
        except ValueError as exc:
            raise ValueError("latitude must be a finite number between -90 and 90") from exc

    @field_validator("lng", mode="before")
    @classmethod
    def _validate_lng(cls, value: Any) -> float | None:
        try:
            return parse_optional_coordinate(value, minimum=-180, maximum=180)
        except ValueError as exc:
            raise ValueError("longitude must be a finite number between -180 and 180") from exc


class SurveySubmit(BaseModel):
    answers: dict[str, Any] = Field(default_factory=dict)
    text: str | None = None
    city: str | None = None
    postal_code: str | None = None
    lat: float | None = None
    lng: float | None = None
    consent_to_analyze: bool = False
    commercial_rights: bool = False
    purchasing_intent: bool | None = None
    wtp_amount_usd: float | None = None
    quote_requested: bool | None = None
    verified_purchase: bool | None = None
    repeat_customer: bool | None = None
    transaction_id: str | None = None
    repeat_count: int | None = None

    @field_validator("lat", mode="before")
    @classmethod
    def _validate_lat(cls, value: Any) -> float | None:
        try:
            return parse_optional_coordinate(value, minimum=-90, maximum=90)
        except ValueError as exc:
            raise ValueError("latitude must be a finite number between -90 and 90") from exc

    @field_validator("lng", mode="before")
    @classmethod
    def _validate_lng(cls, value: Any) -> float | None:
        try:
            return parse_optional_coordinate(value, minimum=-180, maximum=180)
        except ValueError as exc:
            raise ValueError("longitude must be a finite number between -180 and 180") from exc


def _normalize_industry_token(value: Any) -> str:
    raw = str(value or "").strip().lower().replace("&", "and").replace("-", " ").replace("_", " ")
    return " ".join(raw.split())


def _strict_survey_industry(value: str | None) -> str | None:
    raw = _normalize_industry_token(value)
    if not raw or raw in {"any", "all", "*"}:
        return None
    for slug, meta in INDUSTRIES.items():
        aliases = {_normalize_industry_token(slug), _normalize_industry_token(meta.get("label"))}
        if slug == "automotive_repair":
            aliases.add("auto repair")
        if raw in aliases:
            return slug
    return None


def _parse_declaration(raw: str | None) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="rights_declaration must be JSON") from exc
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="rights_declaration must be an object")
    return payload


@router.post("/api/consumer/uploads/inspect")
async def inspect_upload(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
):
    raw = await file.read()
    try:
        return inspect_bytes(raw, file.filename or "upload")
    except (ParseError, ValueError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/api/consumer/uploads")
async def ingest_upload(
    file: UploadFile = File(...),
    mapping: str | None = Form(None),
    rights_declaration: str | None = Form(None),
    connector: str | None = Form(None),
    redact_pii: bool = Form(True),
    city: str | None = Form(None),
    postal_code: str | None = Form(None),
    lat: float | None = Form(None),
    lng: float | None = Form(None),
    radius_miles: float | None = Form(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    raw = await file.read()
    mapping_payload = json.loads(mapping) if mapping else None
    declaration = _parse_declaration(rights_declaration)
    try:
        result = ingest_authorized_export(
            raw,
            file.filename or "upload",
            mapping=mapping_payload,
            rights_declaration=declaration,
            connector=connector,
            redact_pii=redact_pii,
            existing_hashes=existing_hashes(db, user.org_id),
        )
    except (ParseError, ValueError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    geo = filter_consumer_records(
        result["accepted_records"],
        city=city,
        postal_code=postal_code,
        lat=lat,
        lng=lng,
        radius_miles=radius_miles,
    )
    saved = save_feedback_records(db, user.org_id, geo["records"])
    return {
        "connector": result["connector"],
        "accepted_count": len(saved),
        "duplicate_count": result["duplicate_count"],
        "commercially_ineligible_count": sum(1 for row in saved if not row.get("commercially_eligible")),
        "rights_declaration_valid": rights_declaration_valid(declaration),
        "privacy_redaction_counts": result["privacy_redaction_counts"],
        "geo_excluded": geo["excluded"],
        "suggested_mapping": result["suggested_mapping"],
        "records": saved,
        "cost_usd": 0.0,
    }


@router.get("/api/consumer/feedback")
def get_feedback(
    city: str | None = None,
    postal_code: str | None = None,
    lat: float | None = None,
    lng: float | None = None,
    radius_miles: float | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    records = list_feedback_records(db, user.org_id)
    geo = filter_consumer_records(records, city=city, postal_code=postal_code, lat=lat, lng=lng, radius_miles=radius_miles)
    eligible = [row for row in geo["records"] if row.get("commercially_eligible")]
    return {
        "records": geo["records"],
        "commercially_eligible_records": eligible,
        "geo_excluded": geo["excluded"],
        "total": len(records),
    }


@router.post("/api/consumer/surveys")
def api_create_survey(body: SurveyCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    resolved = _strict_survey_industry(body.industry)
    if resolved is None:
        raise HTTPException(status_code=400, detail="Survey industry must be a recognized catalog industry")
    payload = body.model_dump()
    payload["industry"] = resolved
    survey = create_survey(db, user.org_id, payload)
    return survey_to_dict(survey)


@router.get("/api/consumer/surveys")
def api_list_surveys(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(ConsumerSurvey).filter(ConsumerSurvey.org_id == user.org_id).order_by(ConsumerSurvey.created_at.desc()).all()
    return [survey_to_dict(row) for row in rows]


@router.get("/api/consumer/surveys/{survey_id}")
def api_get_survey(survey_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    survey = db.query(ConsumerSurvey).filter(ConsumerSurvey.id == survey_id, ConsumerSurvey.org_id == user.org_id).first()
    if survey is None:
        raise HTTPException(status_code=404, detail="Survey not found")
    return survey_to_dict(survey)


@router.get("/api/public/surveys/{survey_id}")
def api_public_survey(survey_id: str, db: Session = Depends(get_db)):
    survey = db.query(ConsumerSurvey).filter(ConsumerSurvey.id == survey_id).first()
    if survey is None:
        raise HTTPException(status_code=404, detail="Survey not found")
    payload = survey_to_dict(survey)
    payload["distribution_note"] = "This form is shared manually. GapScout does not send email or SMS."
    return payload


@router.post("/api/public/surveys/{survey_id}/responses")
def api_submit_survey(survey_id: str, body: SurveySubmit, db: Session = Depends(get_db)):
    survey = db.query(ConsumerSurvey).filter(ConsumerSurvey.id == survey_id).first()
    if survey is None:
        raise HTTPException(status_code=404, detail="Survey not found")
    if not body.consent_to_analyze:
        raise HTTPException(status_code=400, detail="Respondent consent is required")
    answers = body.answers or {}
    text = body.text or " ".join(str(value) for value in answers.values() if value not in (None, ""))
    record = ingest_survey_response(
        {
            "survey_id": survey.id,
            "text": text,
            "review_text": text,
            "city": body.city or survey.city,
            "postal_code": body.postal_code or survey.postal_code,
            "lat": body.lat if body.lat is not None else survey.lat,
            "lng": body.lng if body.lng is not None else survey.lng,
            "industry": survey.industry,
            "consent_to_analyze": body.consent_to_analyze,
            "commercial_rights": body.commercial_rights,
            "purchasing_intent": body.purchasing_intent,
            "wtp_amount_usd": body.wtp_amount_usd,
            "quote_requested": body.quote_requested,
            "verified_purchase": body.verified_purchase,
            "repeat_customer": body.repeat_customer,
            "transaction_id": body.transaction_id,
            "repeat_count": body.repeat_count,
            "answers": answers,
            "collected_at": None,
        }
    )
    save_survey_response(db, survey, record)
    save_feedback_records(db, survey.org_id, [record])
    return {
        "stored": True,
        "commercially_eligible": record.get("commercially_eligible"),
        "classification": record.get("consumer_classification"),
        "privacy_redaction_counts": record.get("privacy_redaction_counts"),
        "automated_outreach": False,
    }
