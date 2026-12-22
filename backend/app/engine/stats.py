"""Deterministic statistics used by research skills.

Wilson score intervals are reported for rates. When the sample is too small,
the interval is still computed but marked as not statistically justified.
"""

from __future__ import annotations

import math
from typing import Any

MIN_SAMPLE_FOR_INTERVAL = 30


def wilson_interval(successes: int, n: int, z: float = 1.96) -> dict[str, Any]:
    """Return a Wilson score interval for a binomial rate."""
    if n <= 0:
        return {
            "n": 0,
            "successes": 0,
            "rate": None,
            "low": None,
            "high": None,
            "method": "wilson",
            "statistically_justified": False,
            "note": "No observations; a confidence interval is not defined.",
        }
    successes = max(0, min(int(successes), int(n)))
    phat = successes / n
    z2 = z * z
    denom = 1.0 + z2 / n
    center = (phat + z2 / (2 * n)) / denom
    margin = (z / denom) * math.sqrt((phat * (1 - phat) / n) + (z2 / (4 * n * n)))
    justified = n >= MIN_SAMPLE_FOR_INTERVAL
    note = (
        "Wilson 95% interval."
        if justified
        else f"Sample size {n} is below {MIN_SAMPLE_FOR_INTERVAL}; treat the interval as directional only."
    )
    return {
        "n": n,
        "successes": successes,
        "rate": round(phat, 4),
        "low": round(max(0.0, center - margin), 4),
        "high": round(min(1.0, center + margin), 4),
        "method": "wilson",
        "statistically_justified": justified,
        "note": note,
    }


def rate_block(successes: int, n: int, label: str) -> dict[str, Any]:
    interval = wilson_interval(successes, n)
    interval["label"] = label
    return interval
