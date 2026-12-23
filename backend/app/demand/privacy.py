"""PII redaction for authorized consumer feedback."""

from __future__ import annotations

import re
from typing import Any

EMAIL_RE = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)
PHONE_RE = re.compile(r"\b(?:\+?1[-.\s]?)?(?:\(?\d{3}\)?[-.\s]?)\d{3}[-.\s]?\d{4}\b")
STREET_RE = re.compile(
    r"\b\d{1,6}\s+[A-Za-z0-9.'-]+(?:\s+[A-Za-z0-9.'-]+){0,4}\s+"
    r"(?:street|st|avenue|ave|road|rd|boulevard|blvd|drive|dr|lane|ln|way|court|ct|place|pl)\b",
    re.I,
)
PERSONAL_KEYS = (
    "reviewer_name",
    "reviewer",
    "author",
    "display_name",
    "displayName",
    "customer_name",
    "guest_name",
    "email",
    "phone",
    "guest_email",
    "guest_phone",
)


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


def redact_record(record: dict[str, Any], *, enabled: bool = True) -> tuple[dict[str, Any], dict[str, int]]:
    counts = {"emails": 0, "phones": 0, "street_addresses": 0, "personal_identifiers": 0}
    cleaned = dict(record)
    if not enabled:
        cleaned["privacy_redaction"] = {"enabled": False, "counts": counts}
        return cleaned, counts
    text_key = "text" if cleaned.get("text") is not None else "review_text"
    if cleaned.get(text_key):
        redacted, text_counts = redact_text(str(cleaned.get(text_key) or ""))
        cleaned[text_key] = redacted
        if text_key != "text":
            cleaned["text"] = redacted
        for key, value in text_counts.items():
            counts[key] += value
    for key in PERSONAL_KEYS:
        if cleaned.get(key) not in (None, ""):
            cleaned[key] = "[redacted-identifier]"
            counts["personal_identifiers"] += 1
    cleaned["privacy_redaction"] = {"enabled": True, "counts": counts}
    return cleaned, counts
