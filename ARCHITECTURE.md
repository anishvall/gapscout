# Architecture

## Stack

- Backend: Python 3.12, FastAPI, SQLAlchemy, Alembic, JWT, SlowAPI rate limiting, structlog
- Database: SQLite for local/test; PostgreSQL + PostGIS + pgvector in Docker Compose
- Cache: Redis in Docker Compose; in-process rate limiting works without Redis
- Frontend: Next.js App Router, TypeScript, Tailwind, Recharts, Leaflet + OpenStreetMap
- Intelligence: deterministic NLP behind `NLPProvider`, with OpenAI/xAI adapter stubs
- Research layer: standalone engine, 10 reusable skills, lean agent orchestration, `gapscout` CLI

## Runtime modes

1. **Zero-friction local/test:** SQLite file, no paid APIs, no Docker required.
2. **Full local stack:** `docker compose up` with PostGIS/pgvector, Redis, backend, frontend.
3. **Zero-paid-API research mode:** deterministic provider, `max_cost_usd=0`, scheduler disabled.

## Request flow (existing SaaS MVP)

1. User authenticates; JWT carries `user_id` and `org_id`.
2. Every dataset, review, analysis, and report query filters by `org_id`.
3. Import normalizes geography, deduplicates, classifies, and stores provenance.
4. Analysis filters by city/ZIP/radius/industry, scores opportunities, and stores findings with review IDs.
5. Evidence endpoints return the exact source reviews.

The MVP dashboard, auth, ingestion, analysis, and report routes are unchanged.

## Agent-first modular architecture

GapScout now supports three commercialization surfaces from one intelligence core:

1. Reusable AI research skills (`skills/<skill-name>/`)
2. An autonomous market research agent team (`backend/app/orchestration/`)
3. The customer-facing SaaS platform (existing Next.js dashboard plus new research-job APIs)

```
Dashboard / CLI / API / authorized agent
                │
                ▼
     Research orchestrator (roles, DAG, jobs)
                │
                ▼
     Reusable skills (SKILL.md + schema + run.py)
                │
                ▼
     Standalone engine (`backend/app/engine`)
                │
                ├── app.intelligence.scoring.score_slice   ← Scoring v2 can replace this module
                ├── app.intelligence.classifier / provider
                └── app.geo catalog + haversine            ← live geo adapters can replace this later
```

## Intelligence boundary

Scoring never calls an LLM. `GAPSCOUT_NLP_PROVIDER` can select `deterministic` (default), `openai`, or `xai`. The OpenAI/xAI adapters currently fall back to the deterministic engine and do not make remote calls.

Research orchestration uses the same rule: deterministic Python performs calculations; language-model providers are blocked unless credentials, a positive spending limit, and founder authorization are all present.

## Research skills

Each skill is independently executable as a Python function, CLI command, FastAPI endpoint, or orchestrated agent step:

- `market-discovery`
- `competitor-intelligence`
- `consumer-demand-analysis`
- `geographic-analysis`
- `economic-feasibility`
- `opportunity-scoring`
- `acquisition-analysis`
- `agency-prospecting`
- `evidence-validation`
- `report-generation`

## Orchestration

Ten operational research roles share SQLite job state, execution logs, evidence citations, and licensing tags. Independent analyst stages run in parallel. Guardrails include spending limits, iteration/retry limits, human approval for remote providers or schedules, permitted caching, and failure recovery via persisted task state.

Scheduled execution is implemented as an interface and remains disabled unless both `GAPSCOUT_SCHEDULER_ENABLED=1` and `GAPSCOUT_FOUNDER_AUTHORIZED_SCHEDULES=1`.

Commercial research excludes `synthetic_demo` records unless `allow_synthetic` / `--allow-synthetic` is set. Dataset origins are `synthetic_demo`, `authorized_import`, `real_public`, `mixed`, or `unknown`. Unresolved locations are rejected; records missing coordinates are excluded and counted.

Each research role records whether it currently uses deterministic calculations, rule-based NLP, external data retrieval, LLM reasoning, or simulated/placeholder functionality. The `$0.00` development mode uses deterministic calculations and rule-based NLP only.

## Merge boundaries with parallel branches

- `feature/scoring-v2` should change `app.intelligence.scoring` (and related tests/docs). The `opportunity-scoring` skill calls `score_slice` and does not copy the formula.
- `feature/live-market-data` should extend geography/data loading. The `geographic-analysis` skill currently uses `catalog_haversine` and records that live Overture/Census adapters are reserved for that branch.
