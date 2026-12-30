"""PII redaction for authorized consumer feedback."""

from __future__ import annotations

import hashlib
import hmac
import re
from typing import Any

from app.config import get_settings

EMAIL_RE = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)
PHONE_RE = re.compile(r"\b(?:\+?1[-.\s]?)?(?:\(?\d{3}\)?[-.\s]?)\d{3}[-.\s]?\d{4}\b")
STREET_RE = re.compile(
    r"\b\d{1,6}\s+[A-Za-z0-9.'-]+(?:\s+[A-Za-z0-9.'-]+){0,4}\s+"
    r"(?:street|st|avenue|ave|road|rd|boulevard|blvd|drive|dr|lane|ln|way|court|ct|place|pl)\b",
    re.I,
)
PERSONAL_KEYS = {
    "reviewer_name",
    "reviewer",
    "author",
    "display_name",
    "displayname",
    "customer_name",
    "guest_name",
    "name",
    "full_name",
    "first_name",
    "last_name",
    "email",
    "phone",
    "guest_email",
    "guest_phone",
    "profile_url",
    "profilephotourl",
    "profile_photo_url",
}
PRESERVE_KEYS = {
    "id",
    "external_id",
    "review_id",
    "feedback_id",
    "content_hash",
    "transaction_id",
    "processor_reference",
    "payment_reference",
    "order_processor_reference",
    "survey_id",
    "org_id",
    "overture_id",
}
TEXT_KEYS = {
    "text",
    "review_text",
    "body",
    "comment",
    "comments",
    "notes",
    "raw_text",
    "message",
    "feedback",
}


def redact_text(text: str) -> tuple[str, dict[str, int]]:
    counts = {"emails": 0, "phones": 0, "street_addresses": 0}
    redacted = text or ""

    def _email(match: re.Match[str]) -> str:
        counts["emails"] += 1
        return "[redacted-email]"

    def _phone(match: re.Match[str]) -> str:
        counts["phones"] += 1
        return "[redacted-phone]"

    def _street(match: re.Match[str]) -> str:
        counts["street_addresses"] += 1
        return "[redacted-address]"

    redacted = EMAIL_RE.sub(_email, redacted)
    redacted = PHONE_RE.sub(_phone, redacted)
    redacted = STREET_RE.sub(_street, redacted)
    return redacted, counts


def _add_counts(total: dict[str, int], extra: dict[str, int]) -> None:
    for key, value in extra.items():
        total[key] = total.get(key, 0) + value


def _redact_value(value: Any, counts: dict[str, int], *, key: str | None = None) -> Any:
    key_l = (key or "").strip().lower()
    if key_l in PERSONAL_KEYS and value not in (None, ""):
        counts["personal_identifiers"] = counts.get("personal_identifiers", 0) + 1
        if isinstance(value, dict):
            return {child_key: _redact_value(child, counts, key=child_key) for child_key, child in value.items()} | {
                "_redacted": True
            }
        return "[redacted-identifier]"
    if isinstance(value, dict):
        return {child_key: _redact_value(child, counts, key=str(child_key)) for child_key, child in value.items()}
    if isinstance(value, list):
        return [_redact_value(item, counts, key=key) for item in value]
    if isinstance(value, str):
        if key_l in PRESERVE_KEYS:
            # Keep opaque IDs intact, but do not store contact details placed in ID fields.
            if EMAIL_RE.search(value) or PHONE_RE.fullmatch(value.strip()) or STREET_RE.search(value):
                if EMAIL_RE.search(value):
                    counts["emails"] = counts.get("emails", 0) + 1
                elif PHONE_RE.fullmatch(value.strip()):
                    counts["phones"] = counts.get("phones", 0) + 1
                else:
                    counts["street_addresses"] = counts.get("street_addresses", 0) + 1
                digest = keyed_digest(value)
                return f"[redacted-identifier:{digest}]"
            return value
        redacted, text_counts = redact_text(value)
        _add_counts(counts, text_counts)
        return redacted
    return value


def keyed_digest(value: str, *, length: int | None = 16) -> str:
    secret = get_settings().secret_key.encode("utf-8")
    digest = hmac.new(secret, str(value).encode("utf-8"), hashlib.sha256).hexdigest()
    return digest if length is None else digest[:length]


def legacy_redact_contact_identifiers(record: dict[str, Any]) -> dict[str, Any]:
    """Reproduce the pre-digest identifier redaction used by earlier stored hashes."""
    cleaned = dict(record)
    for key, value in list(cleaned.items()):
        key_l = str(key).strip().lower()
        if key_l in PRESERVE_KEYS and isinstance(value, str):
            if EMAIL_RE.search(value) or PHONE_RE.fullmatch(value.strip()) or STREET_RE.search(value):
                redacted, _counts = redact_text(value)
                cleaned[key] = redacted
        elif isinstance(value, str) and key_l not in PRESERVE_KEYS:
            redacted, _counts = redact_text(value)
            cleaned[key] = redacted
        elif isinstance(value, dict):
            cleaned[key] = legacy_redact_contact_identifiers(value)
        elif isinstance(value, list):
            cleaned[key] = [
                legacy_redact_contact_identifiers(item) if isinstance(item, dict) else item for item in value
            ]
    if cleaned.get("text") and not cleaned.get("review_text"):
        cleaned["review_text"] = cleaned["text"]
    elif cleaned.get("review_text") and not cleaned.get("text"):
        cleaned["text"] = cleaned["review_text"]
    elif cleaned.get("text") and cleaned.get("review_text") and cleaned.get("text") != cleaned.get("review_text"):
        cleaned["review_text"] = cleaned["text"]
    return cleaned


def redact_record(record: dict[str, Any], *, enabled: bool = True) -> tuple[dict[str, Any], dict[str, int]]:
    counts = {"emails": 0, "phones": 0, "street_addresses": 0, "personal_identifiers": 0}
    if not enabled:
        cleaned = dict(record)
        cleaned["privacy_redaction"] = {"enabled": False, "counts": counts}
        return cleaned, counts
    cleaned = _redact_value(dict(record), counts)
    if not isinstance(cleaned, dict):
        cleaned = dict(record)
    # Keep duplicate text fields aligned after recursive redaction.
    if cleaned.get("text") and not cleaned.get("review_text"):
        cleaned["review_text"] = cleaned["text"]
    elif cleaned.get("review_text") and not cleaned.get("text"):
        cleaned["text"] = cleaned["review_text"]
    elif cleaned.get("text") and cleaned.get("review_text") and cleaned.get("text") != cleaned.get("review_text"):
        # Prefer the already-redacted canonical text for both copies.
        cleaned["review_text"] = cleaned["text"]
    cleaned["privacy_redaction"] = {"enabled": True, "counts": counts}
    return cleaned, counts
