# Progress

## Current phase

Phase 2B: real consumer demand intelligence on `feature/phase-2b-real-demand`, based on `integration/gapscout-independent-review` at `7059f7dd2d5aca00415720f0c124a91269cd0cbe`.
Public deployment is not authorized. Paid APIs are not used. Do not merge until independent review.

Central private repository: `https://github.com/anishvall/gapscout`

Public deployment is not authorized. Paid APIs are not used. The Scoring v2 pull request must not be merged until independent review.

## Completed

- Account creation, login, tenant isolation
- Market and industry selection
- CSV/JSON import and synthetic seed load
- Analysis of 1,000+ records
- Complaints, requests, opportunities, demand queries
- Competitor comparison
- Evidence traceability
- Confidence and limitations
- Report export
- Saved analyses
- NLP provider interface
- Automated tests and classifier evaluation
- Phase 1 research documents added at repository root:
  - `COMPETITORS.md`
  - `BRAND_AND_CRITIC.md`
  - `DATA_SOURCES.md`
  - `DATA_LICENSING.md`
  - `BUSINESS_MODEL.md`
  - `FINANCIAL_PROJECTIONS.md`
  - `GO_TO_MARKET.md`
- Shared workflow established: `main` + `develop`, feature branches, and GitHub pull requests for significant changes requiring independent review by ChatGPT
- Live geographic snapshot from Census ACS/CBP/ZBP/TIGER and Overture Places, cached for offline/CI use
- Real public vs synthetic review separation in schema, API, UI badges, and report exports
- Scoring v2 designed, implemented, specified, and regression-tested:
  - rate / per-review normalization with tiny-sample shrinkage
  - population-adjusted provider density when population is supplied; otherwise unavailable
  - overlapping multi-label signals capped at one unit per review per construct
  - growth on comparable 90-day calendar windows
  - confidence penalties for missing timestamps, coarse geography, small samples, and short spans
  - estimated profitability separated from measured demand
  - unavailable metrics represented explicitly
  - consumer interest separated from stated willingness-to-pay
  - Scoring v1 preserved for side-by-side comparison
  - structured explanations for every score
- Reproduced the v1 4× volume flaw (insufficient supply 18 vs 72) and locked the v2 invariance property in pytest
- Independent review refinements on PR #2:
  - removed the n=30 shrinkage cliff; observed and estimated rates are both reported
  - renamed validated purchasing demand to stated willingness-to-pay and added the 8-tier evidence taxonomy
  - documented the 8/10k scarcity threshold as an uncalibrated planning assumption
  - transaction validation now requires structured provenance-backed records; truthy strings and bare booleans are rejected

## In progress / follow-up

- Independent review of the updated `feature/scoring-v2` pull request against `develop`; do not merge until reviewed
- Phase 2A Branch 1 (`feature/live-market-data`) is a separate workstream
- Phase 1 research documents added at repository root
- Shared workflow established: `main` + `develop`, feature branches, and GitHub pull requests
- Standalone intelligence engine (`backend/app/engine`) wrapping existing scoring, classification, and geography
- Ten reusable research skills under `skills/`
- Lean research orchestration with ten operational roles, persistent jobs, DAG/parallel stages, and guardrails
- `gapscout research` CLI and FastAPI research-job endpoints
- Zero-paid-API development mode preserved (`cost_usd = 0`, scheduler disabled)
- PR #1 review fixes: record-level provenance, commercial synthetic exclusion, strict geography, numeric guardrails, capability transparency
- Backend pytest after review fixes: 85 passed
- PR #1 commercial eligibility refinement: unknown-origin and unlicensed public records excluded by default, with exclusion counts and demo opt-in flags
- Backend pytest after commercial eligibility refinement: 89 passed
- Competitor relevance classification, geographic scope metadata, and data-quality tracking on `feature/live-market-data`

## In progress / follow-up

- Independent re-review of PR #1 after commercial evidence eligibility refinement
- Parallel branches: `feature/scoring-v2`, `feature/live-market-data`
- Founder review
- Real-world labeled validation set
- Dashboard UI for submitting and monitoring research jobs

## Phase 2B completed on this branch

- Commercial permissibility audit in `REAL_DEMAND_SOURCES.md`
- Live San Jose CC0 311 and building-permit ingest, ACS household context, and Census BFS
- robots.txt-respecting public homepage audit for 50 San Jose businesses
- First-party survey and authorized-review intake templates, stored separately from live counts
- Default commercial San Jose research with zero synthetic records
- Backend pytest after independent-review corrections and Bugbot follow-up: 148 passed
- Independent review corrections: radius population scoping, withheld commercial ranking without consumer demand, six website observation states, and five data-coverage counts

## Not started (planned)

Billing, alerts, licensed live review APIs, acquisition analyzer, nationwide coverage, BLS wage context.
Billing, alerts, licensed live review APIs, nationwide coverage, public deployment.
