"""Zero-cost authorized ingestion connectors for merchant exports and surveys."""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from typing import Any

from app.demand.classify import classify_consumer_record
from app.demand.mapping import suggest_mapping
from app.demand.parsers import map_rows, parse_bytes
from app.demand.privacy import keyed_digest, legacy_redact_contact_identifiers, redact_record
from app.demand.timestamps import legacy_timestamp_was_discarded, normalize_timestamp
from app.demand.transactions import strip_untrusted_transaction_claims
from app.engine.licensing import AUTHORIZED_IMPORT, commercial_eligibility

CONNECTORS = {
    "google_business_profile_takeout": "Authorized Google Business Profile / Takeout export for listings the merchant owns or manages.",
    "square_feedback_csv": "Square Dashboard customer-feedback CSV export.",
    "shopify_reviews_csv": "Merchant-exported Shopify or reviews-app CSV.",
    "toast_guest_feedback": "Toast Guest Feedback report export.",
    "generic_merchant_export": "Generic authorized merchant CSV, JSON, or spreadsheet.",
    "first_party_survey": "First-party survey responses collected by the founder or merchant.",
}


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def normalize_text(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip().lower())


def dedupe_material(record: dict[str, Any], *, stamp: str | None = None) -> str:
    external = str(record.get("external_id") or "").strip()
    text = normalize_text(record.get("text") or record.get("review_text"))
    if stamp is None:
        stamp = normalize_timestamp(record.get("date") or record.get("reviewed_at") or record.get("collected_at")) or ""
    return f"{external}|{text}|{stamp}"


def dedupe_key(record: dict[str, Any], *, stamp: str | None = None) -> str:
    return hashlib.sha256(dedupe_material(record, stamp=stamp).encode("utf-8")).hexdigest()


def stored_content_hash(record: dict[str, Any], *, stamp: str | None = None) -> str:
    return keyed_digest(dedupe_material(record, stamp=stamp), length=None)


def dedupe_match_keys(record: dict[str, Any], *, raw_stamp: Any = None) -> set[str]:
    keys = {
        stored_content_hash(record),
        dedupe_key(record),
    }
    redacted, _counts = redact_record(dict(record), enabled=True)
    keys.add(dedupe_key(redacted))
    if raw_stamp not in (None, ""):
        keys.add(stored_content_hash(record, stamp=str(raw_stamp)))
        keys.add(dedupe_key(record, stamp=str(raw_stamp)))
        keys.add(dedupe_key(redacted, stamp=str(raw_stamp)))
    return {key for key in keys if key}


def discarded_timestamp_match_keys(record: dict[str, Any], *, raw_stamp: Any = None) -> set[str]:
    # Earlier ingest stored pre-2001 epochs as missing dates and hashed an empty stamp.
    # Use these only against previously stored rows, never for intra-batch dedupe.
    if not legacy_timestamp_was_discarded(raw_stamp):
        return set()
    redacted, _counts = redact_record(dict(record), enabled=True)
    keys = {
        stored_content_hash(record, stamp=""),
        dedupe_key(record, stamp=""),
        dedupe_key(redacted, stamp=""),
    }
    return {key for key in keys if key}


def legacy_dedupe_match_keys(record: dict[str, Any], *, raw_stamp: Any = None) -> set[str]:
    # Older stored hashes collapsed contact IDs to tokens such as [redacted-email].
    # Use these only against previously stored rows, never for intra-batch dedupe.
    legacy = legacy_redact_contact_identifiers(record)
    keys = {dedupe_key(legacy)}
    if raw_stamp not in (None, ""):
        keys.add(dedupe_key(legacy, stamp=str(raw_stamp)))
    if legacy_timestamp_was_discarded(raw_stamp):
        keys.add(dedupe_key(legacy, stamp=""))
    return {key for key in keys if key}


def rights_declaration_valid(declaration: dict[str, Any] | None) -> bool:
    if not isinstance(declaration, dict):
        return False
    required_true = (
        "rights_holder_attestation",
        "commercial_processing_permitted",
        "ai_analysis_permitted",
    )
    if any(declaration.get(key) is not True for key in required_true):
        return False
    if not str(declaration.get("legal_basis") or "").strip():
        return False
    if not str(declaration.get("declarant_name") or "").strip():
        return False
    if not str(declaration.get("declarant_organization") or "").strip():
        return False
    if not str(declaration.get("declared_at") or "").strip():
        return False
    return True


def detect_connector(filename: str, rows: list[dict[str, Any]], explicit: str | None = None) -> str:
    if explicit in CONNECTORS:
        return explicit
    name = (filename or "").lower()
    keys = {str(key).lower() for row in rows[:3] for key in row.keys()}
    if "starrating" in keys or "createtime" in keys or "google business profile" in name or name.endswith("reviews.json"):
        return "google_business_profile_takeout"
    if "guest email" in keys or "guest phone" in keys or "toast" in name:
        return "toast_guest_feedback"
    if "product_handle" in keys or "shopify" in name:
        return "shopify_reviews_csv"
    if "square" in name or "feedback" in name:
        return "square_feedback_csv"
    return "generic_merchant_export"


def ingest_authorized_export(
    raw: bytes,
    filename: str,
    *,
    mapping: dict[str, str | None] | None = None,
    rights_declaration: dict[str, Any] | None = None,
    connector: str | None = None,
    redact_pii: bool = True,
    existing_hashes: set[str] | None = None,
) -> dict[str, Any]:
    rows = parse_bytes(raw, filename)
    detected = detect_connector(filename, rows, connector)
    mapped = map_rows(rows, mapping)
    date_unmapped = mapping is not None and "date" in mapping and mapping.get("date") in (None, "")
    declaration_ok = rights_declaration_valid(rights_declaration)
    seen = set(existing_hashes or [])
    accepted: list[dict[str, Any]] = []
    duplicates = 0
    redaction_totals = {"emails": 0, "phones": 0, "street_addresses": 0, "personal_identifiers": 0}
    ineligible = 0
    for row in mapped:
        text = row.get("text")
        if text in (None, ""):
            continue
        raw_stamp = row.get("date") if date_unmapped else (row.get("date") or row.get("reviewed_at") or row.get("collected_at"))
        stamp = None if date_unmapped else normalize_timestamp(raw_stamp)
        record = {
            **row,
            "text": str(text),
            "review_text": str(text),
            "date": stamp,
            "reviewed_at": stamp,
            "lat": row.get("latitude"),
            "lng": row.get("longitude"),
            "zip_code": row.get("postal_code"),
            "industry": row.get("category"),
            "source": detected,
            "source_platform": row.get("source_platform") or detected,
            "data_origin": AUTHORIZED_IMPORT,
            "evidence_class": "authorized_customer_review" if detected != "first_party_survey" else "first_party_survey",
            "is_synthetic": False,
            "is_customer_review": detected != "first_party_survey",
            "connector": detected,
            "provenance": {
                "connector": detected,
                "filename": filename,
                "ingested_at": _utcnow(),
                "zero_cost": True,
            },
            "rights_declaration": rights_declaration or {},
            "commercial_rights": declaration_ok,
            "ai_analysis_permitted": bool((rights_declaration or {}).get("ai_analysis_permitted") is True),
        }
        record = strip_untrusted_transaction_claims(record)
        pre_redaction = dict(record)
        match_keys = dedupe_match_keys(pre_redaction, raw_stamp=raw_stamp)
        discarded_keys = discarded_timestamp_match_keys(pre_redaction, raw_stamp=raw_stamp)
        legacy_keys = legacy_dedupe_match_keys(pre_redaction, raw_stamp=raw_stamp)
        record, counts = redact_record(record, enabled=redact_pii)
        for key_name, value in counts.items():
            redaction_totals[key_name] = redaction_totals.get(key_name, 0) + value
        record["content_hash"] = stored_content_hash(pre_redaction)
        stored = existing_hashes or set()
        if match_keys.intersection(seen) or discarded_keys.intersection(stored) or legacy_keys.intersection(stored):
            duplicates += 1
            continue
        seen.update(match_keys)
        eligible, reason = commercial_eligibility(record)
        record["commercially_eligible"] = eligible
        record["commercial_eligibility_reason"] = reason
        if not eligible:
            ineligible += 1
        record["consumer_classification"] = classify_consumer_record(record)
        accepted.append(record)
    return {
        "connector": detected,
        "filename": filename,
        "inspected_rows": len(rows),
        "accepted_records": accepted,
        "accepted_count": len(accepted),
        "duplicate_count": duplicates,
        "commercially_ineligible_count": ineligible,
        "rights_declaration_valid": declaration_ok,
        "privacy_redaction_counts": redaction_totals,
        "suggested_mapping": mapping or suggest_mapping(sorted({key for row in rows for key in row.keys()})),
        "zero_cost": True,
    }


def ingest_survey_response(record: dict[str, Any], *, redact_pii: bool = True) -> dict[str, Any]:
    payload = strip_untrusted_transaction_claims(dict(record))
    payload["data_origin"] = AUTHORIZED_IMPORT
    payload["evidence_class"] = "first_party_survey"
    payload["is_synthetic"] = False
    payload["is_customer_review"] = False
    payload["connector"] = "first_party_survey"
    payload["source"] = "first_party_survey"
    stamp = normalize_timestamp(payload.get("collected_at") or payload.get("date") or payload.get("reviewed_at"))
    if stamp is not None:
        payload["collected_at"] = stamp
        payload["reviewed_at"] = stamp
    elif payload.get("collected_at") not in (None, ""):
        payload["collected_at"] = None
    payload["commercial_rights"] = bool(payload.get("consent_to_analyze") and payload.get("commercial_rights"))
    payload, counts = redact_record(payload, enabled=redact_pii)
    eligible, reason = commercial_eligibility(payload)
    payload["commercially_eligible"] = eligible
    payload["commercial_eligibility_reason"] = reason
    payload["privacy_redaction_counts"] = counts
    payload["content_hash"] = dedupe_key(payload)
    payload["consumer_classification"] = classify_consumer_record(payload)
    payload["provenance"] = {
        "connector": "first_party_survey",
        "ingested_at": _utcnow(),
        "distribution": "manual_founder_controlled",
        "automated_outreach": False,
    }
    return payload
