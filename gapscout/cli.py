"""Console-script wrapper that puts the backend package on sys.path."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
for path in (str(BACKEND), str(ROOT)):
    if path not in sys.path:
        sys.path.insert(0, path)

from app.cli import main as app_main  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    return app_main(argv)
