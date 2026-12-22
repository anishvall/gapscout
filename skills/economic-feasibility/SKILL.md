# Economic Feasibility

Skill id: `economic-feasibility`  
Operational role: Economic Analyst

## Purpose

Attach catalog startup-cost and earnings ranges and test them against the assignment budget.

## How to invoke

Python:

```python
from app.skills.registry import execute_skill
result = execute_skill("economic-feasibility", {"location": "San Jose, CA", "radius_miles": 15, "industry": "any"})
```

CLI:

```bash
python skills/economic-feasibility/run.py --input skills/economic-feasibility/examples/input.json
gapscout skill economic-feasibility --input skills/economic-feasibility/examples/input.json
```

API: `POST /api/skills/economic-feasibility/run`

Authorized agents call the same `execute()` function through the research orchestrator.

## Inputs

Market selectors plus budget

See `schema.py` / `schema.json` and `examples/input.json`.

## Outputs

ESTIMATE ranges, fits_budget flags

Every successful payload includes `status`, `data_origin`, `licensing`, `evidence`, `result`, `errors`, and `warnings`.

## Data source requirements

Industry planning ranges in app.geo.INDUSTRIES. Not verified financials.

Zero-paid-API development mode uses the local deterministic classifier and the synthetic Bay Area seed unless an authorized dataset path is supplied.

## Evidence requirements

Figures cite the industry catalog, not invented review claims.

Claims without source record IDs fail `evidence-validation`.

## Data licensing requirements

ESTIMATE labels required. No earnings guarantees.

Do not call Yelp, Google, Reddit, X, or other restricted review APIs from this skill.

## Error handling

Invalid budget types fail schema validation.

The runner never raises across the skill boundary; failures become `status=error` envelopes.

## Execution

`run.py` is deterministic Python. Language models are not required for this skill in development mode.
