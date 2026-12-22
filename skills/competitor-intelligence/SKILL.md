# Competitor Intelligence

Skill id: `competitor-intelligence`  
Operational role: Competitive Intelligence Analyst

## Purpose

Summarize sampled competitor review metrics and recurring complaint themes.

## How to invoke

Python:

```python
from app.skills.registry import execute_skill
result = execute_skill("competitor-intelligence", {"location": "San Jose, CA", "radius_miles": 15, "industry": "any"})
```

CLI:

```bash
python skills/competitor-intelligence/run.py --input skills/competitor-intelligence/examples/input.json
gapscout skill competitor-intelligence --input skills/competitor-intelligence/examples/input.json
```

API: `POST /api/skills/competitor-intelligence/run`

Authorized agents call the same `execute()` function through the research orchestrator.

## Inputs

Same market selectors as market-discovery; optional prepared_market

See `schema.py` / `schema.json` and `examples/input.json`.

## Outputs

competitors[] with review_count, negative_share, top_weaknesses, evidence_review_ids

Every successful payload includes `status`, `data_origin`, `licensing`, `evidence`, `result`, `errors`, and `warnings`.

## Data source requirements

Classified reviews grouped by business identity.

Zero-paid-API development mode uses the local deterministic classifier and the synthetic Bay Area seed unless an authorized dataset path is supplied.

## Evidence requirements

Each competitor row cites review IDs for negative or complaint records.

Claims without source record IDs fail `evidence-validation`.

## Data licensing requirements

Named-business observations stay factual and inherit dataset licensing tags.

Do not call Yelp, Google, Reddit, X, or other restricted review APIs from this skill.

## Error handling

Invalid input or unloadable dataset returns an error envelope.

The runner never raises across the skill boundary; failures become `status=error` envelopes.

## Execution

`run.py` is deterministic Python. Language models are not required for this skill in development mode.
