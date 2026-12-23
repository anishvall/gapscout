"""Strict transaction verification for consumer feedback.

Self-reported purchases, survey answers, manually entered IDs, and ordinary
external record IDs never qualify as verified purchases.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from app.intelligence.scoring_v2 import _clean_evidence_token, _valid_transaction_record

TRUSTED_TRANSACTION_SOURCES = {
    "square_pos",
    "shopify_orders",
    "toast_pos",
    "stripe",
    "commerce_platform_export",
    "payment_processor_export",
}

SELF_REPORTED_CLASSES = {"first_party_survey"}
REJECTED_ID_FIELDS = ("external_id", "review_id", "id", "content_hash", "feedback_id")


def _parse_timestamp(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip().replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def _positive_amount(value: Any) -> float | None:
    if isinstance(value, bool) or value in (None, ""):
        return None
    try:
        amount = float(value)
    except (TypeError, ValueError):
        return None
    if amount <= 0:
        return None
    return amount


def trusted_transaction_record(record: dict[str, Any], *, repeat: bool = False) -> dict[str, Any] | None:
    """Return a scoring-ready verified transaction, or None."""
    if str(record.get("evidence_class") or "") in SELF_REPORTED_CLASSES:
        return None
    if str(record.get("connector") or "") == "first_party_survey":
        return None
    raw = record.get("verified_transaction")
    if not isinstance(raw, dict):
        return None
    if raw.get("verified") is not True:
        return None
    source = _clean_evidence_token(raw.get("provenance_source"))
    if source is None or source not in TRUSTED_TRANSACTION_SOURCES:
        return None
    processor_ref = _clean_evidence_token(
        raw.get("processor_reference") or raw.get("payment_reference") or raw.get("order_processor_reference")
    )
    if processor_ref is None:
        return None
    ordinary_ids = {
        str(record.get(field)).strip()
        for field in REJECTED_ID_FIELDS
        if record.get(field) not in (None, "")
    }
    if processor_ref in ordinary_ids:
        return None
    transaction_id = _clean_evidence_token(raw.get("transaction_id"))
    if transaction_id is None or transaction_id in ordinary_ids:
        return None
    amount = _positive_amount(raw.get("amount"))
    currency = _clean_evidence_token(raw.get("currency"))
    timestamp = _parse_timestamp(raw.get("timestamp") or raw.get("paid_at") or raw.get("ordered_at"))
    if amount is None or currency is None or len(currency) != 3 or timestamp is None:
        return None
    verified = {
        "verified": True,
        "provenance_source": source,
        "transaction_id": transaction_id,
        "processor_reference": processor_ref,
        "amount": amount,
        "currency": currency.upper(),
        "timestamp": timestamp.isoformat(),
    }
    if repeat:
        count = raw.get("repeat_count")
        if not isinstance(count, int) or isinstance(count, bool) or count < 2:
            return None
        verified["repeat_count"] = count
    if not _valid_transaction_record(verified, repeat=repeat):
        return None
    return verified


def self_reported_purchase(record: dict[str, Any]) -> bool:
    value = record.get("verified_purchase")
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "y"}
