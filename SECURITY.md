# Security

## Current controls

- Passwords hashed with bcrypt via Passlib
- JWT bearer tokens with `user_id` and `org_id`
- Tenant isolation: dataset, analysis, evidence, and report queries filter by `org_id`
- Rate limiting via SlowAPI (default 120 requests/minute)
- Structured request logging
- CORS limited to configured origins
- `.env` files gitignored; `.env.example` contains placeholders only
- No public deployment in this MVP

## Known MVP limitations

- JWT is stored in browser `localStorage` (XSS risk). HttpOnly cookies are a follow-up.
- Default `SECRET_KEY` is for local development only and must be replaced before any shared environment.
- Docker Compose uses a local-only Postgres password `gapscout`.
- OpenAI/xAI adapters do not send data anywhere today.

## Data handling

- Import is tenant-scoped.
- Synthetic data is labeled.
- Reviewer personal names are not collected in the seed dataset.
- Do not import scraped platform data without a license that permits commercial analytics.

## Reporting

This is a defensive security note, not a penetration-test certificate.
