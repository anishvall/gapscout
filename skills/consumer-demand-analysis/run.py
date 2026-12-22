#!/usr/bin/env python3
"""Execute the consumer-demand-analysis research skill."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
for path in (str(BACKEND), str(ROOT)):
    if path not in sys.path:
        sys.path.insert(0, path)

from app.skills.handlers import execute_named
from app.skills.runtime import run_skill_cli

SKILL_NAME = "consumer-demand-analysis"


def execute(payload: dict) -> dict:
    return execute_named(SKILL_NAME, payload)


if __name__ == "__main__":
    raise SystemExit(run_skill_cli(SKILL_NAME, execute))
