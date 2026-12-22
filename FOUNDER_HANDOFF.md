# Founder handoff — GapScout MVP

Date: 2026-12-22  
Public deployment: **not authorized and not performed**.

## Current product vision

GapScout identifies underserved geographic markets, unmet consumer demand, competitor weaknesses, and ranked local business opportunities from authorized review datasets. The MVP question is: “What does this market need that existing businesses are failing to provide?”

## Current architecture

- FastAPI backend with SQLAlchemy models, Alembic migration `001_initial`, JWT auth, tenant isolation, rate limiting, structured logging
- SQLite zero-friction local/test mode
- Docker Compose stack: PostgreSQL + PostGIS/pgvector, Redis, backend, frontend
- Next.js App Router frontend with Tailwind, Recharts, Leaflet/OpenStreetMap
- Deterministic NLP behind `NLPProvider`, with OpenAI and xAI adapter stubs that do not make remote calls

## Technology stack

Python 3.12, FastAPI, SQLAlchemy, Alembic, Passlib/bcrypt, python-jose, SlowAPI, structlog, fpdf2, pytest  
Next.js 15.5.9, React 19, TypeScript, Tailwind CSS, Recharts, Leaflet, react-leaflet

## Repository structure

```
backend/          FastAPI app, tests, seed data, Alembic
frontend/         Next.js UI
docker/           Postgres image with PostGIS + pgvector
scripts/          local dev and test helpers
docs at repo root PRODUCT_REQUIREMENTS, ARCHITECTURE, ALGORITHM_SPEC, DATA_PIPELINE, VALIDATION, etc.
```

## Completed features

Status: **Fully implemented and tested** unless noted.

1. Account creation and sign-in with tenant isolation
2. Geographic market selection (city / ZIP / radius)
3. Industry selection, including Any
4. Authorized CSV/JSON import and synthetic seed load (**Synthetic data** for the seed)
5. Analysis of ≥ 1,000 records
6. Categorized complaints and explicit customer requests
7. Side-by-side competitor comparison
8. Ranked opportunities with budget/earnings/employee filters and demand queries
9. Evidence traceability to source reviews
10. Confidence, sample size, and limitations
11. HTML / PDF / JSON / Markdown report export
12. Save and reopen analyses

## Partially implemented features

- Profitability and startup-cost figures: **Simulated functionality** (industry planning ranges labeled ESTIMATE)
- Docker Compose files exist; this cloud run verified the SQLite path end-to-end. Compose was not required for the passing tests.
- PostGIS and pgvector are provisioned in Docker; MVP queries use float lat/lng and haversine distance

## Remaining features

**Planned functionality:** live licensed data APIs, billing, alerts, acquisition analyzer, agency white-label, nationwide coverage, drive-time isochrones, real OpenAI/xAI inference.

## Active workstreams

- MVP code and verification: this repository
- Separate research docs still to merge: COMPETITORS.md, DATA_SOURCES.md, DATA_LICENSING.md, BUSINESS_MODEL.md, FINANCIAL_PROJECTIONS.md, GO_TO_MARKET.md

## Known bugs

- Classifier misses some paraphrases (see VALIDATION.md failure cases h17, h34)
- Classifier false positives on negated “terrible” and on `late-night` treated as a request
- Opportunity chart hover was low-contrast; tooltip colors were adjusted
- Dataset default previously picked the newest tiny CSV; fixed to prefer the largest dataset

## Technical debt

- JWT in localStorage
- Development SECRET_KEY default
- Rule-based clustering rather than embeddings
- No fake-review detector
- Frontend ESLint `@typescript-eslint/no-explicit-any` disabled for MVP pages

## Outstanding decisions

- Permanent product/repo name (draft Origin repo still has a placeholder name)
- Whether to sync to private GitHub `https://github.com/anishvall/gapscout`
- When to authorize licensed data and optional LLM spend
- Whether to re-fit opportunity-score weights after real outcomes exist

## Current operating costs

This run incurred **$0** in paid hosting, data licenses, or LLM APIs. Local SQLite/dev servers only.

If later authorized, a small VM + managed Postgres is estimated at about **$10–$65/month**, excluding data licenses and heavy AI usage. See DEPLOYMENT.md.

## External dependencies

- OpenStreetMap tiles for the map (no Mapbox token)
- No live Yelp/Google/OpenAI/xAI calls
- Optional future: `OPENAI_API_KEY`, `XAI_API_KEY` (unused stubs)

## Latest verified test results

### Backend pytest

```
cd backend && source .venv/bin/activate && pytest -q
....................                                                     [100%]
20 passed in 19.09s
```

### Classifier evaluation

```
cd backend && PYTHONPATH=. python scripts/evaluate_classifier.py
```

Holdout: 40 synthetic labeled examples, provider `deterministic-lexicon-v1`

| Label | Precision | Recall | FPR | Accuracy |
|-------|-----------|--------|-----|----------|
| complaint | 1.0000 | 0.8824 | 0.0000 | 0.9500 |
| request | 0.9000 | 1.0000 | 0.0323 | 0.9750 |
| wtp | 1.0000 | 1.0000 | 0.0000 | 1.0000 |
| travel_gap | 1.0000 | 1.0000 | 0.0000 | 1.0000 |
| negative | 0.8636 | 1.0000 | 0.1429 | 0.9250 |

These are measured holdout metrics, not real-world accuracy.

### Frontend

```
cd frontend && npx tsc --noEmit
# exit 0

cd frontend && npm run build
# Next.js 15.5.9 compiled successfully; 17 static/dynamic routes generated
```

### API smoke (SQLite)

- load-demo: 1640 records, 12 duplicates removed, synthetic=true
- San Jose / Any / radius 20 analysis: sample_size 1436
- evidence, compare, demand query, saved reopen, JSON/MD/HTML/PDF export: HTTP 200
- other tenant reading the analysis: HTTP 404

## Latest Git commit identifier

MVP implementation commit: `7673eb0756556108dfda7a0d38f454a9cff76efc`

Handoff document commit: `56563331517705d8451935883651041ffb2123c4`

A later commit may record this identifier. Run `git rev-parse HEAD` on the synced repository for the current tip.
