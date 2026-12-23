"""Strict transaction verification for consumer feedback.

Self-reported purchases, survey answers, manually entered IDs, and ordinary
external record IDs never qualify as verified purchases. User-supplied trusted
source labels and fabricated processor metadata are also insufficient.
"""

from __future__ import annotations

import math
from typing import Any

from app.demand.timestamps import normalize_timestamp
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
ATTESTATION_FLAG = "server_transaction_attestation"
ATTESTATION_CHANNEL_KEY = "attestation_channel"
ATTESTATION_CHANNEL = "authenticated_commerce_connector"
UNTRUSTED_ATTESTATION_KEYS = (
    ATTESTATION_FLAG,
    ATTESTATION_CHANNEL_KEY,
    "server_attested",
    "connector_authenticated",
)


def _positive_amount(value: Any) -> float | None:
    if isinstance(value, bool) or value in (None, ""):
        return None
    if isinstance(value, str):
        text = value.strip().replace("$", "")
        if not text:
            return None
        try:
            amount = float(text)
        except ValueError:
            return None
    elif isinstance(value, (int, float)):
        amount = float(value)
    else:
        return None
    if not math.isfinite(amount) or amount <= 0:
        return None
    return amount


def strict_repeat_count(value: Any) -> int | None:
    """Accept only a real integer (or integer digit string) of at least 2."""
    if isinstance(value, bool) or value in (None, ""):
        return None
    if isinstance(value, int):
        return value if value >= 2 else None
    if isinstance(value, str):
        text = value.strip()
        if text.isdigit():
            count = int(text)
            return count if count >= 2 else None
        return None
    return None


def strip_untrusted_transaction_claims(record: dict[str, Any]) -> dict[str, Any]:
    """Remove client-supplied attestation and demote unverified processor claims."""
    cleaned = dict(record)
    for key in UNTRUSTED_ATTESTATION_KEYS:
        cleaned.pop(key, None)
    raw = cleaned.get("verified_transaction")
    if isinstance(raw, dict):
        claim = dict(raw)
        claim["verified"] = False
        claim["client_supplied"] = True
        cleaned["verified_transaction"] = claim
        cleaned["self_reported_transaction_claim"] = claim
    provenance = cleaned.get("provenance")
    if isinstance(provenance, dict):
        provenance = dict(provenance)
        for key in UNTRUSTED_ATTESTATION_KEYS:
            provenance.pop(key, None)
        cleaned["provenance"] = provenance
    return cleaned


def attest_server_transaction(
    record: dict[str, Any],
    transaction: dict[str, Any],
    *,
    connector_authenticated: bool,
) -> dict[str, Any]:
    """Attach server-side transaction provenance.

    This helper is the only path that may set the attestation flag. Callers must
    pass connector_authenticated=True from an authenticated server-side commerce
    or payment connector. Untrusted uploads and surveys must never call it.
    """
    if connector_authenticated is not True:
        raise ValueError("transaction attestation requires an authenticated server-side connector")
    attested = dict(record)
    attested["verified_transaction"] = dict(transaction)
    attested[ATTESTATION_FLAG] = True
    attested[ATTESTATION_CHANNEL_KEY] = ATTESTATION_CHANNEL
    return attested


def _server_attested(record: dict[str, Any]) -> bool:
    if record.get(ATTESTATION_FLAG) is not True:
        return False
    if record.get(ATTESTATION_CHANNEL_KEY) != ATTESTATION_CHANNEL:
        return False
    if str(record.get("evidence_class") or "") in SELF_REPORTED_CLASSES:
        return False
    if str(record.get("connector") or "") == "first_party_survey":
        return False
    return True


def trusted_transaction_record(record: dict[str, Any], *, repeat: bool = False) -> dict[str, Any] | None:
    """Return a scoring-ready verified transaction, or None."""
    if not _server_attested(record):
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
    timestamp = normalize_timestamp(raw.get("timestamp") or raw.get("paid_at") or raw.get("ordered_at"))
    if amount is None or currency is None or len(currency) != 3 or timestamp is None:
        return None
    verified = {
        "verified": True,
        "provenance_source": source,
        "transaction_id": transaction_id,
        "processor_reference": processor_ref,
        "amount": amount,
        "currency": currency.upper(),
        "timestamp": timestamp,
    }
    if repeat:
        count_n = strict_repeat_count(raw.get("repeat_count"))
        if count_n is None:
            return None
        verified["repeat_count"] = count_n
    if not _valid_transaction_record(verified, repeat=repeat):
        return None
    return verified


def self_reported_purchase(record: dict[str, Any]) -> bool:
    value = record.get("verified_purchase")
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "y"}
