"""Standalone GapScout intelligence engine.

These functions wrap the existing MVP classifier, scoring, geography, and
report stack so research skills, the CLI, FastAPI job endpoints, and
authorized agents can invoke the same calculations without going through
the dashboard.
"""

from app.engine.dataset import default_dataset_path, load_classified_dataset
from app.engine.market import parse_location, prepare_market
from app.engine.reports import render_research_report

__all__ = [
    "default_dataset_path",
    "load_classified_dataset",
    "parse_location",
    "prepare_market",
    "render_research_report",
]
