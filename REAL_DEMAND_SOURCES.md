# Real consumer demand sources — Phase 2B

Date: 2026-12-23  
Market: San Jose, California  
Cost: **$0**. No paid APIs, no API keys, no public deployment.

This audit covers eight consumer-demand channels. Only sources with clear public-domain, open-data, or commercially permissible rights were ingested. Civic records, ACS context, permits, business-formation statistics, and public website attributes are labeled as those evidence types. They are not customer reviews, stated willingness to pay, or verified transactions.

Not legal advice.

## Channel audit

### 1. Authorized customer reviews

**Status:** intake supported; no live third-party review corpus ingested.

GapScout already accepts tenant CSV/JSON imports when the uploader asserts commercial rights. Phase 2B adds:

- `backend/data/templates/authorized_review_export_template.json` — template only, not mixed into San Jose counts
- `backend/app/demand/intake.py` — requires `rights_declaration` and `commercial_rights=true`

Verification requirements before a real export can enter commercial research:

1. The business owner, licensee, or other rights holder authorizes the export.
2. The declaration is stored with the records.
3. Records are tagged `authorized_import`.
4. Review text may support Scoring v2 tiers 1–4. Tiers 5–8 stay unavailable unless structured quote, commitment, or transaction provenance is supplied.

Yelp, Google Maps/Reviews, TripAdvisor, and similar platforms are **not** authorized sources. API access is not a commercial analytics license.

### 2. Search demand data

| Option | Cost | Commercial posture | Phase 2B decision |
|--------|------|--------------------|-------------------|
| Google Trends website | Free to view | Scraping / automated collection is not a documented commercial license | Not used |
| Google Ads Keyword Planner | Requires Ads account | Tied to Google Ads terms; not a free research API | Not used; founder budget/account required |
| Commercial keyword APIs | Paid | Requires founder approval | Not activated |
| Census / municipal files | Free | No search-query volumes | Used only as non-search context |

**Finding:** no free, commercially permissible local search-demand feed was activated. Search-demand APIs that need spend or an ads account require founder approval.

### 3. Community discussions

| Source | Finding | Decision |
|--------|---------|----------|
| Reddit Data API | Approval required for access; commercial use needs explicit written approval | Not used |
| Nextdoor | No commercially permissible bulk research license for this product | Not used |
| X / Meta / TikTok | Paid, restricted, or researcher-only | Not used |
| San Jose 311 open data | CC0 civic service requests published by the city | Ingested as `civic_service_request` |

311 narratives are resident reports to municipal government. They are **not** customer reviews of private businesses.

### 4. Competitor websites

Public homepages may be read only after a `robots.txt` check, with a descriptive User-Agent, strict timeouts, no headless browser, and no bot-wall bypass.

Extracted facts only:

- HTTP reachability
- published online booking / ordering / appointment links
- JSON-LD / schema.org `openingHours` when present
- explicit service keywords on the public homepage

Missing fields are stored as `unavailable`. Page copyright remains with the site owner. GapScout stores factual observations and the source URL, not a copy of the site.

Overture Maps Places supplies the public website URLs. The committed geographic snapshot did not store websites, so Phase 2B looks up URLs for the same San Jose Overture IDs from the public Places release.

### 5. Public service availability

Service-availability gaps are measured from:

- the website audit above
- Overture place metadata already in the live geographic snapshot (category, coordinates, operating status when present)

Hours, weekend coverage, online booking, and mobile-service disclosure are recorded only when published. Absence is `unavailable`, not a guessed capability.

### 6. First-party customer surveys

Phase 2B adds a structured intake schema and template:

- `backend/data/templates/first_party_survey_template.json`
- loader maps answers onto Scoring v2 tiers 1–5 when those fields are present
- transaction tiers stay unavailable unless structured transaction provenance is supplied

Template rows are rejected by the live loader and are not mixed into San Jose demand counts. No outreach or live survey collection was performed.

### 7. Open government datasets

Live endpoints verified on 2026-12-23:

| Source | URL | License | Role |
|--------|-----|---------|------|
| San Jose 311 Service Requests (2026 CSV) | `https://data.sanjoseca.gov/dataset/311-service-request-data` | CC0 | Civic service-request activity |
| San Jose Active Building Permits | `https://data.sanjoseca.gov/dataset/active-building-permits` | CC0 | Permit / construction activity |
| ACS 2020–2024 B11001, B08301, B25003, B25001 | `https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/` | Public domain; Census non-endorsement notice required | Household, commute, tenure context |
| Census Business Formation Statistics | `https://www.census.gov/econ/bfs/csv/bfs_monthly.csv` and county workbook | Public domain | Formation filings; California / Santa Clara County, not customer demand |
| Existing ACS/CBP/Overture geographic snapshot | `backend/data/live_geo/` | Census + Overture licenses already documented | Population and competitor supply |

San Jose `robots.txt` disallows generic `/api/` crawling. The portal developer documentation publishes the specific CSV download URL for licensed public files. The refresh script requests only those documented file downloads.

San Jose business-tax bulk data is **not** an open download. The city lookup is interactive, and bulk extracts require a paid special request. Not used.

Santa Clara County food-facility inspections returned live public records at `https://data.sccgov.org/resource/2u2d-8jej.json`, but the dataset license is unspecified. Those records were **not** ingested into the commercial snapshot.

### 8. Licensed consumer data providers

The following require founder approval and were **not activated**:

| Provider | Typical use | Why not activated |
|----------|-------------|-------------------|
| Placer.ai | Foot traffic | Paid license |
| SafeGraph / Dewey | POI and spend | Paid license |
| Data Axle | Business / consumer files | Paid license |
| Yelp commercial enterprise | Reviews / insights | Negotiated license; self-serve API is not sufficient |
| Google Places Aggregate | POI counts | Paid API; caching and Customer Value rules apply |

No spend was authorized.

## Measured live counts (retrieved 2026-12-23T00:23:07+00:00)

| Source | Count |
|--------|-------|
| San Jose 2026 311 service requests | 327,895 rows |
| San Jose active building permits | 17,168 rows |
| ACS 2020–2024 San Jose households | 328,550 |
| ACS renter-occupied units | 145,219 |
| ACS housing units | 345,066 |
| ACS workers 16+ working from home | 102,421 |
| Census BFS California monthly rows | 485 |
| Santa Clara County BFS workbook | available |
| San Jose Overture places in committed geo snapshot | 12,109 |
| Those places with a published website URL | 8,042 |
| Public homepages audited | 50 |
| Homepages reachable | 40 |
| robots.txt disallows | 3 |
| Booking/ordering signal published | 30 |
| JSON-LD / schema.org hours published | 7 |

Owner, applicant, and contractor names from the permits file were not stored.

## Snapshot and refresh

```bash
cd backend
PYTHONPATH=. python scripts/fetch_real_demand_sj.py
```

Committed snapshot: `backend/data/real_demand/san_jose_real_demand.json`

Every ingested source carries `data_origin: "real_public"`, `commercial_rights: true`, source URL, retrieval timestamp, license, and attribution.

## Honesty rules

- 311 ≠ customer reviews
- Permits and business applications ≠ consumer demand
- ACS households ≠ willingness to pay
- Website gaps ≠ verified competitor weakness from reviews
- Scoring v2 tiers 1–8 stay unavailable in commercial San Jose research until authorized reviews or first-party surveys are supplied
- Templates never enter live demand counts
