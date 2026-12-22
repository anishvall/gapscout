# GapScout integration rehearsal

Private review only. Inputs are PR 1 at 7bbf4150, PR 2 at 75b15645 and PR 3 at be45cc23. No merge into develop or main. Recheck subsequent PR updates before promotion.

## Workflow

Run pytest -q in backend. The agent integration tests cover the v2 scoring path, geographic adapter, exclusion of out-of-radius records, category relevance and separation of public candidates from synthetic review signals. The cached catalog test requires the committed snapshot. Run npm ci, npm run typecheck and npm run build in frontend.

For a demonstration in backend run

    python -m app.cli research --location "San Jose, CA" --radius 15 --industry any --budget 100000 --opportunities 5 --output pdf --allow-synthetic

The local demo generated a PDF with all twelve sections using a locally regenerated synthetic seed. The local checkout lacked the binary geographic snapshot. The repository CI run is required for snapshot validation.

## Limits

- The research workflow uses scoring v2 with v1 retained for comparison. Population remains unavailable for circles. City demographics are separate context. No inferred population is used to score a radius.
- The cached public catalog has partial coverage. Direct matches are conservative category heuristics. They cannot confirm capacity, opening status or actual demand. Duplicate IDs are removed within the radius. Multiple IDs per business remain possible.
- Commercial imports require a rights declaration. This is a user assertion, not independent license verification.
- Pending the upstream geographic refinement, this rehearsal does not implement arbitrary coordinate entry, exact ZIP polygon analysis or calibrated classification confidence. Do not publish reports based on demo evidence.
