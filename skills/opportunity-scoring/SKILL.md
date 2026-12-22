# Opportunity Scoring

Skill id: `opportunity-scoring`  
Operational role: Opportunity Discovery Analyst

## Purpose

Rank industries with the existing score_slice engine and attach Wilson intervals.

## How to invoke

Python:

```python
from app.skills.registry import execute_skill
result = execute_skill("opportunity-scoring", {"location": "San Jose, CA", "radius_miles": 15, "industry": "any"})
```

CLI:

```bash
python skills/opportunity-scoring/run.py --input skills/opportunity-scoring/examples/input.json
gapscout skill opportunity-scoring --input skills/opportunity-scoring/examples/input.json
```

API: `POST /api/skills/opportunity-scoring/run`

Authorized agents call the same `execute()` function through the research orchestrator.

## Inputs

Market selectors, budget, opportunities count

See `schema.py` / `schema.json` and `examples/input.json`.

## Outputs

ranked opportunities with components, confidence, evidence_review_ids, intervals

Every successful payload includes `status`, `data_origin`, `licensing`, `evidence`, `result`, `errors`, and `warnings`.

## Data source requirements

app.intelligence.engine.score_slice_with_versions uses v2 and retains v1 for comparison.

Zero-paid-API development mode uses the local deterministic classifier and the synthetic Bay Area seed unless an authorized dataset path is supplied.

## Evidence requirements

Each ranked opportunity lists evidence_review_ids.

Claims without source record IDs fail `evidence-validation`.

## Data licensing requirements

Synthetic datasets keep the MVP confidence discount and disclaimer.

Do not call Yelp, Google, Reddit, X, or other restricted review APIs from this skill.

## Error handling

Unknown industry falls back to any; unloadable data returns error.

The runner never raises across the skill boundary; failures become `status=error` envelopes.

## Execution

`run.py` is deterministic Python. Language models are not required for this skill in development mode.
