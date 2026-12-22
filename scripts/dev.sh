#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

cd "$ROOT/backend"
if [ ! -d .venv ]; then
  python3 -m venv .venv
  . .venv/bin/activate
  pip install -r requirements.txt
else
  . .venv/bin/activate
fi
export DATABASE_URL="${DATABASE_URL:-sqlite:///$ROOT/backend/gapscout.db}"
export SECRET_KEY="${SECRET_KEY:dev-only-change-me-gapscout-local}"
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000 &
BACK_PID=$!

cd "$ROOT/frontend"
if [ ! -d node_modules ]; then
  npm install
fi
NEXT_PUBLIC_API_URL="${NEXT_PUBLIC_API_URL:-http://localhost:8000}" npm run dev &
FRONT_PID=$!

trap 'kill $BACK_PID $FRONT_PID' EXIT
wait
