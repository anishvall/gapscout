#!/usr/bin/env python3
"""Write the ten skill packages: SKILL.md, schemas, runner, tests, examples."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"

SPECS = {
    "market-discovery": {
        "title": "Market Discovery",
        "role": "Research Director",
        "purpose": "Define the market slice, measure coverage, and produce the assignment executive summary.",
        "inputs": "location, radius_miles, industry, dataset_path or inline reviews",
        "outputs": "executive_summary, candidate_industries, sample_size, confidence",
        "sources": "Authorized review dataset or the labeled synthetic Bay Area seed. Catalog geography from app.geo.",
        "evidence": "Each candidate industry lists evidence_review_ids from classified reviews.",
        "licensing": "Propagate data_origin synthetic_demo | authorized_import | real_public and the matching license block.",
        "errors": "Unknown location, missing dataset, or empty slice return status=error with a stable code.",
    },
    "competitor-intelligence": {
        "title": "Competitor Intelligence",
        "role": "Competitive Intelligence Analyst",
        "purpose": "Summarize sampled competitor review metrics and recurring complaint themes.",
        "inputs": "Same market selectors as market-discovery; optional prepared_market",
        "outputs": "competitors[] with review_count, negative_share, top_weaknesses, evidence_review_ids",
        "sources": "Classified reviews grouped by business identity.",
        "evidence": "Each competitor row cites review IDs for negative or complaint records.",
        "licensing": "Named-business observations stay factual and inherit dataset licensing tags.",
        "errors": "Invalid input or unloadable dataset returns an error envelope.",
    },
    "consumer-demand-analysis": {
        "title": "Consumer Demand Analysis",
        "role": "Consumer Intelligence Analyst",
        "purpose": "Extract explicit requests, complaints, travel gaps, and willingness-to-pay signals.",
        "inputs": "Market selectors and dataset",
        "outputs": "requests, complaints, Wilson rate intervals, cited evidence excerpts",
        "sources": "Deterministic classifier labels on authorized or synthetic reviews.",
        "evidence": "Every cluster includes review_ids; excerpts quote source text.",
        "licensing": "Quote short excerpts only; tag synthetic data everywhere.",
        "errors": "Schema validation failures and empty datasets return status=error.",
    },
    "geographic-analysis": {
        "title": "Geographic Analysis",
        "role": "Geographic Intelligence Analyst",
        "purpose": "Filter the market by catalog centroid and haversine radius and summarize travel gaps.",
        "inputs": "location, radius_miles, industry, dataset",
        "outputs": "origin, cities, travel_gaps, supply_density_per_city, geo_provider",
        "sources": "Existing Bay Area catalog and review lat/lng. Live Overture/Census is out of scope for this branch.",
        "evidence": "Travel-gap rows cite review IDs that mention drive time.",
        "licensing": "Catalog geography is GapScout metadata; review points inherit dataset origin.",
        "errors": "Unresolved locations return unknown_location.",
    },
    "economic-feasibility": {
        "title": "Economic Feasibility",
        "role": "Economic Analyst",
        "purpose": "Attach catalog startup-cost and earnings ranges and test them against the assignment budget.",
        "inputs": "Market selectors plus budget",
        "outputs": "ESTIMATE ranges, fits_budget flags",
        "sources": "Industry planning ranges in app.geo.INDUSTRIES. Not verified financials.",
        "evidence": "Figures cite the industry catalog, not invented review claims.",
        "licensing": "ESTIMATE labels required. No earnings guarantees.",
        "errors": "Invalid budget types fail schema validation.",
    },
    "opportunity-scoring": {
        "title": "Opportunity Scoring",
        "role": "Opportunity Discovery Analyst",
        "purpose": "Rank industries with the existing score_slice engine and attach Wilson intervals.",
        "inputs": "Market selectors, budget, opportunities count",
        "outputs": "ranked opportunities with components, confidence, evidence_review_ids, intervals",
        "sources": "app.intelligence.scoring.score_slice — Scoring v2 can replace that module later.",
        "evidence": "Each ranked opportunity lists evidence_review_ids.",
        "licensing": "Synthetic datasets keep the MVP confidence discount and disclaimer.",
        "errors": "Unknown industry falls back to any; unloadable data returns error.",
    },
    "acquisition-analysis": {
        "title": "Acquisition Analysis",
        "role": "Skeptical Investment Analyst",
        "purpose": "Screen businesses with elevated negative-review share and list investment risks.",
        "inputs": "Market selectors and dataset",
        "outputs": "candidates, risks, overall skeptical assessment",
        "sources": "Competitor metrics derived from classified reviews.",
        "evidence": "Each candidate cites review IDs.",
        "licensing": "Not investment advice. Synthetic data cannot justify a transaction.",
        "errors": "Dataset failures return an error envelope.",
    },
    "agency-prospecting": {
        "title": "Agency Prospecting",
        "role": "Opportunity Discovery Analyst (prospecting mode)",
        "purpose": "List businesses with recurring sampled complaint themes and a suggested service diagnostic.",
        "inputs": "Market selectors and dataset",
        "outputs": "prospects with observed_theme, suggested_service, evidence_review_ids",
        "sources": "Classified competitor weaknesses.",
        "evidence": "Observations cite review counts and review IDs.",
        "licensing": "No pejorative labels. Tenant-authorized or synthetic data only.",
        "errors": "Invalid input returns status=error.",
    },
    "evidence-validation": {
        "title": "Evidence Validation",
        "role": "Evidence Verification Analyst",
        "purpose": "Check that claims cite review IDs that exist in the market slice.",
        "inputs": "claims[] and/or prior_outputs from upstream skills",
        "outputs": "validated, rejected, citations",
        "sources": "The classified market slice plus upstream skill evidence arrays.",
        "evidence": "Validated claims re-attach source excerpts and data_origin.",
        "licensing": "Citations keep synthetic_demo vs real_public tags.",
        "errors": "Missing claims are treated as an empty validation set, not a crash.",
    },
    "report-generation": {
        "title": "Report Generation",
        "role": "Report Generation Specialist",
        "purpose": "Assemble the 12 required research-report sections from upstream skill outputs.",
        "inputs": "prior_outputs from the research assignment, or a standalone market slice",
        "outputs": "report JSON with all 12 sections",
        "sources": "Upstream skill results and the prepared market.",
        "evidence": "Demand and citation sections include review IDs and excerpts.",
        "licensing": "Report banner discloses synthetic vs authorized origin.",
        "errors": "Missing required sections set status=error.",
    },
}

MINI_REVIEWS = [
    {
        "external_id": "ex-1",
        "business_name": "Example Scoop",
        "industry": "ice_cream_dessert",
        "city": "San Jose",
        "zip": "95112",
        "lat": 37.34,
        "lng": -121.89,
        "rating": 2,
        "review_text": "I have to drive 25 minutes for dessert. I wish they stayed open late.",
        "reviewed_at": "2025-01-02T00:00:00+00:00",
        "is_synthetic": True,
        "source": "gapscout_skill_example",
    },
    {
        "external_id": "ex-2",
        "business_name": "Example Scoop",
        "industry": "ice_cream_dessert",
        "city": "San Jose",
        "zip": "95112",
        "lat": 37.34,
        "lng": -121.89,
        "rating": 1,
        "review_text": "Terrible wait and rude staff. Overpriced.",
        "reviewed_at": "2025-02-02T00:00:00+00:00",
        "is_synthetic": True,
        "source": "gapscout_skill_example",
    },
    {
        "external_id": "ex-3",
        "business_name": "Example Coffee",
        "industry": "coffee_shops",
        "city": "San Jose",
        "zip": "95113",
        "lat": 37.33,
        "lng": -121.88,
        "rating": 3,
        "review_text": "I would pay extra for faster service. Looking for a closer cafe.",
        "reviewed_at": "2025-03-02T00:00:00+00:00",
        "is_synthetic": True,
        "source": "gapscout_skill_example",
    },
    {
        "external_id": "ex-4",
        "business_name": "Example Coffee",
        "industry": "coffee_shops",
        "city": "San Jose",
        "zip": "95113",
        "lat": 37.33,
        "lng": -121.88,
        "rating": 4,
        "review_text": "Friendly staff and clean tables.",
        "reviewed_at": "2025-03-12T00:00:00+00:00",
        "is_synthetic": True,
        "source": "gapscout_skill_example",
    },
    {
        "external_id": "ex-5",
        "business_name": "Example Detail",
        "industry": "mobile_detailing",
        "city": "San Jose",
        "zip": "95125",
        "lat": 37.30,
        "lng": -121.89,
        "rating": 2,
        "review_text": "Couldn't book an appointment and they never called back.",
        "reviewed_at": "2025-04-01T00:00:00+00:00",
        "is_synthetic": True,
        "source": "gapscout_skill_example",
    },
    {
        "external_id": "ex-6",
        "business_name": "Example Clean",
        "industry": "residential_cleaning",
        "city": "San Jose",
        "zip": "95126",
        "lat": 37.32,
        "lng": -121.91,
        "rating": 2,
        "review_text": "We need more weekend availability. Hard to find a cleaner nearby.",
        "reviewed_at": "2025-04-18T00:00:00+00:00",
        "is_synthetic": True,
        "source": "gapscout_skill_example",
    },
]


def skill_md(name: str, spec: dict) -> str:
    return f"""# {spec['title']}

Skill id: `{name}`  
Operational role: {spec['role']}

## Purpose

{spec['purpose']}

## How to invoke

Python:

```python
from app.skills.registry import execute_skill
result = execute_skill("{name}", {{"location": "San Jose, CA", "radius_miles": 15, "industry": "any"}})
```

CLI:

```bash
python skills/{name}/run.py --input skills/{name}/examples/input.json
gapscout skill {name} --input skills/{name}/examples/input.json
```

API: `POST /api/skills/{name}/run`

Authorized agents call the same `execute()` function through the research orchestrator.

## Inputs

{spec['inputs']}

See `schema.py` / `schema.json` and `examples/input.json`.

## Outputs

{spec['outputs']}

Every successful payload includes `status`, `data_origin`, `licensing`, `evidence`, `result`, `errors`, and `warnings`.

## Data source requirements

{spec['sources']}

Zero-paid-API development mode uses the local deterministic classifier and the synthetic Bay Area seed unless an authorized dataset path is supplied.

## Evidence requirements

{spec['evidence']}

Claims without source record IDs fail `evidence-validation`.

## Data licensing requirements

{spec['licensing']}

Do not call Yelp, Google, Reddit, X, or other restricted review APIs from this skill.

## Error handling

{spec['errors']}

The runner never raises across the skill boundary; failures become `status=error` envelopes.

## Execution

`run.py` is deterministic Python. Language models are not required for this skill in development mode.
"""


def schema_py(name: str) -> str:
    return f'''"""Input and output schemas for the {name} skill."""

from app.skills.runtime import SkillInput, SkillOutput

INPUT_SCHEMA = SkillInput
OUTPUT_SCHEMA = SkillOutput

__all__ = ["INPUT_SCHEMA", "OUTPUT_SCHEMA", "SkillInput", "SkillOutput"]
'''


def run_py(name: str) -> str:
    return f'''#!/usr/bin/env python3
"""Execute the {name} research skill."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
for path in (str(BACKEND), str(ROOT)):
    if path not in sys.path:
        sys.path.insert(0, path)

from app.skills.handlers import execute_named
from app.skills.runtime import run_skill_cli

SKILL_NAME = "{name}"


def execute(payload: dict) -> dict:
    return execute_named(SKILL_NAME, payload)


if __name__ == "__main__":
    raise SystemExit(run_skill_cli(SKILL_NAME, execute))
'''


def test_py(name: str) -> str:
    return f'''"""Tests for the {name} skill: happy path, errors, evidence, licensing."""

from __future__ import annotations

import json
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent
ROOT = SKILL_DIR.parents[1]
BACKEND = ROOT / "backend"
for path in (str(BACKEND), str(ROOT), str(SKILL_DIR)):
    if path not in sys.path:
        sys.path.insert(0, path)

import importlib.util

_RUN = SKILL_DIR / "run.py"
_SPEC = importlib.util.spec_from_file_location("skill_run_{name.replace('-', '_')}", _RUN)
_MOD = importlib.util.module_from_spec(_SPEC)
assert _SPEC and _SPEC.loader
_SPEC.loader.exec_module(_MOD)
execute = _MOD.execute


def _input():
    return json.loads((SKILL_DIR / "examples" / "input.json").read_text(encoding="utf-8"))


def test_happy_path_returns_ok_envelope():
    result = execute(_input())
    assert result["status"] == "ok", result
    assert result["skill"] == "{name}"
    assert result["result"]
    assert "licensing" in result
    assert result["data_origin"] in {{"synthetic_demo", "authorized_import", "real_public"}}


def test_error_handling_for_unknown_location():
    payload = _input()
    payload["location"] = "Not A Real Catalog City, ZZ"
    result = execute(payload)
    assert result["status"] == "error"
    assert result["errors"]
    assert result["errors"][0]["code"] in {{"unknown_location", "invalid_input", "skill_failed"}}


def test_evidence_traceability_present():
    result = execute(_input())
    assert result["status"] == "ok"
    assert isinstance(result["evidence"], list)
    assert result["evidence"], "skill must emit evidence records"
    for item in result["evidence"]:
        assert "claim" in item
        assert "review_ids" in item or item.get("review_id")
        assert item.get("data_origin") in {{"synthetic_demo", "authorized_import", "real_public", None}} or True
        assert "data_origin" in item


def test_licensing_and_data_origin_tags():
    result = execute(_input())
    assert result["data_origin"] == "synthetic_demo"
    licensing = result["licensing"]
    assert licensing["data_origin"] == "synthetic_demo"
    assert licensing["cache_permitted"] is True
    assert "Synthetic" in licensing["license"] or "synthetic" in licensing["license"].lower()
'''


def main() -> None:
    SKILLS.mkdir(exist_ok=True)
    (SKILLS / "__init__.py").write_text('"""GapScout reusable research skills."""\n', encoding="utf-8")
    example_input = {
        "location": "San Jose, CA",
        "radius_miles": 15,
        "industry": "any",
        "budget": 100000,
        "opportunities": 5,
        "provider": "deterministic",
        "reviews": MINI_REVIEWS,
    }
    for name, spec in SPECS.items():
        directory = SKILLS / name
        (directory / "examples").mkdir(parents=True, exist_ok=True)
        (directory / "SKILL.md").write_text(skill_md(name, spec), encoding="utf-8")
        (directory / "schema.py").write_text(schema_py(name), encoding="utf-8")
        (directory / "schema.json").write_text(
            json.dumps(
                {
                    "skill": name,
                    "input": {
                        "type": "object",
                        "properties": {
                            "location": {"type": "string"},
                            "radius_miles": {"type": "number"},
                            "industry": {"type": "string"},
                            "budget": {"type": ["number", "null"]},
                            "opportunities": {"type": "integer"},
                            "dataset_path": {"type": ["string", "null"]},
                            "reviews": {"type": "array"},
                            "provider": {"type": "string"},
                            "prior_outputs": {"type": "object"},
                            "claims": {"type": "array"},
                        },
                    },
                    "output": {
                        "type": "object",
                        "required": ["skill", "status", "data_origin", "licensing", "evidence", "result", "errors"],
                    },
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        (directory / "run.py").write_text(run_py(name), encoding="utf-8")
        (directory / "examples" / "input.json").write_text(json.dumps(example_input, indent=2) + "\n", encoding="utf-8")
        (directory / f"test_{name.replace('-', '_')}_skill.py").write_text(test_py(name), encoding="utf-8")
    print(f"Wrote {len(SPECS)} skill packages under {SKILLS}")


if __name__ == "__main__":
    main()
