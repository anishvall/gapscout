# Acquisition Analysis

Skill id: `acquisition-analysis`  
Operational role: Skeptical Investment Analyst

## Purpose

Screen businesses with elevated negative-review share and list investment risks.

## How to invoke

Python:

```python
from app.skills.registry import execute_skill
result = execute_skill("acquisition-analysis", {"location": "San Jose, CA", "radius_miles": 15, "industry": "any"})
```

CLI:

```bash
python skills/acquisition-analysis/run.py --input skills/acquisition-analysis/examples/input.json
gapscout skill acquisition-analysis --input skills/acquisition-analysis/examples/input.json
```

API: `POST /api/skills/acquisition-analysis/run`

Authorized agents call the same `execute()` function through the research orchestrator.

## Inputs

Market selectors and dataset

See `schema.py` / `schema.json` and `examples/input.json`.

## Outputs

candidates, risks, overall skeptical assessment

Every successful payload includes `status`, `data_origin`, `licensing`, `evidence`, `result`, `errors`, and `warnings`.

## Data source requirements

Competitor metrics derived from classified reviews.

Zero-paid-API development mode uses the local deterministic classifier and the synthetic Bay Area seed unless an authorized dataset path is supplied.

## Evidence requirements

Each candidate cites review IDs.

Claims without source record IDs fail `evidence-validation`.

## Data licensing requirements

Not investment advice. Synthetic data cannot justify a transaction.

Do not call Yelp, Google, Reddit, X, or other restricted review APIs from this skill.

## Error handling

Dataset failures return an error envelope.

The runner never raises across the skill boundary; failures become `status=error` envelopes.

## Execution

`run.py` is deterministic Python. Language models are not required for this skill in development mode.
