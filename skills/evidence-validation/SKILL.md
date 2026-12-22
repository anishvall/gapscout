# Evidence Validation

Skill id: `evidence-validation`  
Operational role: Evidence Verification Analyst

## Purpose

Check that claims cite review IDs that exist in the market slice.

## How to invoke

Python:

```python
from app.skills.registry import execute_skill
result = execute_skill("evidence-validation", {"location": "San Jose, CA", "radius_miles": 15, "industry": "any"})
```

CLI:

```bash
python skills/evidence-validation/run.py --input skills/evidence-validation/examples/input.json
gapscout skill evidence-validation --input skills/evidence-validation/examples/input.json
```

API: `POST /api/skills/evidence-validation/run`

Authorized agents call the same `execute()` function through the research orchestrator.

## Inputs

claims[] and/or prior_outputs from upstream skills

See `schema.py` / `schema.json` and `examples/input.json`.

## Outputs

validated, rejected, citations

Every successful payload includes `status`, `data_origin`, `licensing`, `evidence`, `result`, `errors`, and `warnings`.

## Data source requirements

The classified market slice plus upstream skill evidence arrays.

Zero-paid-API development mode uses the local deterministic classifier and the synthetic Bay Area seed unless an authorized dataset path is supplied.

## Evidence requirements

Validated claims re-attach source excerpts and data_origin.

Claims without source record IDs fail `evidence-validation`.

## Data licensing requirements

Citations keep synthetic_demo vs real_public tags.

Do not call Yelp, Google, Reddit, X, or other restricted review APIs from this skill.

## Error handling

Missing claims are treated as an empty validation set, not a crash.

The runner never raises across the skill boundary; failures become `status=error` envelopes.

## Execution

`run.py` is deterministic Python. Language models are not required for this skill in development mode.
