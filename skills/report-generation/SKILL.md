# Report Generation

Skill id: `report-generation`  
Operational role: Report Generation Specialist

## Purpose

Assemble the 12 required research-report sections from upstream skill outputs.

## How to invoke

Python:

```python
from app.skills.registry import execute_skill
result = execute_skill("report-generation", {"location": "San Jose, CA", "radius_miles": 15, "industry": "any"})
```

CLI:

```bash
python skills/report-generation/run.py --input skills/report-generation/examples/input.json
gapscout skill report-generation --input skills/report-generation/examples/input.json
```

API: `POST /api/skills/report-generation/run`

Authorized agents call the same `execute()` function through the research orchestrator.

## Inputs

prior_outputs from the research assignment, or a standalone market slice

See `schema.py` / `schema.json` and `examples/input.json`.

## Outputs

report JSON with all 12 sections

Every successful payload includes `status`, `data_origin`, `licensing`, `evidence`, `result`, `errors`, and `warnings`.

## Data source requirements

Upstream skill results and the prepared market.

Zero-paid-API development mode uses the local deterministic classifier and the synthetic Bay Area seed unless an authorized dataset path is supplied.

## Evidence requirements

Demand and citation sections include review IDs and excerpts.

Claims without source record IDs fail `evidence-validation`.

## Data licensing requirements

Report banner discloses synthetic vs authorized origin.

Do not call Yelp, Google, Reddit, X, or other restricted review APIs from this skill.

## Error handling

Missing required sections set status=error.

The runner never raises across the skill boundary; failures become `status=error` envelopes.

## Execution

`run.py` is deterministic Python. Language models are not required for this skill in development mode.
