"""Deterministic aspect-based NLP classifier.

Differentiates explicit statements (quoted spans / direct phrases) from
inferred conclusions (category labels derived from those phrases).
"""

from __future__ import annotations

import re
from typing import Any

CLASSIFIER_VERSION = "lexicon-v1"

POSITIVE = {
    "great", "excellent", "amazing", "love", "friendly", "clean", "delicious",
    "recommend", "best", "fantastic", "wonderful", "perfect", "fresh", "helpful",
    "professional", "quick", "easy", "awesome", "outstanding",
}
NEGATIVE = {
    "terrible", "awful", "horrible", "rude", "dirty", "slow", "worst", "hate",
    "disappointed", "overpriced", "cold", "stale", "late", "never", "broken",
    "unprofessional", "waited", "waiting", "closed", "ignored", "poor", "bad",
    "mediocre", "crowded", "overcrowded", "expensive", "unavailable",
}

ASPECTS: dict[str, list[str]] = {
    "customer_service": ["rude", "friendly", "staff", "service", "ignored", "helpful", "attitude"],
    "pricing": ["price", "priced", "expensive", "overpriced", "cheap", "cost", "bill", "fee"],
    "quality": ["quality", "delicious", "stale", "fresh", "broken", "taste", "workmanship"],
    "wait_time": ["wait", "waited", "waiting", "slow", "line", "queue", "minutes"],
    "hours": ["hours", "closed", "open late", "late-night", "late night", "weekend", "sunday"],
    "scheduling": ["appointment", "book", "booking", "schedule", "availability", "waitlist"],
    "communication": ["call back", "callback", "never called", "no show", "communication", "texted"],
    "availability": ["couldn't find", "could not find", "no one", "hard to find", "drive", "travel"],
    "cleanliness": ["dirty", "clean", "filthy", "messy", "unsanitary"],
    "capacity": ["crowded", "overcrowded", "packed", "no equipment", "full"],
}

COMPLAINT_PATTERNS: list[tuple[str, str, str]] = [
    ("wait_time", r"\b(wait(?:ed|ing)?|long line|slow service)\b", "Long wait times"),
    ("pricing", r"\b(overpriced|too expensive|ripoff|rip-off|hidden fee)\b", "Pricing dissatisfaction"),
    ("customer_service", r"\b(rude|ignored|unprofessional|poor service)\b", "Customer service issues"),
    ("quality", r"\b(stale|cold food|poor quality|broke|broken|did a bad job)\b", "Product or service quality problems"),
    ("hours", r"\b(closed too early|closes early|not open late|limited hours|wasn't open)\b", "Limited operating hours"),
    ("scheduling", r"\b(couldn't book|could not book|no appointments|waitlist|booked out)\b", "Scheduling and availability issues"),
    ("communication", r"\b(never called|didn't call back|no.show|ghosted)\b", "Communication problems"),
    ("capacity", r"\b(overcrowded|too crowded|packed|no machines available)\b", "Capacity and crowding"),
    ("cleanliness", r"\b(dirty|filthy|unsanitary|messy)\b", "Cleanliness issues"),
    ("availability", r"\b(have to drive|had to drive|drive \d+|no .{0,20} nearby|couldn't find)\b", "Geographic availability gaps"),
]

REQUEST_PATTERNS: list[tuple[str, str]] = [
    (r"\b(i wish|wish there|wish they)\b.{0,80}", "explicit_wish"),
    (r"\b(please (add|offer|open|stay))\b.{0,80}", "explicit_request"),
    (r"\b(need more|we need|looking for|trying to find)\b.{0,80}", "unmet_search"),
    (r"\b(would love|would like|should offer|should stay open)\b.{0,80}", "preference"),
    (r"\b(late[- ]night|open later|open on sunday|weekend hours)\b.{0,40}", "hours_request"),
]

WTP_PATTERNS = [
    r"\b(would pay|happy to pay|willing to pay|pay extra|pay more)\b",
    r"\bworth (the )?(extra|money|it)\b",
    r"\$\d+",
]

INTENT_HIGH = [r"\b(need|looking for|trying to find|have to|must find)\b", r"\bwould pay\b"]
TRAVEL_RE = re.compile(
    r"(?:drive|driving|drove|travel(?:ing)?)\s+(?:about\s+)?(\d+)\s*(?:minutes|mins|min)\b",
    re.I,
)
TRAVEL_RE_ALT = re.compile(r"(\d+)\s*(?:minutes|mins|min)\s+(?:away|drive|each way)", re.I)


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", text.lower())


def _sentiment(text: str, rating: float | None) -> tuple[str, float]:
    toks = _tokens(text)
    pos = sum(1 for t in toks if t in POSITIVE)
    neg = sum(1 for t in toks if t in NEGATIVE)
    score = 0.0
    if pos or neg:
        score = (pos - neg) / max(pos + neg, 1)
    if rating is not None:
        rating_score = (rating - 3.0) / 2.0
        score = 0.55 * score + 0.45 * rating_score if (pos or neg) else rating_score
    if score > 0.15:
        label = "positive"
    elif score < -0.15:
        label = "negative"
    else:
        label = "neutral"
    return label, round(max(-1.0, min(1.0, score)), 3)


def _aspects(text: str) -> dict[str, dict[str, Any]]:
    lower = text.lower()
    found: dict[str, dict[str, Any]] = {}
    for aspect, kws in ASPECTS.items():
        hits = [kw for kw in kws if kw in lower]
        if hits:
            found[aspect] = {"keywords": hits, "mentioned": True}
    return found


def _extract_complaints(text: str) -> list[dict[str, Any]]:
    lower = text.lower()
    out = []
    for category, pattern, label in COMPLAINT_PATTERNS:
        m = re.search(pattern, lower)
        if m:
            out.append(
                {
                    "category": category,
                    "label": label,
                    "span": m.group(0),
                    "evidence_type": "explicit",
                }
            )
    return out


def _extract_requests(text: str) -> list[dict[str, Any]]:
    lower = text.lower()
    out = []
    for pattern, kind in REQUEST_PATTERNS:
        m = re.search(pattern, lower)
        if m:
            span = m.group(0).strip()
            out.append(
                {
                    "kind": kind,
                    "text": span,
                    "evidence_type": "explicit",
                }
            )
    return out


def _travel_minutes(text: str) -> int | None:
    m = TRAVEL_RE.search(text) or TRAVEL_RE_ALT.search(text)
    if m:
        try:
            return int(m.group(1))
        except ValueError:
            return None
    return None


def _wtp(text: str) -> bool:
    lower = text.lower()
    return any(re.search(p, lower) for p in WTP_PATTERNS)


def _intent(text: str, requests: list, travel: int | None) -> str:
    lower = text.lower()
    if any(re.search(p, lower) for p in INTENT_HIGH) or travel or requests:
        return "high"
    if re.search(r"\b(want|hope|maybe|considering)\b", lower):
        return "medium"
    return "low"


def classify_review(text: str, rating: float | None = None, industry: str | None = None) -> dict[str, Any]:
    sentiment, score = _sentiment(text, rating)
    aspects = _aspects(text)
    complaints = _extract_complaints(text)
    requests = _extract_requests(text)
    travel = _travel_minutes(text)
    wtp = _wtp(text)
    intent = _intent(text, requests, travel)

    unmet = []
    for req in requests:
        unmet.append(
            {
                "need": req["text"],
                "evidence_type": "explicit",
                "source": "customer_request",
            }
        )
    if travel and travel >= 20:
        unmet.append(
            {
                "need": f"Closer option (customer reports {travel} minute travel)",
                "evidence_type": "explicit",
                "source": "travel_gap",
            }
        )

    weaknesses = []
    for c in complaints:
        weaknesses.append(
            {
                "category": c["category"],
                "label": c["label"],
                "evidence_type": "explicit",
            }
        )

    explicit_statements = []
    for c in complaints:
        explicit_statements.append({"type": "complaint", "text": c["span"], "category": c["category"]})
    for r in requests:
        explicit_statements.append({"type": "request", "text": r["text"], "kind": r["kind"]})
    if travel:
        explicit_statements.append({"type": "travel", "text": f"{travel} minutes", "minutes": travel})
    if wtp:
        explicit_statements.append({"type": "willingness_to_pay", "text": "willingness-to-pay language detected"})

    inferred = []
    if complaints and sentiment == "negative":
        inferred.append(
            {
                "type": "dissatisfaction",
                "text": "Review language and rating indicate customer dissatisfaction.",
                "evidence_type": "inferred",
            }
        )
    if travel and travel >= 20:
        inferred.append(
            {
                "type": "geographic_gap",
                "text": "Travel-time language suggests a local supply gap.",
                "evidence_type": "inferred",
            }
        )
    if requests:
        inferred.append(
            {
                "type": "unmet_demand",
                "text": "Explicit request language indicates unmet demand.",
                "evidence_type": "inferred",
            }
        )
    if wtp:
        inferred.append(
            {
                "type": "willingness_to_pay",
                "text": "Customer language indicates willingness to pay for a better option.",
                "evidence_type": "inferred",
            }
        )

    return {
        "sentiment": sentiment,
        "sentiment_score": score,
        "aspects": aspects,
        "complaints": complaints,
        "requests": requests,
        "unmet_needs": unmet,
        "purchase_intent": intent,
        "willingness_to_pay": wtp,
        "travel_minutes": travel,
        "competitor_weaknesses": weaknesses,
        "explicit_statements": explicit_statements,
        "inferred_conclusions": inferred,
        "classifier_version": CLASSIFIER_VERSION,
        "industry_hint": industry,
    }
