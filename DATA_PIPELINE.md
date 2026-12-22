# Data pipeline

## Sources currently in the product

| Source | Status | Licensing note |
|--------|--------|----------------|
| User-authorized CSV import | Fully implemented and tested | User asserts they have rights to upload. GapScout stores records only for that tenant. |
| User-authorized JSON import | Fully implemented and tested | Same as CSV. |
| GapScout synthetic Bay Area seed | Synthetic data | Generated for development. Not consumer review content. |
| Yelp, Google Maps, Google Business Profile, Nextdoor, Reddit, X, Facebook, Instagram, TikTok, TripAdvisor, Trustpilot | Planned functionality | **API availability does not automatically grant commercial analytics rights.** No live connector is enabled. |
| Census, BLS, municipal open data | Planned functionality | Public data still requires checking each dataset's license and attribution rules. Scoring v2 accepts a supplied population for providers-per-10k and otherwise marks density unavailable. This branch does not fetch live census tables. |

No platform scraping is implemented. The product must not bypass authentication, robots rules, or access controls.

## Ingestion methodology

1. Parse CSV (`DictReader`) or JSON (array, or object with `reviews` / `records` / `data` / `items`).
2. Require `business_name` and review text (`review_text` / `text` / `review`).
3. Normalize ZIP to 5 digits and city via alias table or ZIP lookup.
4. Normalize industry via slug, label, or keyword.
5. Fill missing coordinates from ZIP or city centroid when the city is in the 8-city catalog.
6. Compute SHA-256 content hash of business + city + text + reviewed_at.
7. Skip duplicates within the import and enforce unique `(org_id, dataset_id, content_hash)`.
8. Classify each inserted review through `NLPProvider`.
9. Store provenance, license note, synthetic flag, and expiration metadata.

Default expiration for user imports: 365 days. Synthetic seed: no expiration.

## Cleaning and deduplication

- Empty name or text rows are dropped.
- Duplicate rows in the synthetic seed (12 copies) are removed at ingest.
- Dedup is exact-content, not fuzzy near-duplicate detection.

## Classification

Default provider: `deterministic-lexicon-v1`.

Extracts:
- aspect mentions
- complaint categories
- explicit requests
- willingness-to-pay language
- travel minutes
- purchase intent
- explicit statements vs inferred conclusions

OpenAI and xAI adapters exist as stubs. They currently return deterministic labels and make no remote calls.

## Scoring inputs and provenance

Analysis scoring consumes classified review records plus:
- business/provider counts from the filtered slice
- review timestamps and coordinates already stored at ingest
- optional population supplied on the analysis request

Scoring v2 records:
- timestamp coverage and observation span
- geographic coverage and whether coordinates look coarse or centroid-imputed
- population status (`supplied` or `unavailable`)
- providers per 10,000 residents when population is supplied
- observed rates and continuously shrunk estimated rates
- eight demand/purchasing evidence tiers, with uncollected tiers marked unavailable
- data freshness from the newest review timestamp

Quote requests, financial commitments, verified transactions, and repeat transactions are not extracted from ordinary review text. Those tiers stay unavailable unless the corresponding fields are present on the review or classification record. Stated willingness-to-pay is never promoted to a verified transaction.

Synthetic demonstration reviews remain labeled synthetic. Geographic fields on the synthetic seed are demonstration coordinates, not live Overture/Census extracts. Live geographic intelligence is a separate workstream and is not mixed into the synthetic review corpus by this scoring change.

When population is omitted, Scoring v2 does not invent a census figure. Insufficient supply falls back to a flagged rate-based formula, and confidence records `providers_per_10k` as unavailable.

## Clustering

Complaints are grouped by category. Requests are grouped by request kind, plus a `travel_gap` bucket for trips of 20+ minutes. This is rule clustering, not embedding clustering. pgvector is provisioned in Docker for later semantic clustering.

## Geographic matching

Catalog cities: San Jose, Campbell, Los Gatos, Cupertino, Santa Clara, Saratoga, Sunnyvale, Santa Cruz.

Analysis filters:
- city name
- ZIP (maps to city and a stable centroid offset)
- radius in miles via haversine distance

Architecture is catalog-driven so additional metros can be added without rewriting the pipeline.

## Data retention

- Tenant isolation by `org_id`
- Import expiration metadata stored on dataset and review
- Deletion/export workflows for consumer privacy requests are planned functionality
- No automated backup job in the MVP

## Evidence traceability

Every major finding stores `evidence_review_ids`. Scoring v2 explanations also return supporting review IDs for each sub-score. The evidence API returns:
- exact review text
- business, city, source
- dataset provenance and license note
- explicit statements
- inferred conclusions
- synthetic flag

Reports repeat the synthetic/imported disclaimer.

## Licensing status

The MVP operates on:
1. synthetic demonstration data, and
2. files the user uploads as authorized imports.

Commercial use of third-party review platforms requires a separate license review. Possessing an API key is not sufficient.
