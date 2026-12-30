# GapScout integration rehearsal

Private review only. Inputs are PR 1 at 7bbf4150, PR 2 at 75b15645 and PR 3 at e28ecf8b. No merge into develop or main. Recheck subsequent PR updates before promotion.

## Workflow

Run pytest -q in backend. The agent integration tests cover the v2 scoring path, geographic adapter, exclusion of out-of-radius records, category relevance and separation of public candidates from synthetic review signals. The cached catalog test requires the committed snapshot. Run npm ci, npm run typecheck and npm run build in frontend.

For a demonstration in backend run

    python -m app.cli research --location "San Jose, CA" --radius 15 --industry any --budget 100000 --opportunities 5 --output pdf --allow-synthetic

The local demo generated a PDF with all twelve sections using a locally regenerated synthetic seed. The local checkout lacked the binary geographic snapshot. The repository CI run is required for snapshot validation.

Phase 2B adds a San Jose real-public demand snapshot. Default commercial research for San Jose no longer requires `--allow-synthetic`. Review-derived Scoring v2 tiers remain unavailable until authorized reviews or first-party surveys are supplied.

## Limits

- The research workflow uses scoring v2 with v1 retained for comparison. The CLI omits radius population. The geographic API separately labels approximate ZCTA population or marks it unavailable. No inferred population is used to score a radius.
- The cached public catalog has partial coverage. Direct matches are conservative category heuristics. They cannot confirm capacity, opening status or actual demand. Duplicate IDs are removed within the radius. Multiple IDs per business remain possible.
- Commercial imports require a rights declaration. This is a user assertion, not independent license verification.
- The geographic API supports coordinates and ZCTAs. The CLI still uses catalog city and ZIP centers. Candidate relevance is heuristic. Do not publish reports based on demo evidence.

## Phase 2C Integration Report — 2026-12-23

Private review only. This temporary branch combines the independently reviewed Phase 2A integration base with PR #4 and the updated PR #5. `main` and `develop` were not modified. PR #4 and PR #5 remain open and unmerged.

### Branch topology

Created `integration/phase-2c-combined` from `integration/gapscout-independent-review` and merged with `git merge --no-ff`. No squash and no rebase.

| Ref | SHA |
|-----|-----|
| `integration/gapscout-independent-review` | `7059f7dd2d5aca00415720f0c124a91269cd0cbe` |
| PR #4 `feature/phase-2b-real-demand` | `5bd562bcac167bcf45924c76418a85c7f9956c66` |
| PR #5 `feature/phase-2c-consumer-demand` | `6c6cc93e985a689eb025d435e194253af0100612` |
| Merge of PR #4 into `integration/phase-2c-combined` | `327fa1441e255f292543df4af85e5ba1e565d147` |
| Merge of PR #5 into `integration/phase-2c-combined` | `3fa6db29e5ef65e6b3b6d84fc19ae713c700d6d2` |
| Merge of updated PR #5 follow-up | `ebdd191e73d99ef0ea2d5a77052fa342596c9606` |
| Merge of PR #5 review fixes | `924cb4fa9f881b029219b58e0841aa22b1c05f5d` |
| Merge of PR #5 ingest fixes | `c056744357152a1dbf65a8678f38d57e98159d13` |
| `main` / `develop` | `3345b8ed83e915c639afbe1c902bfebfae0fe34a` (untouched) |

History preserved:

```
* c056744 Merge updated PR #5 ingest fixes into Phase 2C integration
* 6c6cc93 Keep distinct feedback IDs and dates through ingest
* 924cb4f Merge updated PR #5 review fixes into Phase 2C integration
* eb62f67 Fix tenant-safe feedback IDs and remaining ranking leaks
* ebdd191 Merge updated PR #5 cleanup follow-up into Phase 2C integration
* 361b0cb Fix Phase 2C ingest regressions from the cleanup pass
* 7cc3fb8 Document the Phase 2C combined integration verification
* 3fa6db2 Merge PR #5 phase 2C consumer demand into Phase 2C integration
* 327fa14 Merge PR #4 phase 2B real demand into Phase 2C integration
* e736fc4 Harden Phase 2C mapping, geo filters, and transaction provenance
* 5bd562b Exclude ungeocoded audits and gate commercial eligibility first
* 7059f7d Unify PR 3 competitor classification and align geographic analysis to the review center
```

### Eight cleanup fixes verified on PR #5 head `6c6cc93e`

1. Generic customer `name` is not mapped to `external_id`. Google Business Profile flattening uses `reviewId` / `review_id` / `external_id` only.
2. City filters exclude records whose city is missing, unknown, or unmatched. An unknown requested city excludes every record. Labels such as `San Jose, CA` resolve to San Jose.
3. Willingness-to-pay amounts must be finite and positive. `NaN`, `Infinity`, `-Infinity`, `<= 0`, booleans, and non-numeric strings do not classify monetary evidence.
4. Mixed timestamps (ISO strings, date-only strings, US dates, spreadsheet serials, epoch seconds/milliseconds, `datetime`/`date` objects) normalize to ISO-8601. Invalid values become `None` without crashing.
5. Explicit `column_mapping` values of `null` or `""` unmap the field and do not fall back to auto-mapping.
6. Survey create/submit keep omitted latitude/longitude as `null`. Empty inputs are not coerced to `0`. Ranges are validated as `-90..90` and `-180..180`.
7. Repeat-purchase counts require a strict integer `>= 2`. Booleans, floats, negatives, `NaN`/`inf`, and non-numeric strings are rejected.
8. Verified purchases require server-side connector attestation (`server_transaction_attestation=True` on channel `authenticated_commerce_connector`). User uploads and survey submissions that claim `verified=true`, `source="stripe"`, and fabricated processor metadata remain self-reported.

Focused regression tests for these eight items are in `backend/tests/test_consumer_demand.py`.

### Verification on `integration/phase-2c-combined` at merge head `c0567443`

- `cd backend && pytest -q` → **182 passed**
- `cd frontend && npm run lint && npm run typecheck && npm run build` → lint clean, typecheck clean, production build succeeded (19 routes)
- End-to-end commercial research, zero synthetic evidence:

```
python -m app.cli research --location "San Jose, CA" --radius 15 --industry any --budget 100000 --opportunities 5 --output json --no-cache
```

Result:

- `status`: `complete`
- `cost_usd`: `0.0`
- `data_origin`: `real_public`
- `allow_synthetic`: `false`
- `synthetic_records`: `0`
- `real_public_evidence_count`: `76`
- `ranking_eligibility`: `ineligible_missing_consumer_demand`
- `evidence_sufficiency.level`: `insufficient_evidence`
- `evidence_backed_opportunity_ranking.status`: `ineligible`
- `consumer_demand_analysis.authorized_customer_reviews`: `0`
- `consumer_demand_analysis.first_party_surveys`: `0`
- twelve report sections generated

Commercial ranking stayed withheld because no authorized consumer-demand evidence was supplied. Civic, website, and ACS records were not treated as consumer demand.

### Merge and spend confirmation

- `main` and `develop` remain at `3345b8ed83e915c639afbe1c902bfebfae0fe34a`
- PR #4 (`feature/phase-2b-real-demand`) remains open and unmerged
- PR #5 (`feature/phase-2c-consumer-demand`) remains open and unmerged
- Spend `$0`. No public deployment. No survey sends or outreach. Phase 2D was not started.

## Phase 2C Integration Report update — 2026-12-30

Private review only. PR #5 was updated after previously unreplied Bugbot findings on `8e157481` and the integration branch. The updated PR #5 head was merged into `integration/phase-2c-combined` with `git merge --no-ff`. `main` and `develop` were not modified. PR #4, PR #5, and PR #6 remain open and unmerged.

### Branch topology

| Ref | SHA |
|-----|-----|
| `integration/gapscout-independent-review` | `7059f7dd2d5aca00415720f0c124a91269cd0cbe` |
| PR #4 `feature/phase-2b-real-demand` | `5bd562bcac167bcf45924c76418a85c7f9956c66` |
| PR #5 `feature/phase-2c-consumer-demand` | `90ec7ad1addc60a5f41398a0296fe4045c48951e` |
| Merge of updated PR #5 into `integration/phase-2c-combined` | `c5d1229c99eb494ee75975259ddf3bdc89359b3c` |
| `main` / `develop` | `3345b8ed83e915c639afbe1c902bfebfae0fe34a` (untouched) |

### Review fixes verified on PR #5 head `90ec7ad1`

1. Survey creation accepts catalog labels that contain `&`, including `Ice cream & dessert shops`, `Gyms & fitness centers`, and `Beauty & wellness services`.
2. Identifier digests and stored `content_hash` values are HMAC-keyed with the server secret. Unsalted SHA-256 prefixes of phone numbers or emails are not stored or returned.
3. Reuploads still match previously stored hashes, including legacy post-redaction hashes and hashes computed from `[redacted-email]` / `[redacted-phone]` contact IDs. Distinct contact IDs in one upload remain distinct.
4. Mixed evidence batches keep coordinate-only places in `geographic_coverage` even when other records have a ZIP or resolved city.
5. Unix timestamps from before 2001, including `946684800`, normalize instead of being discarded.
6. A city-only label collapses with a same-city ZIP even when that ZIP is missing from the partial catalog, such as San Jose `95123`.
7. Industry-specific commercial queries already scope `consumer_records`, sufficiency, and ranking unlock to the requested industry.
8. Reuploads of pre-2001 epoch dates that were previously discarded still match rows stored with an empty stamp. Those empty-stamp aliases do not collapse distinct dates in the same file or against already dated stored rows.

### Verification on `integration/phase-2c-combined` at merge head `c5d1229c`

- `cd backend && pytest -q` → **188 passed**
- `cd frontend && npm run lint && npm run typecheck && npm run build` → lint clean, typecheck clean, production build succeeded (19 routes)
- End-to-end commercial research, zero synthetic evidence:

```
python -m app.cli research --location "San Jose, CA" --radius 15 --industry any --budget 100000 --opportunities 5 --output json --no-cache
```

Result:

- `status`: `complete`
- `cost_usd`: `0.0`
- `data_origin`: `real_public`
- `allow_synthetic`: `false`
- `synthetic_records`: `0`
- `real_public_evidence_count`: `76`
- `ranking_eligibility`: `ineligible_missing_consumer_demand`
- `evidence_sufficiency.level`: `insufficient_evidence`
- `evidence_backed_opportunity_ranking.status`: `ineligible`
- `consumer_demand_analysis.authorized_customer_reviews`: `0`
- `consumer_demand_analysis.first_party_surveys`: `0`
- twelve report sections generated

Commercial ranking stayed withheld because no authorized consumer-demand evidence was supplied. Civic, website, and ACS records were not treated as consumer demand.

### Merge and spend confirmation

- `main` and `develop` remain at `3345b8ed83e915c639afbe1c902bfebfae0fe34a`
- PR #4 (`feature/phase-2b-real-demand`) remains open and unmerged
- PR #5 (`feature/phase-2c-consumer-demand`) remains open and unmerged
- PR #6 (`integration/phase-2c-combined`) remains open and unmerged
- Spend `$0`. No public deployment. No survey sends or outreach. Phase 2D was not started.
