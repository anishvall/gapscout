"""Scoring v1 preserved for side-by-side comparison.

The original implementation remains in ``app.intelligence.scoring``.
This module re-exports it under an explicit v1 name so callers can run
both engines without changing v1 math.
"""

from app.intelligence.scoring import (  # noqa: F401
    WEIGHTS,
    cluster_complaints,
    cluster_requests,
    data_confidence,
    score_slice,
)

SCORING_VERSION = "v1"

__all__ = [
    "SCORING_VERSION",
    "WEIGHTS",
    "cluster_complaints",
    "cluster_requests",
    "data_confidence",
    "score_slice",
]
