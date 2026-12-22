# Agency Prospecting

Skill id: `agency-prospecting`  
Operational role: Opportunity Discovery Analyst (prospecting mode)

## Purpose

List businesses with recurring sampled complaint themes and a suggested service diagnostic.

## How to invoke

Python:

```python
from app.skills.registry import execute_skill
result = execute_skill("agency-prospecting", {"location": "San Jose, CA", "radius_miles": 15, "industry": "any"})
```

CLI:

```bash
python skills/agency-prospecting/run.py --input skills/agency-prospecting/examples/input.json
gapscout skill agency-prospecting --input skills/agency-prospecting/examples/input.json
```

API: `POST /api/skills/agency-prospecting/run`

Authorized agents call the same `execute()` function through the research orchestrator.

## Inputs

Market selectors and dataset

See `schema.py` / `schema.json` and `examples/input.json`.

## Outputs

prospects with observed_theme, suggested_service, evidence_review_ids

Every successful payload includes `status`, `data_origin`, `licensing`, `evidence`, `result`, `errors`, and `warnings`.

## Data source requirements

Classified competitor weaknesses.

Zero-paid-API development mode uses the local deterministic classifier and the synthetic Bay Area seed unless an authorized dataset path is supplied.

## Evidence requirements

Observations cite review counts and review IDs.

Claims without source record IDs fail `evidence-validation`.

## Data licensing requirements

No pejorative labels. Tenant-authorized or synthetic data only.

Do not call Yelp, Google, Reddit, X, or other restricted review APIs from this skill.

## Error handling

Invalid input returns status=error.

The runner never raises across the skill boundary; failures become `status=error` envelopes.

## Execution

`run.py` is deterministic Python. Language models are not required for this skill in development mode.
