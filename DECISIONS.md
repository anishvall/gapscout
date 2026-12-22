# Decision log

| Date | Decision | Reason |
|------|----------|--------|
| 2026-12-22 | FastAPI + Next.js + SQLite fallback | Matches founder stack and zero-friction tests |
| 2026-12-22 | Deterministic NLP as default | Runs with zero paid API keys |
| 2026-12-22 | `NLPProvider` interface with OpenAI/xAI stubs | Allows later benchmarking without changing scoring |
| 2026-12-22 | Leaflet + OpenStreetMap | Interactive map without a paid Mapbox token |
| 2026-12-22 | Synthetic 1,640-review Bay Area seed | Real licensed review APIs are not yet authorized |
| 2026-12-22 | Haversine radius on lat/lng | Works on SQLite and Postgres; PostGIS reserved for later |
| 2026-12-22 | No public deploy | Founder constraint |
| 2026-12-22 | Default analysis dataset is the largest tenant dataset | Prevents a tiny CSV upload from silently replacing the seed |
| 2026-12-22 | Research docs COMPETITORS/DATA_SOURCES/etc. deferred | Separate workstreams will merge them |
| 2026-12-22 | Scoring v2 default; Scoring v1 preserved | Independent review found v1 insufficient supply scaled with raw review volume |
| 2026-12-22 | v2 excludes estimated profitability from measured opportunity | Unverified profit priors must not inflate measured demand |
| 2026-12-22 | Missing population leaves providers-per-10k unavailable | This branch does not fetch live census data or invent denominators |
