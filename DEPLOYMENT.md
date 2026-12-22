# Deployment

**Public deployment is not authorized.** Do not publish this app or incur paid hosting costs without explicit founder approval.

## Local SQLite

See `README.md`.

## Local Docker Compose

```bash
docker compose up --build
```

Services: PostGIS/pgvector Postgres, Redis, FastAPI, Next.js. Intended for a developer machine, not the public internet.

## Estimated monthly infrastructure cost (if later authorized)

These are planning ranges, not invoices:

| Item | Low-cost option | Estimated monthly |
|------|-----------------|-------------------|
| App host (single small VM) | Fly.io / Render / Hetzner | $5–$25 |
| Managed Postgres | Neon / Supabase / RDS small | $0–$25 |
| Redis | optional at MVP scale | $0–$10 |
| Object storage / backups | | $1–$5 |
| Domain | | ~$1 |
| **Total excluding data licenses and LLM usage** | | **about $10–$65** |

Target from the founder brief: keep initial infrastructure below $150/month excluding commercial data licensing and heavy AI usage.

## Secrets

Copy `.env.example` to `.env`. Never commit `.env`.
