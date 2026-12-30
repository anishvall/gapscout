# GapScout MVP

GapScout is a local-first market intelligence SaaS that helps users find underserved demand, competitor weaknesses, and ranked local business opportunities from authorized review datasets.

**Status:** MVP for private development. Not publicly deployed. Founder authorization is required before any public deployment or paid external service.

**Shared repository:** `https://github.com/anishvall/gapscout` (private). Use `main` and `develop`, with feature branches and pull requests for significant changes.

## What currently uses synthetic data

The default demonstration dataset (`backend/data/synthetic_bay_area_reviews.json`) contains **1,640 unique synthetic reviews** (1,652 rows before deduplication) across 8 Bay Area cities and 10 industries. The UI, API, and reports label this as **Synthetic data**.

Real public geographic intelligence is cached in `backend/data/live_geo/` and labeled **Real public data**. Refresh with `cd backend && PYTHONPATH=. python scripts/fetch_live_geo.py`.

## Quick start (SQLite, no Docker required)

```bash
# Backend
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export DATABASE_URL=sqlite:///./gapscout.db
export SECRET_KEY=dev-only-change-me-gapscout-local
uvicorn app.main:app --reload --port 8000

# Frontend (second terminal)
cd frontend
npm install
NEXT_PUBLIC_API_URL=http://localhost:8000 npm run dev
```

Open http://localhost:3000, create an account, load the synthetic dataset, and run an analysis.

## Research CLI (zero paid APIs)

```bash
pip install -e .
gapscout research \
  --location "San Jose, CA" \
  --radius 15 \
  --industry any \
  --budget 100000 \
  --opportunities 5 \
  --output pdf
```

Commercial/default research mode for San Jose loads the real-public demand snapshot and keeps only records with established commercial processing rights. Synthetic demonstration reviews require `--allow-synthetic`. Review-derived demand scores stay unavailable until authorized reviews or first-party surveys are supplied.

`python -m gapscout research ...` is equivalent when `backend` is on `PYTHONPATH`. Each skill can also run alone: `gapscout skill market-discovery --input skills/market-discovery/examples/input.json`.

## Docker Compose (PostgreSQL + PostGIS/pgvector + Redis)

```bash
docker compose up --build
```

This stack is for local use. It is not a public deployment.

## Tests

```bash
cd backend && source .venv/bin/activate && pytest -q
PYTHONPATH=. python scripts/evaluate_classifier.py
cd ../frontend && npx tsc --noEmit && npm run build
```

## Documentation

See `PRODUCT_REQUIREMENTS.md`, `ARCHITECTURE.md`, `ALGORITHM_SPEC.md`, `DATA_PIPELINE.md`, `VALIDATION.md`, `FOUNDER_HANDOFF.md`, `REAL_DEMAND_SOURCES.md`, `docs/PHASE_2C_CONSUMER_DEMAND_SOURCES.md`, `docs/CONSUMER_DATA_PROCUREMENT.md`, and the other root markdown files.

Phase 1 research documents in the repository root: `COMPETITORS.md`, `BRAND_AND_CRITIC.md`, `DATA_SOURCES.md`, `DATA_LICENSING.md`, `BUSINESS_MODEL.md`, `FINANCIAL_PROJECTIONS.md`, and `GO_TO_MARKET.md`.
