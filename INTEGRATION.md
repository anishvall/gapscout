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
