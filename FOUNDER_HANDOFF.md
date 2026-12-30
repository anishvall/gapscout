# Founder handoff — GapScout MVP

Date: 2026-12-22  
Public deployment: **not authorized and not performed**.  
Current feature branch: `feature/phase-2c-consumer-demand` (targets `feature/phase-2b-real-demand`). Do not merge until independent review. Consumer-source research is in `docs/PHASE_2C_CONSUMER_DEMAND_SOURCES.md` and `docs/CONSUMER_DATA_PROCUREMENT.md`.

## Shared GitHub workspace

Central private repository: `https://github.com/anishvall/gapscout`

Shared development workflow with ChatGPT:

- `main` holds the reviewed, synchronized baseline
- `develop` is the integration branch for ongoing work
- Significant changes use feature branches and GitHub pull requests for independent review by ChatGPT
- Repository visibility stays private
- Do not deploy publicly, enable paid services, or grant third-party access without founder authorization

Verified MVP Git history is preserved through commit `1c8ad97d5cdbbfec17a97267f30e2d4badd20454`.

## Current product vision

GapScout identifies underserved geographic markets, unmet consumer demand, competitor weaknesses, and ranked local business opportunities from authorized review datasets. The MVP question is: “What does this market need that existing businesses are failing to provide?”

The product is now structured for three commercialization models: reusable AI research skills, an autonomous market research agent team, and the customer-facing SaaS platform. The existing MVP remains the SaaS surface.

## Current architecture

- FastAPI backend with SQLAlchemy models, Alembic migration `001_initial`, JWT auth, tenant isolation, rate limiting, structured logging
- SQLite zero-friction local/test mode
- Docker Compose stack: PostgreSQL + PostGIS/pgvector, Redis, backend, frontend
- Next.js App Router frontend with Tailwind, Recharts, Leaflet/OpenStreetMap
- Deterministic NLP behind `NLPProvider`, with OpenAI and xAI adapter stubs that do not make remote calls
- Standalone intelligence engine, ten research skills, lean orchestration, and `gapscout research` CLI

## Technology stack

Python 3.12, FastAPI, SQLAlchemy, Alembic, Passlib/bcrypt, python-jose, SlowAPI, structlog, fpdf2, pytest  
Next.js 15.5.9, React 19, TypeScript, Tailwind CSS, Recharts, Leaflet, react-leaflet

## Repository structure

```
backend/          FastAPI app, tests, seed data, Alembic, engine, skills runtime, orchestration
frontend/         Next.js UI
skills/           ten reusable research skills
gapscout/         installable CLI package (`gapscout` / `python -m gapscout`)
docker/           Postgres image with PostGIS + pgvector
scripts/          local dev and test helpers
docs at repo root PRODUCT_REQUIREMENTS, ARCHITECTURE, ALGORITHM_SPEC, DATA_PIPELINE, VALIDATION, etc.
Phase 1 research at repo root COMPETITORS, BRAND_AND_CRITIC, DATA_SOURCES, DATA_LICENSING, BUSINESS_MODEL, FINANCIAL_PROJECTIONS, GO_TO_MARKET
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
    - Scoring v2 is the default engine (rate-normalized, missing metrics explicit, profitability excluded from measured opportunity)
    - Scoring v1 is preserved for side-by-side comparison
    - Observed rates drive measured scores; continuous shrinkage is reported separately
    - Stated willingness-to-pay is distinct from transaction-validated purchasing evidence
    - Verified purchases require structured provenance-backed transaction records, not truthy flags or review text
9. Evidence traceability to source reviews
10. Confidence, sample size, and limitations
11. HTML / PDF / JSON / Markdown report export
12. Save and reopen analyses
13. Live geographic market intelligence from Census and Overture (**Real public data**), kept separate from synthetic reviews
13. Independently executable research skills (Python, CLI, API, agent)
14. End-to-end `gapscout research` assignment with a 12-section report
15. Persistent research jobs with cost tracking, logs, and approval gates
14. Competitor relevance classes, scoped city/ZIP/radius/lat-lng geography, and data-quality metrics on PR #3

## Partially implemented features

- Profitability and startup-cost figures: **Simulated functionality** (industry planning ranges labeled ESTIMATE). Scoring v2 reports them separately and does not let them inflate measured demand.
- Population-adjusted provider density: implemented in Scoring v2 when a population is supplied; otherwise explicitly unavailable. Live Census/Overture ingestion is not part of this branch.
- Docker Compose files exist; this cloud run verified the SQLite path end-to-end. Compose was not required for the passing tests.
- PostGIS and pgvector are provisioned in Docker; MVP queries use float lat/lng and haversine distance

## Remaining features

**Planned functionality:** licensed live review APIs, billing, alerts, acquisition analyzer, agency white-label, nationwide coverage, drive-time isochrones, real OpenAI/xAI inference, BLS wage context.

Live geographic refresh:

```bash
cd backend
PYTHONPATH=. python scripts/fetch_live_geo.py
```

Cached snapshot: `backend/data/live_geo/` retrieved 2026-12-22T23:14:39+00:00. 8 markets, 80 industry-city stats, 20,256 Overture competitors, 8 city boundaries, 25 ZIP boundaries.
**Planned functionality:** live licensed data APIs, billing, alerts, acquisition analyzer, agency white-label, nationwide coverage, drive-time isochrones, real OpenAI/xAI inference, dashboard UI for research jobs, founder-authorized scheduled monitoring.

Scoring v2 and live Overture/Census geography are parallel branches. This branch wraps the current `score_slice` and catalog/haversine geography so those merges stay localized.

## Active workstreams

- MVP code and verification: this repository
- Shared development on private GitHub `https://github.com/anishvall/gapscout` using `main`, `develop`, feature branches, and pull requests
- Phase 1 research documents now in the repository root:
  - `COMPETITORS.md`
  - `BRAND_AND_CRITIC.md`
  - `DATA_SOURCES.md`
  - `DATA_LICENSING.md`
  - `BUSINESS_MODEL.md`
  - `FINANCIAL_PROJECTIONS.md`
  - `GO_TO_MARKET.md`

## Known bugs

- Classifier misses some paraphrases (see VALIDATION.md failure cases h17, h34)
- Classifier false positives on negated “terrible” and on `late-night` treated as a request
- Opportunity chart hover was low-contrast; tooltip colors were adjusted
- Dataset default previously picked the newest tiny CSV; fixed to prefer the largest dataset
- Scoring v1 insufficient supply scaled with raw review volume. Independent review reproduced 18 vs 72 on equal 10% request rates. Scoring v2 corrects this; v1 remains available for comparison.

## Technical debt

- JWT in localStorage
- Development SECRET_KEY default
- Rule-based clustering rather than embeddings
- No fake-review detector
- Frontend ESLint `@typescript-eslint/no-explicit-any` disabled for MVP pages

## Outstanding decisions

- Permanent product/repo name
- When to authorize licensed data and optional LLM spend
- Whether to re-fit opportunity-score weights after real outcomes exist

## Current operating costs

This run incurred **$0** in paid hosting, data licenses, or LLM APIs. Local SQLite/dev servers only.

If later authorized, a small VM + managed Postgres is estimated at about **$10–$65/month**, excluding data licenses and heavy AI usage. See DEPLOYMENT.md.

## External dependencies

- OpenStreetMap tiles for the map (no Mapbox token)
- Census bulk files, TIGERweb, and Overture public GeoParquet for geographic intelligence
- No live Yelp/Google/OpenAI/xAI calls
- Optional future: `OPENAI_API_KEY`, `XAI_API_KEY` (unused stubs)
- Census Data API key is optional and unused; bulk files were used because the API now requires a key

## Latest verified test results

### Backend pytest

```
cd backend && pytest -q
148 passed
```

Phase 2B verification on `feature/phase-2b-real-demand`: 148 passed. Earlier counts below are historical.

```
cd backend && source .venv/bin/activate && pytest -q
...........................                                              [100%]
27 passed in 24.57s
.....................................                                    [100%]
37 passed in 21.28s
........................................................................ [ 84%]
.............                                                            [100%]
89 passed in 24.06s
................................                                         [100%]
32 passed in 46.47s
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
# npx tsc --noEmit exited 0
```

### Scoring v2 regression (4× volume fixture)

Controlled fixture: 4 providers, 10% request rate, n=40 vs n=160.

| Metric | v1 1× | v1 4× | v2 1× | v2 4× |
|--------|-------|-------|-------|-------|
| Insufficient supply | 18.0 | 72.0 | 19.7 | 19.7 |
| Consumer demand | 14.0 | 14.0 | 14.0 | 14.0 |
| Opportunity | 33.5 | 27.8 | 12.2 | 12.2 |
| Confidence | 39.6 | 61.2 | 48.1 | 62.0 |

v2 holds demand and supply scores constant when rates match, while confidence rises with sample size.

### API smoke (SQLite)

- load-demo: 1640 records, 12 duplicates removed, synthetic=true
- San Jose / Any / radius 20 analysis: sample_size 1436
- evidence, compare, demand query, saved reopen, JSON/MD/HTML/PDF export: HTTP 200
- other tenant reading the analysis: HTTP 404

## Latest Git commit identifier

MVP implementation commit: `7673eb0756556108dfda7a0d38f454a9cff76efc`

Handoff document commit: `56563331517705d8451935883651041ffb2123c4`

Verified MVP history tip before GitHub sync: `1c8ad97d5cdbbfec17a97267f30e2d4badd20454`

A later commit records the GitHub sync, Phase 1 research documents, and this handoff update.

Phase 2A Scoring v2 work lives on `feature/scoring-v2` and is proposed against `develop` for independent review. Do not merge until reviewed. Run `git rev-parse HEAD` on the feature branch for the current tip.
A later commit records the GitHub sync, Phase 1 research documents, and this handoff update. Run `git rev-parse HEAD` on `main` or `develop` for the current tip.

Agent-orchestration verification on this branch:

```
# Commercial/default mode for San Jose now loads the real-public demand snapshot:
gapscout research --location "San Jose, CA" --radius 15 --industry any --budget 100000 --opportunities 5 --output json
# status complete, data_origin real_public, synthetic_records 0, cost_usd 0.0
# Review-derived Scoring v2 tiers remain unavailable until authorized reviews or first-party surveys are supplied.
# Commercial opportunity ranking is withheld while consumer demand evidence is unavailable.

# Explicit synthetic dataset in commercial mode still fails:
python -m app.cli research --location "San Jose, CA" --dataset data/synthetic_bay_area_reviews.json --output json
# exit 1; error: No commercially eligible records remain after applying provenance and licensing filters.

# Demo/test mode:
gapscout research --location "San Jose, CA" --radius 15 --industry any --budget 100000 --opportunities 5 --output pdf --allow-synthetic
# status complete, cost_usd 0.0, sample_size 1436, data_origin synthetic_demo, PDF magic %PDF
# 12 report sections present in JSON and Markdown
```

Frontend `npx tsc --noEmit` and `npm run build` succeeded with the existing 17 routes. No public deployment was performed.

## PR #1 review fixes

Independent review of commit `6c5e5de` requested changes. This branch now:

- Classifies record and dataset provenance as `synthetic_demo`, `authorized_import`, `real_public`, `mixed`, or `unknown`
- Excludes synthetic records from commercial research unless `--allow-synthetic` is set
- Rejects unresolved locations and discloses geographic exclusions
- Preserves explicit `max_retries=0` and validates numeric guardrail bounds
- Documents capability transparency for all ten research roles

## PR #1 commercial evidence eligibility

Re-review found that `excluded_unknown_commercial` was initialized but never incremented. Commercial research now:

- Keeps only `authorized_import` records and `real_public` records with explicit commercial rights
- Excludes `synthetic_demo` and `unknown` records by default
- Counts `excluded_synthetic_commercial`, `excluded_unknown_commercial`, and `excluded_missing_commercial_rights`
- Allows demo opt-in with `--allow-synthetic`, `--allow-unknown`, and `--allow-unverified-public`
- Keeps mixed-origin datasets labeled `mixed` before and after filtering, with retained vs excluded disclosure

## Capability transparency matrix

Zero-cost deterministic mode remains available. No role currently performs external data retrieval or LLM reasoning.

| Role | Deterministic calculations | Rule-based NLP | External data retrieval | LLM reasoning | Simulated / placeholder |
|------|----------------------------|----------------|-------------------------|---------------|-------------------------|
| Research Director | Yes | Yes | No | No | No |
| Consumer Intelligence Analyst | Yes | Yes | No | No | No |
| Competitive Intelligence Analyst | Yes | Yes | No | No | No |
| Geographic Intelligence Analyst | Yes | Yes | No | No | No |
| Economic Analyst | Yes | No | No | No | Yes — ESTIMATE catalog ranges |
| Opportunity Discovery Analyst | Yes | Yes | No | No | Yes — profitability estimates |
| Skeptical Investment Analyst | Yes | Yes | No | No | Yes — screening aid, not a valuation |
| Evidence Verification Analyst | Yes | No | No | No | No |
| Report Generation Specialist | Yes | No | No | No | Yes — structured assembly, no LLM prose |
| Market Monitoring Agent | Yes | Yes | No | No | Yes — baseline only; scheduling disabled |
