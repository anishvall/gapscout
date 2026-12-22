# Architecture

## Stack

- Backend: Python 3.12, FastAPI, SQLAlchemy, Alembic, JWT, SlowAPI rate limiting, structlog
- Database: SQLite for local/test; PostgreSQL + PostGIS + pgvector in Docker Compose
- Cache: Redis in Docker Compose; in-process rate limiting works without Redis
- Frontend: Next.js App Router, TypeScript, Tailwind, Recharts, Leaflet + OpenStreetMap
- Intelligence: deterministic NLP behind `NLPProvider`, with OpenAI/xAI adapter stubs

## Runtime modes

1. **Zero-friction local/test:** SQLite file, no paid APIs, no Docker required.
2. **Full local stack:** `docker compose up` with PostGIS/pgvector, Redis, backend, frontend.

## Request flow

1. User authenticates; JWT carries `user_id` and `org_id`.
2. Every dataset, review, analysis, and report query filters by `org_id`.
3. Import normalizes geography, deduplicates, classifies, and stores provenance.
4. Analysis filters by city/ZIP/radius/industry, scores opportunities, and stores findings with review IDs.
5. Evidence endpoints return the exact source reviews.

## Intelligence boundary

Scoring never calls an LLM. `GAPSCOUT_NLP_PROVIDER` can select `deterministic` (default), `openai`, or `xai`. The OpenAI/xAI adapters currently fall back to the deterministic engine and do not make remote calls.
