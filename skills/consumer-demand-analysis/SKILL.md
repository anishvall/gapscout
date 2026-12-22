# Consumer Demand Analysis

Skill id: `consumer-demand-analysis`  
Operational role: Consumer Intelligence Analyst

## Purpose

Extract explicit requests, complaints, travel gaps, and willingness-to-pay signals.

## How to invoke

Python:

```python
from app.skills.registry import execute_skill
result = execute_skill("consumer-demand-analysis", {"location": "San Jose, CA", "radius_miles": 15, "industry": "any"})
```

CLI:

```bash
python skills/consumer-demand-analysis/run.py --input skills/consumer-demand-analysis/examples/input.json
gapscout skill consumer-demand-analysis --input skills/consumer-demand-analysis/examples/input.json
```

API: `POST /api/skills/consumer-demand-analysis/run`

Authorized agents call the same `execute()` function through the research orchestrator.

## Inputs

Market selectors and dataset

See `schema.py` / `schema.json` and `examples/input.json`.

## Outputs

requests, complaints, Wilson rate intervals, cited evidence excerpts

Every successful payload includes `status`, `data_origin`, `licensing`, `evidence`, `result`, `errors`, and `warnings`.

## Data source requirements

Deterministic classifier labels on authorized or synthetic reviews.

Zero-paid-API development mode uses the local deterministic classifier and the synthetic Bay Area seed unless an authorized dataset path is supplied.

## Evidence requirements

Every cluster includes review_ids; excerpts quote source text.

Claims without source record IDs fail `evidence-validation`.

## Data licensing requirements

Quote short excerpts only; tag synthetic data everywhere.

Do not call Yelp, Google, Reddit, X, or other restricted review APIs from this skill.

## Error handling

Schema validation failures and empty datasets return status=error.

The runner never raises across the skill boundary; failures become `status=error` envelopes.

## Execution

`run.py` is deterministic Python. Language models are not required for this skill in development mode.
