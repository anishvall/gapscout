# Market Discovery

Skill id: `market-discovery`  
Operational role: Research Director

## Purpose

Define the market slice, measure coverage, and produce the assignment executive summary.

## How to invoke

Python:

```python
from app.skills.registry import execute_skill
result = execute_skill("market-discovery", {"location": "San Jose, CA", "radius_miles": 15, "industry": "any"})
```

CLI:

```bash
python skills/market-discovery/run.py --input skills/market-discovery/examples/input.json
gapscout skill market-discovery --input skills/market-discovery/examples/input.json
```

API: `POST /api/skills/market-discovery/run`

Authorized agents call the same `execute()` function through the research orchestrator.

## Inputs

location, radius_miles, industry, dataset_path or inline reviews

See `schema.py` / `schema.json` and `examples/input.json`.

## Outputs

executive_summary, candidate_industries, sample_size, confidence

Every successful payload includes `status`, `data_origin`, `licensing`, `evidence`, `result`, `errors`, and `warnings`.

## Data source requirements

Authorized review dataset or the labeled synthetic Bay Area seed. Catalog geography from app.geo.

Zero-paid-API development mode uses the local deterministic classifier and the synthetic Bay Area seed unless an authorized dataset path is supplied.

## Evidence requirements

Each candidate industry lists evidence_review_ids from classified reviews.

Claims without source record IDs fail `evidence-validation`.

## Data licensing requirements

Propagate data_origin synthetic_demo | authorized_import | real_public and the matching license block.

Do not call Yelp, Google, Reddit, X, or other restricted review APIs from this skill.

## Error handling

Unknown location, missing dataset, or empty slice return status=error with a stable code.

The runner never raises across the skill boundary; failures become `status=error` envelopes.

## Execution

`run.py` is deterministic Python. Language models are not required for this skill in development mode.
