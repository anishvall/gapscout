# Geographic Analysis

Skill id: `geographic-analysis`  
Operational role: Geographic Intelligence Analyst

## Purpose

Filter the market by catalog centroid and haversine radius and summarize travel gaps.

## How to invoke

Python:

```python
from app.skills.registry import execute_skill
result = execute_skill("geographic-analysis", {"location": "San Jose, CA", "radius_miles": 15, "industry": "any"})
```

CLI:

```bash
python skills/geographic-analysis/run.py --input skills/geographic-analysis/examples/input.json
gapscout skill geographic-analysis --input skills/geographic-analysis/examples/input.json
```

API: `POST /api/skills/geographic-analysis/run`

Authorized agents call the same `execute()` function through the research orchestrator.

## Inputs

location, radius_miles, industry, dataset

See `schema.py` / `schema.json` and `examples/input.json`.

## Outputs

origin, cities, travel_gaps, supply_density_per_city, geo_provider

Every successful payload includes `status`, `data_origin`, `licensing`, `evidence`, `result`, `errors`, and `warnings`.

## Data source requirements

Existing Bay Area catalog and review lat/lng. Live Overture/Census is out of scope for this branch.

Zero-paid-API development mode uses the local deterministic classifier and the synthetic Bay Area seed unless an authorized dataset path is supplied.

## Evidence requirements

Travel-gap rows cite review IDs that mention drive time.

Claims without source record IDs fail `evidence-validation`.

## Data licensing requirements

Catalog geography is GapScout metadata; review points inherit dataset origin.

Do not call Yelp, Google, Reddit, X, or other restricted review APIs from this skill.

## Error handling

Unresolved locations return unknown_location.

The runner never raises across the skill boundary; failures become `status=error` envelopes.

## Execution

`run.py` is deterministic Python. Language models are not required for this skill in development mode.
