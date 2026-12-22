# Roadmap

## Agent-first priority sequence

GapScout is moving to a modular architecture that supports reusable research skills, an autonomous research agent team, and the customer-facing SaaS platform. The unified six-step sequence is:

1. **Preserve the MVP and separate the intelligence engine.** Existing dashboard, auth, ingestion, scoring, evidence, and reports stay intact. Core calculations are also callable without the frontend.
2. **Scoring v2 (`feature/scoring-v2`).** Statistical scoring fixes land in `app.intelligence.scoring` so `opportunity-scoring` picks them up without a skill rewrite.
3. **Live public geographic data (`feature/live-market-data`).** Overture Maps and US Census ACS/CBP adapters extend geography. `geographic-analysis` currently uses the Bay Area catalog and haversine distance.
4. **Reusable research skills.** Ten independently executable skills with schemas, evidence, licensing tags, and tests. This branch delivers that layer.
5. **Autonomous research orchestration.** Ten operational research roles, persistent jobs, DAG execution, guardrails, and the `gapscout research` CLI. This branch delivers the first complete end-to-end assignment.
6. **SaaS assignment console.** The existing dashboard will submit, monitor, and review research jobs through `/api/research/jobs`. Public deployment, paid APIs, and recurring external jobs still require founder authorization.

## Phase 2–3 MVP (preserved)

CSV/JSON ingestion, synthetic seed, classification, scoring, evidence, dashboard, map, competitor comparison, reports, saved analyses.

## Phase 4 — Monetization (planned)

Landing refinements, billing in test mode, usage limits, agency accounts. Requires founder authorization before paid services.

## Phase 5 — Expansion (planned)

Licensed live data, alerts, acquisition intelligence, nationwide coverage.

## Immediate next steps

1. Independent review of `feature/agent-orchestration` against `develop`.
2. Merge scoring v2 and live geo branches without rewriting skill contracts.
3. Founder review of scores, synthetic-data labeling, and research reports.
4. Collect a real authorized review sample and re-run `scripts/evaluate_classifier.py`.
5. Decide whether to wire OpenAI/xAI adapters after a benchmark and explicit spend authorization.
