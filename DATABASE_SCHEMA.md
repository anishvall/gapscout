# Database schema

SQLAlchemy models live in `backend/app/models.py`. Alembic revision `001_initial` creates the same tables.

All tenant-owned tables include `org_id`. Queries in the API always filter by the authenticated user's organization.

## Tables

### organizations
- `id` UUID string PK
- `name`
- `created_at`

### users
- `id`, `org_id` FK, `email` unique, `hashed_password`, `full_name`, `role`, `created_at`

### datasets
- `id`, `org_id`, `name`, `source_type` (`csv` | `json` | `synthetic_seed`)
- `is_synthetic`, `record_count`, `duplicate_count`
- `provenance_note`, `license_note`, `expires_at`, `created_at`

### businesses
- `id`, `org_id`, `dataset_id`, `name`, `industry`, `city`, `zip_code`, `address`, `lat`, `lng`, `is_synthetic`
- Unique: `(org_id, dataset_id, name, city)`

### reviews
- `id`, `org_id`, `dataset_id`, `business_id`, `external_id`, `text`, `rating`, `reviewed_at`
- `source`, `source_url`, `city`, `zip_code`, `industry`, `lat`, `lng`
- `is_synthetic`, `content_hash`, `expires_at`, `created_at`
- Unique: `(org_id, dataset_id, content_hash)` for deduplication

### review_classifications
- One row per review: sentiment, aspects, complaints, requests, unmet needs, purchase intent, willingness to pay, travel minutes, competitor weaknesses, explicit statements, inferred conclusions, classifier version

### analyses
- Saved or unsaved market analyses with filters and a JSON `results` payload, including evidence review IDs

### saved_searches
- Pointer from a user/org to a saved analysis

### audit_logs
- Reserved for action logging

### geo_snapshots / geo_markets / geo_industry_stats / geo_boundaries / geo_competitors
- Global real-public geographic reference tables, not tenant review stores
- Every row carries `data_origin = real_public`
- `geo_competitors` stores Overture place IDs and coordinates and is never joined to synthetic review businesses
- Alembic revision `002_live_geo` creates these tables; SQLite `create_all` does the same for local/test

## Local vs Docker

- SQLite: `backend/gapscout.db` (gitignored)
- Docker Compose: PostgreSQL 16 with PostGIS and pgvector. The MVP stores lat/lng as floats and uses haversine distance; PostGIS/pgvector are provisioned for later geospatial and embedding work.
