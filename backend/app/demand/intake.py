"""First-party survey and authorized customer-review intake.

Templates are stored separately from the San Jose real-public snapshot and
must never be mixed into live demand counts.
"""

from __future__ import annotations

from typing import Any

from app.engine.licensing import AUTHORIZED_IMPORT
from app.intelligence.scoring_v2 import (
    EVIDENCE_TIER_DEFS,
    _valid_quote_or_commitment,
    _valid_transaction_record,
)

SURVEY_REQUIRED = (
    "survey_id",
    "city",
    "industry",
    "collected_at",
    "consent_to_analyze",
    "commercial_rights",
)
REVIEW_REQUIRED = (
    "business_name",
    "review_text",
    "city",
    "rights_declaration",
    "commercial_rights",
)


class IntakeError(ValueError):
    pass


def _truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "y"}


def _tier_status(collected: bool, measured: bool) -> str:
    if not collected:
        return "unavailable"
    return "measured" if measured else "unavailable"


def map_survey_to_tiers(record: dict[str, Any]) -> list[dict[str, Any]]:
    """Map a first-party survey row onto Scoring v2's 8-tier taxonomy.

    Transaction tiers stay unavailable unless structured transaction provenance
    is present. Civic or website fields are ignored.
    """
    interest = _truthy(record.get("general_consumer_interest")) or bool(str(record.get("interest_statement") or "").strip())
    request = bool(str(record.get("explicit_customer_request") or "").strip())
    search = _truthy(record.get("active_purchasing_search"))
    wtp = bool(str(record.get("stated_willingness_to_pay") or "").strip()) or record.get("wtp_amount_usd") not in (None, "")
    quote = _valid_quote_or_commitment(record.get("quote_request")) or _truthy(record.get("quote_requested"))
    commitment = _valid_quote_or_commitment(record.get("financial_commitment"))
    verified = _valid_transaction_record(record.get("verified_transaction"))
    repeat = _valid_transaction_record(record.get("repeat_transaction"), repeat=True)
    measured = {
        "general_consumer_interest": interest,
        "explicit_customer_requests": request,
        "active_purchasing_searches": search,
        "stated_willingness_to_pay": wtp,
        "quote_requests": quote,
        "financial_commitments": commitment,
        "verified_transactions": verified,
        "repeat_transactions": repeat,
    }
    collected = {
        "general_consumer_interest": True,
        "explicit_customer_requests": True,
        "active_purchasing_searches": "active_purchasing_search" in record,
        "stated_willingness_to_pay": True,
        "quote_requests": "quote_requested" in record or "quote_request" in record,
        "financial_commitments": "financial_commitment" in record,
        "verified_transactions": "verified_transaction" in record,
        "repeat_transactions": "repeat_transaction" in record,
    }
    tiers = []
    for tier, key, label in EVIDENCE_TIER_DEFS:
        status = _tier_status(collected[key], measured[key])
        note = "First-party survey field."
        if key in {"verified_transactions", "repeat_transactions"} and status != "measured":
            note = "Transaction tiers stay unavailable unless structured provenance-backed records are supplied."
        if key == "stated_willingness_to_pay":
            note = "Stated willingness to pay is not a verified transaction."
        tiers.append(
            {
                "tier": tier,
                "key": key,
                "label": label,
                "status": status,
                "transaction_validated": key in {"verified_transactions", "repeat_transactions"} and status == "measured",
                "note": note,
            }
        )
    return tiers


def validate_survey_record(record: dict[str, Any]) -> dict[str, Any]:
    missing = [key for key in SURVEY_REQUIRED if record.get(key) in (None, "")]
    if missing:
        raise IntakeError(f"Survey record missing required fields: {missing}")
    if not _truthy(record.get("consent_to_analyze")):
        raise IntakeError("Survey intake requires consent_to_analyze=true")
    if not _truthy(record.get("commercial_rights")):
        raise IntakeError("Survey intake requires commercial_rights=true")
    if record.get("template") is True or str(record.get("record_role") or "").lower() == "template":
        raise IntakeError("Template survey rows cannot enter a live demand count")
    mapped = dict(record)
    mapped["data_origin"] = AUTHORIZED_IMPORT
    mapped["evidence_class"] = "first_party_survey"
    mapped["is_synthetic"] = False
    mapped["evidence_tiers"] = map_survey_to_tiers(record)
    mapped["is_customer_review"] = False
    mapped["is_verified_transaction"] = False
    return mapped


def validate_authorized_review(record: dict[str, Any]) -> dict[str, Any]:
    missing = [key for key in REVIEW_REQUIRED if record.get(key) in (None, "")]
    if missing:
        raise IntakeError(f"Authorized review missing required fields: {missing}")
    if not _truthy(record.get("commercial_rights")):
        raise IntakeError("Authorized review intake requires commercial_rights=true")
    declaration = str(record.get("rights_declaration") or "").strip()
    if len(declaration) < 12:
        raise IntakeError("Authorized review intake requires a rights declaration")
    if record.get("template") is True or str(record.get("record_role") or "").lower() == "template":
        raise IntakeError("Template review rows cannot enter a live demand count")
    mapped = dict(record)
    mapped["data_origin"] = AUTHORIZED_IMPORT
    mapped["evidence_class"] = "authorized_customer_review"
    mapped["is_synthetic"] = False
    mapped["source"] = record.get("source") or "authorized_import"
    return mapped


def load_survey_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [validate_survey_record(row) for row in records]


def load_authorized_reviews(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [validate_authorized_review(row) for row in records]


def classify_public_signal(record: dict[str, Any]) -> dict[str, Any]:
    """Label civic or website signals without promoting them to reviews or transactions."""
    evidence_class = str(record.get("evidence_class") or "")
    forbidden_as_review = evidence_class in {
        "civic_service_request",
        "public_permit_activity",
        "acs_household_demand_context",
        "business_formation_activity",
        "public_service_availability",
        "public_place_website",
    }
    return {
        "id": record.get("id"),
        "evidence_class": evidence_class,
        "data_origin": record.get("data_origin"),
        "is_customer_review": False if forbidden_as_review else bool(record.get("is_customer_review")),
        "is_verified_transaction": False,
        "is_stated_willingness_to_pay": False,
        "eight_tier_mapping": "unavailable",
        "note": (
            "Public civic, government, and website-availability signals are not customer reviews, "
            "stated willingness to pay, or verified transactions."
        ),
    }
