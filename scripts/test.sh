#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/backend"
. .venv/bin/activate
pytest -q
PYTHONPATH=. python scripts/evaluate_classifier.py
cd "$ROOT/frontend"
npm run typecheck
npm run build
