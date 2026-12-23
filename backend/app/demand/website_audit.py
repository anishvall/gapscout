"""Adapter B — robots.txt-respecting public website service-availability audit."""

from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from typing import Any, Callable
from urllib.parse import urljoin, urlparse

from app.demand.http import MAX_BYTES, RateLimiter, http_get, load_robots, robots_decision_for_url
from app.demand.licenses import license_block
from app.geo import INDUSTRIES

BOOKING_HINTS = (
    "booking",
    "book now",
    "book online",
    "book appointment",
    "appointment",
    "reserve",
    "reservation",
    "order online",
    "order-online",
    "schedule appointment",
    "schedule online",
)
BOOKING_PATTERN = re.compile(
    r"\b(?:booking|book(?:\s+(?:now|online|appointment))?|appointments?|reserv(?:e|ation)|order[\s-]?online|schedule(?:\s+(?:appointment|online))?)\b",
    re.IGNORECASE,
)
SOCIAL_HOST_MARKERS = ("facebook.com", "fb.com", "instagram.com", "twitter.com", "x.com", "linkedin.com")
SERVICE_HINTS = (
    "delivery",
    "takeout",
    "take-out",
    "mobile service",
    "we come to you",
    "weekend",
    "open late",
    "24 hour",
    "24-hour",
)
UNAVAILABLE = "unavailable"


class _HomepageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[tuple[str, str]] = []
        self.json_ld: list[str] = []
        self._in_ld = False
        self._ld_chunks: list[str] = []
        self._in_title = False
        self.title = ""
        self.text_chunks: list[str] = []
        self._capture_text = False
        self._skip = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = {k: (v or "") for k, v in attrs}
        if tag in {"script", "style", "noscript"}:
            self._skip = True
        if tag == "script" and "ld+json" in (attr.get("type") or "").lower():
            self._in_ld = True
            self._ld_chunks = []
            self._skip = False
        if tag == "a" and attr.get("href"):
            self.links.append((attr.get("href") or "", attr.get("aria-label") or ""))
        if tag == "title":
            self._in_title = True
        if tag in {"p", "li", "h1", "h2", "h3", "span", "div"}:
            self._capture_text = True

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "noscript"}:
            self._skip = False
        if tag == "script" and self._in_ld:
            self.json_ld.append("".join(self._ld_chunks))
            self._in_ld = False
        if tag == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._in_ld:
            self._ld_chunks.append(data)
            return
        if self._in_title:
            self.title += data
        if self._skip:
            return
        if self._capture_text and data.strip():
            self.text_chunks.append(data.strip())


def _walk_json(node: Any) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    if isinstance(node, dict):
        found.append(node)
        for value in node.values():
            found.extend(_walk_json(value))
    elif isinstance(node, list):
        for item in node:
            found.extend(_walk_json(item))
    return found


def extract_opening_hours(json_ld_blocks: list[str]) -> dict[str, Any]:
    hours: list[str] = []
    for block in json_ld_blocks:
        try:
            payload = json.loads(block)
        except json.JSONDecodeError:
            continue
        for node in _walk_json(payload):
            for key in ("openingHours", "openingHoursSpecification"):
                value = node.get(key)
                if not value:
                    continue
                if isinstance(value, str):
                    hours.append(value)
                elif isinstance(value, list):
                    for item in value:
                        hours.append(json.dumps(item, sort_keys=True) if isinstance(item, dict) else str(item))
                elif isinstance(value, dict):
                    hours.append(json.dumps(value, sort_keys=True))
    if not hours:
        return {"status": UNAVAILABLE, "values": [], "weekend_mentioned": UNAVAILABLE, "evening_mentioned": UNAVAILABLE}
    joined = " ".join(hours).lower()
    weekend = bool(
        re.search(r"\b(?:sa|su|sat|sun|saturday|sunday|weekend)\b", joined)
        or re.search(r'"dayofweek"\s*:\s*"[^"]*(?:saturday|sunday)', joined)
    )
    evening = bool(re.search(r"(1[7-9]|2[0-3]):[0-5][0-9]", joined) or "evening" in joined or "late" in joined)
    return {
        "status": "published",
        "values": hours[:12],
        "weekend_mentioned": weekend,
        "evening_mentioned": evening,
    }


def _is_social_href(href: str) -> bool:
    host = urlparse(href).netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    return any(host == marker or host.endswith("." + marker) for marker in SOCIAL_HOST_MARKERS)


OBSERVATION_STATES = (
    "confirmed_service_availability",
    "published_information_detected",
    "information_not_observed",
    "website_unreachable",
    "automated_access_prohibited",
    "service_explicitly_unavailable",
)


def classify_website_observation(audit: dict[str, Any]) -> dict[str, Any]:
    """Map a homepage audit onto honest observation states.

    Absence of a detected signal is information_not_observed, never a confirmed
    missing capability.
    """
    skip = str(audit.get("skip_reason") or "")
    robots = audit.get("robots") or {}
    robots_status = robots.get("status")
    if skip == "robots_disallowed" or (
        robots.get("allowed") is False and robots.get("fetched") and robots_status == 200
    ):
        access_state = "automated_access_prohibited"
    elif (
        skip in {"robots_fetch_failed", "invalid_url"}
        or skip.startswith("fetch_failed")
        or skip.startswith("http_")
        or (isinstance(robots_status, int) and robots_status >= 400 and robots_status != 404)
    ):
        access_state = "website_unreachable"
    elif not audit.get("reachable"):
        access_state = "website_unreachable"
    else:
        access_state = None

    booking = audit.get("online_booking") or {}
    hours = audit.get("opening_hours") or {}
    keywords = audit.get("service_keywords") or {}
    booking_state = "information_not_observed"
    hours_state = "information_not_observed"
    weekend_state = "information_not_observed"
    if access_state:
        booking_state = access_state
        hours_state = access_state
        weekend_state = access_state
    else:
        if booking.get("status") == "published":
            booking_state = "confirmed_service_availability" if booking.get("links") else "published_information_detected"
        if hours.get("status") == "published":
            hours_state = "published_information_detected"
            if hours.get("weekend_mentioned") is True:
                weekend_state = "published_information_detected"
        if keywords.get("status") == "published" and booking_state == "information_not_observed":
            booking_state = booking_state

    overall = access_state or (
        "confirmed_service_availability"
        if booking_state == "confirmed_service_availability"
        else "published_information_detected"
        if "published_information_detected" in {booking_state, hours_state, weekend_state}
        or keywords.get("status") == "published"
        else "information_not_observed"
    )
    return {
        "observation_state": overall,
        "booking_observation": booking_state,
        "hours_observation": hours_state,
        "weekend_hours_observation": weekend_state,
        "confirmed_weakness": False,
        "note": (
            "Missing homepage detections are information_not_observed, website_unreachable, "
            "or automated_access_prohibited. They are not confirmed absent capabilities."
        ),
    }


def extract_booking_links(base_url: str, links: list[tuple[str, str]], page_text: str) -> dict[str, Any]:
    hits = []
    for href, label in links:
        if _is_social_href(urljoin(base_url, href)):
            continue
        blob = f"{href} {label}"
        if BOOKING_PATTERN.search(blob):
            hits.append(urljoin(base_url, href))
    text_hit = bool(BOOKING_PATTERN.search(page_text or ""))
    if not hits and not text_hit:
        return {"status": UNAVAILABLE, "links": []}
    return {"status": "published" if hits or text_hit else UNAVAILABLE, "links": hits[:8], "text_mention": text_hit}


def extract_service_keywords(page_text: str, industry: str | None) -> dict[str, Any]:
    text = page_text.lower()
    industry_keywords = list((INDUSTRIES.get(industry or "") or {}).get("keywords") or [])
    found = [kw for kw in industry_keywords if kw in text]
    extra = [hint for hint in SERVICE_HINTS if hint in text]
    if not found and not extra:
        return {"status": UNAVAILABLE, "industry_keywords": [], "service_hints": []}
    return {"status": "published", "industry_keywords": found, "service_hints": extra}


def audit_homepage(
    url: str,
    *,
    industry: str | None = None,
    fetcher: Callable[..., tuple[int, str, bytes]] | None = None,
    robots_loader: Callable[..., dict[str, Any]] | None = None,
    timeout: int = 12,
) -> dict[str, Any]:
    license_info = license_block("public_website_audit")
    parsed = urlparse(url)
    result: dict[str, Any] = {
        "url": url,
        "industry": industry,
        "evidence_class": "public_service_availability",
        "data_origin": "real_public",
        "commercial_rights": True,
        "is_customer_review": False,
        "is_verified_transaction": False,
        "license": license_info["license"],
        "http_status": None,
        "reachable": False,
        "robots": {},
        "online_booking": {"status": UNAVAILABLE, "links": []},
        "opening_hours": {"status": UNAVAILABLE, "values": []},
        "service_keywords": {"status": UNAVAILABLE, "industry_keywords": [], "service_hints": []},
        "title": UNAVAILABLE,
        "limitation": "Missing homepage fields are marked unavailable. Capabilities are never inferred.",
    }
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        result["skip_reason"] = "invalid_url"
        result.update(classify_website_observation(result))
        return result
    try:
        robots = (robots_loader or load_robots)(url)
    except Exception as exc:  # noqa: BLE001
        result["robots"] = {"allowed": False, "reason": f"robots.txt fetch failed: {exc}"}
        result["skip_reason"] = "robots_fetch_failed"
        result.update(classify_website_observation(result))
        return result
    result["robots"] = {k: robots.get(k) for k in ("robots_url", "fetched", "status", "allowed", "reason")}
    if not robots.get("allowed"):
        robots_status = robots.get("status")
        if robots.get("fetched") and robots_status == 200:
            result["skip_reason"] = "robots_disallowed"
        else:
            result["skip_reason"] = "robots_fetch_failed"
        result["reachable"] = False
        result.update(classify_website_observation(result))
        return result
    fetch = fetcher or http_get
    try:
        status, content_type, body = fetch(url, timeout=timeout, max_bytes=MAX_BYTES)
    except TypeError:
        try:
            status, content_type, body = fetch(url, timeout=timeout)
        except Exception as exc:  # noqa: BLE001
            result["skip_reason"] = f"fetch_failed:{exc}"
            result.update(classify_website_observation(result))
            return result
    except Exception as exc:  # noqa: BLE001
        result["skip_reason"] = f"fetch_failed:{exc}"
        result.update(classify_website_observation(result))
        return result
    result["http_status"] = status
    result["content_type"] = content_type
    result["reachable"] = 200 <= int(status) < 400
    if not result["reachable"]:
        result["skip_reason"] = f"http_{status}"
        result.update(classify_website_observation(result))
        return result
    html = body.decode("utf-8", errors="replace") if isinstance(body, (bytes, bytearray)) else str(body)
    parser = _HomepageParser()
    try:
        parser.feed(html)
    except Exception:
        parser = _HomepageParser()
    page_text = " ".join(parser.text_chunks)[:20000]
    result["title"] = parser.title.strip() or UNAVAILABLE
    result["opening_hours"] = extract_opening_hours(parser.json_ld)
    result["online_booking"] = extract_booking_links(url, parser.links, page_text)
    result["service_keywords"] = extract_service_keywords(page_text + " " + parser.title, industry)
    result["json_ld_blocks"] = len(parser.json_ld)
    result.update(classify_website_observation(result))
    return result


def select_audit_sample(places: list[dict[str, Any]], *, per_industry: int = 5, limit: int = 50) -> list[dict[str, Any]]:
    chosen: list[dict[str, Any]] = []
    counts: dict[str, int] = {}
    for place in places:
        industry = place.get("industry") or "unclassified"
        if counts.get(industry, 0) >= per_industry:
            continue
        website = place.get("website")
        if not website:
            continue
        chosen.append(place)
        counts[industry] = counts.get(industry, 0) + 1
        if len(chosen) >= limit:
            break
    return chosen


def audit_sample(
    places: list[dict[str, Any]],
    *,
    limiter: RateLimiter | None = None,
    auditor: Callable[..., dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    wait = limiter or RateLimiter(1.0)
    run = auditor or audit_homepage
    robots_cache: dict[str, dict[str, Any]] = {}

    def cached_robots(url: str) -> dict[str, Any]:
        parsed = urlparse(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        if origin not in robots_cache:
            wait.wait()
            robots_cache[origin] = load_robots(url)
        return robots_decision_for_url(url, robots_cache[origin])

    out = []
    for place in places:
        wait.wait()
        if auditor is None:
            audit = audit_homepage(place["website"], industry=place.get("industry"), robots_loader=cached_robots)
        else:
            audit = run(place["website"], industry=place.get("industry"))
        audit.update(
            {
                "id": f"web-{place.get('overture_id')}",
                "overture_id": place.get("overture_id"),
                "business_name": place.get("name"),
                "city": place.get("city") or "San Jose",
                "lat": place.get("lat"),
                "lng": place.get("lng"),
                "source": "public_website_audit",
                "source_url": place.get("website"),
            }
        )
        out.append(audit)
    return out
