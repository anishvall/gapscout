"""HTTP helpers with a descriptive User-Agent, timeouts, and robots.txt checks."""

from __future__ import annotations

import time
from typing import Any
from http.client import RemoteDisconnected
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen
from urllib.robotparser import RobotFileParser

USER_AGENT = "GapScout-real-demand/0.1 (research; public-data ingest; +https://github.com/anishvall/gapscout)"
DEFAULT_TIMEOUT = 25
MAX_BYTES = 1_500_000


class FetchError(RuntimeError):
    pass


def utc_headers() -> dict[str, str]:
    return {"User-Agent": USER_AGENT, "Accept": "*/*"}


def http_get(url: str, *, timeout: int = DEFAULT_TIMEOUT, max_bytes: int | None = None) -> tuple[int, str, bytes]:
    req = Request(url, headers=utc_headers())
    try:
        with urlopen(req, timeout=timeout) as resp:
            status = int(getattr(resp, "status", 200) or 200)
            content_type = str(resp.headers.get("Content-Type") or "")
            if max_bytes is None:
                body = resp.read()
            else:
                body = resp.read(max_bytes + 1)
                if len(body) > max_bytes:
                    body = body[:max_bytes]
            return status, content_type, body
    except HTTPError as exc:
        body = exc.read() if hasattr(exc, "read") else b""
        return int(exc.code), str(exc.headers.get("Content-Type") if exc.headers else ""), body
    except (URLError, TimeoutError, RemoteDisconnected, ConnectionError, OSError) as exc:
        raise FetchError(f"HTTP fetch failed for {url}: {exc}") from exc


def origin_of(url: str) -> str:
    parsed = urlparse(url)
    if not parsed.scheme or not parsed.netloc:
        raise FetchError(f"URL is missing a scheme or host: {url}")
    return f"{parsed.scheme}://{parsed.netloc}"


def robots_url_for(url: str) -> str:
    return urljoin(origin_of(url) + "/", "/robots.txt")


def load_robots(url: str, *, timeout: int = 10, fetcher=None) -> dict[str, Any]:
    robots_url = robots_url_for(url)
    fetch = fetcher or http_get
    try:
        status, _ctype, body = fetch(robots_url, timeout=timeout, max_bytes=200_000)
    except TypeError:
        status, _ctype, body = fetch(robots_url, timeout=timeout)
    except (FetchError, TimeoutError, RemoteDisconnected, ConnectionError, OSError) as exc:
        return {
            "robots_url": robots_url,
            "fetched": False,
            "status": None,
            "allowed": False,
            "reason": f"robots.txt fetch failed: {exc}",
            "body": "",
        }
    text = body.decode("utf-8", errors="replace") if isinstance(body, (bytes, bytearray)) else str(body)
    if status == 404:
        return {
            "robots_url": robots_url,
            "fetched": True,
            "status": status,
            "allowed": True,
            "reason": "robots.txt returned 404; treated as no published disallow rules.",
            "body": "",
        }
    if status >= 400:
        return {
            "robots_url": robots_url,
            "fetched": True,
            "status": status,
            "allowed": False,
            "reason": f"robots.txt returned HTTP {status}; homepage fetch skipped.",
            "body": text[:2000],
        }
    parser = RobotFileParser()
    parser.parse(text.splitlines())
    allowed = bool(parser.can_fetch(USER_AGENT, url))
    return {
        "robots_url": robots_url,
        "fetched": True,
        "status": status,
        "allowed": allowed,
        "reason": "allowed by robots.txt" if allowed else "disallowed by robots.txt",
        "body": text[:4000],
        "parser": parser,
    }


def robots_decision_for_url(url: str, cached: dict[str, Any]) -> dict[str, Any]:
    """Recompute allow/deny for one URL from a cached robots.txt fetch."""
    decision = {k: cached.get(k) for k in ("robots_url", "fetched", "status", "reason", "body")}
    if not cached.get("fetched"):
        decision["allowed"] = False
        decision["reason"] = cached.get("reason") or "robots.txt fetch failed"
        return decision
    status = cached.get("status")
    if status == 404:
        decision["allowed"] = True
        decision["reason"] = "robots.txt returned 404; treated as no published disallow rules."
        return decision
    if isinstance(status, int) and status >= 400:
        decision["allowed"] = False
        decision["reason"] = cached.get("reason") or f"robots.txt returned HTTP {status}; homepage fetch skipped."
        return decision
    parser = cached.get("parser")
    if parser is None:
        parser = RobotFileParser()
        parser.parse(str(cached.get("body") or "").splitlines())
    allowed = bool(parser.can_fetch(USER_AGENT, url))
    decision["allowed"] = allowed
    decision["reason"] = "allowed by robots.txt" if allowed else "disallowed by robots.txt"
    decision["parser"] = parser
    return decision


def can_fetch(url: str, robots: dict[str, Any] | None = None) -> bool:
    info = robots if robots is not None else load_robots(url)
    return bool(info.get("allowed"))


class RateLimiter:
    def __init__(self, min_interval_seconds: float = 1.0) -> None:
        self.min_interval_seconds = min_interval_seconds
        self._last = 0.0

    def wait(self) -> None:
        now = time.monotonic()
        delta = now - self._last
        if self._last and delta < self.min_interval_seconds:
            time.sleep(self.min_interval_seconds - delta)
        self._last = time.monotonic()
