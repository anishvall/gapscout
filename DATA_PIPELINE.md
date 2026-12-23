# Data pipeline

## Sources currently in the product

| Source | Status | Licensing note |
|--------|--------|----------------|
| User-authorized CSV import | Fully implemented and tested | User asserts they have rights to upload. GapScout stores records only for that tenant. |
| User-authorized JSON import | Fully implemented and tested | Same as CSV. |
| GapScout synthetic Bay Area seed | Synthetic data | Generated for development. Not consumer review content. |
| Yelp, Google Maps, Google Business Profile, Nextdoor, Reddit, X, Facebook, Instagram, TikTok, TripAdvisor, Trustpilot | Planned functionality | **API availability does not automatically grant commercial analytics rights.** No live connector is enabled. |
| Census ACS 5-year, CBP/ZBP, TIGERweb/Gazetteer | Fully implemented and tested | Real public data. Commercial use allowed with Census attribution and non-endorsement notice. |
| Overture Maps Places | Fully implemented and tested | Real public competitor locations under CDLA-Permissive-2.0 / Apache-2.0. No reviews. |
| San Jose 311 and active building permits | Fully implemented and tested | Real public data. City of San Jose CC0. Civic requests and permits are not customer reviews. |
| ACS household / commute / tenure context and BFS | Fully implemented and tested | Real public Census data with non-endorsement notice. |
| Public homepage service-availability audit | Fully implemented and tested | Factual observations after robots.txt checks. Missing fields stay unavailable. |
| First-party surveys and authorized review exports | Fully implemented and tested | CSV/JSON/XLSX/XLS upload, column mapping, dedup, PII redaction, rights declarations, and manual survey collection. See `docs/PHASE_2C_CONSUMER_DEMAND_SOURCES.md` and `docs/CONSUMER_DATA_PROCUREMENT.md`. |
| BLS wage context | Planned functionality | Public data still requires checking each dataset's license and attribution rules. |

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

## Live geographic intelligence

Real public market context is ingested separately from reviews.

Sources fetched on 2026-12-22 and cached in `backend/data/live_geo/`:

| Source | Vintage | Access used |
|--------|---------|-------------|
| ACS 5-year B01003, B19013, B01002, B01001 | 2020-2024 latest; 2019-2023 prior population | Keyless Census table-based summary files |
| County Business Patterns | 2023 | `cbp23co.zip` |
| ZIP Business Patterns | 2023 | `zbp23detail.zip` |
| Gazetteer places | 2025 | `2025_Gaz_place_national.zip` |
| TIGERweb incorporated places and ZCTAs | Current TIGERweb | GeoJSON query |
| Overture Maps Places | 2026-12-16.0 | Public S3 GeoParquet via DuckDB |

The Census Data API now requires a free API key. This pipeline uses the Bureau's public bulk files so local runs and CI do not need a key or a paid service.

Refresh command:

```bash
cd backend
PYTHONPATH=. python scripts/fetch_live_geo.py
```

Each cached record carries `data_origin: "real_public"`, source, vintage, license, attribution text, and `retrieved_at`. Review datasets remain tagged `synthetic_demo` or `authorized_import`.

City assignment for Overture places uses TIGER place polygons. Industry mapping uses Overture `taxonomy` / `basic_category` and Census NAICS codes. NAICS 722515 cannot split coffee shops from ice cream/snack bars; Overture categories can.

Each mapped place keeps its original Overture `basic_category` and `taxonomy_primary` as `source_*` fields. A second classification step assigns `direct_competitor`, `close_substitute`, `indirect_competitor`, `adjacent_industry`, or `unclassified`, plus a confidence level and rule name. Car washes are not direct mobile-detailing providers unless mobile detailing evidence is present. Bakeries are not direct ice-cream competitors unless frozen-dessert evidence is present.

Geographic queries support city, ZIP/ZCTA, radius, and lat/lng scopes. Every geographic result includes `geographic_scope` metadata. Radius population is estimated from catalog ZCTA centroids or marked unavailable. Citywide ACS population is never silently reused for a ZIP or radius query.

Data-quality fields include duplicate-candidate counts, unknown operating status, missing coordinates, classification-confidence distribution, source release, and retrieval date.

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
1. synthetic demonstration data,
2. files the user uploads as authorized imports,
3. real public geographic and supply data from Census and Overture, and
4. real public San Jose civic, ACS household, permit, business-formation, and website-availability records.

Default commercial `gapscout research` for San Jose loads `backend/data/real_demand/san_jose_real_demand.json` and does not load the synthetic seed. Refresh with `PYTHONPATH=. python scripts/fetch_real_demand_sj.py`.

Radius searches reuse the Phase 2A geographic methodology: population is the catalog ZCTA-centroid aggregation for the requested radius, or unavailable. Citywide San Jose ACS population is not substituted into a radius query.

Research metadata reports five coverage counts: `total_source_records_scanned`, `aggregate_statistics_count`, `retained_evidence_records`, `geographically_matched_evidence`, and `commercially_eligible_evidence`.

Review findings and real geographic metrics are stored, labeled, and exported separately. Commercial use of third-party review platforms requires a separate license review. Possessing an API key is not sufficient.

Required notices rendered with geographic outputs:

- This product uses U.S. Census Bureau data and is not endorsed or certified by the Census Bureau.
- Overture Maps Foundation Places attribution, including the Foursquare Apache-2.0 notice.
- TIGER/Line acknowledgement; boundaries are statistical, not legal land descriptions.
