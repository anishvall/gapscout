# Progress

## Current phase

Phase 2A Branch 2: Scoring v2 on `feature/scoring-v2`, based on `develop`.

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
- Founder review
- Real-world labeled validation set

## Not started (planned)

Billing, alerts, live data APIs, acquisition analyzer, nationwide coverage.
