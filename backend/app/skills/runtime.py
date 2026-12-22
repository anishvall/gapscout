"""Shared skill execution envelope: validation, evidence, licensing, errors."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Callable

from pydantic import BaseModel, Field, ValidationError

from app.engine.errors import EngineError, SkillInputError
from app.engine.market import evidence_records, prepare_market
from app.engine.serialize import json_safe

REPO_ROOT = Path(__file__).resolve().parents[3]


class SkillInput(BaseModel):
    location: str = "San Jose, CA"
    radius_miles: float = Field(default=15, alias="radius")
    industry: str = "any"
    budget: float | None = 100000
    opportunities: int = 5
    dataset_path: str | None = None
    dataset: str | None = None
    reviews: list[dict[str, Any]] | None = None
    records: list[dict[str, Any]] | None = None
    provider: str = "deterministic"
    prior_outputs: dict[str, Any] = Field(default_factory=dict)
    claims: list[dict[str, Any]] = Field(default_factory=list)
    zip_code: str | None = None
    allow_synthetic: bool = False
    allow_unknown: bool = False
    allow_unverified_public: bool = False

    model_config = {"extra": "allow", "populate_by_name": True}


class SkillOutput(BaseModel):
    skill: str
    status: str
    data_origin: str
    licensing: dict[str, Any]
    evidence: list[dict[str, Any]]
    result: dict[str, Any]
    errors: list[dict[str, Any]] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    implementation: str = "deterministic_python"


def envelope(
    *,
    skill: str,
    market: dict[str, Any] | None,
    result: dict[str, Any],
    evidence: list[dict[str, Any]] | None = None,
    warnings: list[str] | None = None,
    status: str = "ok",
    errors: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    market = market or {}
    payload = SkillOutput(
        skill=skill,
        status=status,
        data_origin=market.get("data_origin") or "unknown",
        licensing=market.get("licensing") or {},
        evidence=evidence or [],
        result=result,
        errors=errors or [],
        warnings=warnings or [],
    )
    return json_safe(payload.model_dump())


def error_envelope(skill: str, err: Exception) -> dict[str, Any]:
    if isinstance(err, EngineError):
        error = err.as_dict()
    elif isinstance(err, ValidationError):
        error = {"code": "invalid_input", "message": "Skill input failed schema validation.", "details": err.errors()}
    else:
        error = {"code": "skill_failed", "message": str(err), "details": {}}
    return json_safe(
        {
            "skill": skill,
            "status": "error",
            "data_origin": "unknown",
            "licensing": {},
            "evidence": [],
            "result": {},
            "errors": [error],
            "warnings": [],
            "implementation": "deterministic_python",
        }
    )


def parse_input(payload: dict[str, Any] | SkillInput) -> dict[str, Any]:
    if isinstance(payload, SkillInput):
        data = payload.model_dump()
    else:
        data = SkillInput.model_validate(payload or {}).model_dump()
    if data.get("dataset") and not data.get("dataset_path"):
        data["dataset_path"] = data["dataset"]
    if data.get("radius") is not None and data.get("radius_miles") is None:
        data["radius_miles"] = data["radius"]
    return data


def load_market(payload: dict[str, Any]) -> dict[str, Any]:
    prior = payload.get("prior_outputs") or {}
    if prior.get("prepared_market"):
        return prior["prepared_market"]
    if payload.get("prepared_market"):
        return payload["prepared_market"]
    return prepare_market(payload)


def collect_evidence(market: dict[str, Any], review_ids: list[str], claim: str) -> list[dict[str, Any]]:
    records = evidence_records(market, review_ids)
    if not records and review_ids:
        return [
            {
                "claim": claim,
                "review_ids": review_ids[:12],
                "data_origin": market.get("data_origin"),
                "note": "Review IDs were recorded even if full text was not reloaded.",
            }
        ]
    out = []
    for rec in records:
        out.append(
            {
                "claim": claim,
                "review_id": rec["review_id"],
                "review_ids": [rec["review_id"]],
                "text": rec.get("text"),
                "business_name": rec.get("business_name"),
                "source": rec.get("source"),
                "data_origin": rec.get("data_origin"),
            }
        )
    if not out:
        out.append(
            {
                "claim": claim,
                "review_ids": [],
                "data_origin": market.get("data_origin"),
                "note": "No matching review IDs were available for this claim.",
            }
        )
    return out


def run_skill(skill: str, payload: dict[str, Any], handler: Callable[[dict[str, Any], dict[str, Any]], dict[str, Any]]) -> dict[str, Any]:
    try:
        data = parse_input(payload)
        market = load_market(data)
        return handler(data, market)
    except Exception as exc:  # noqa: BLE001 — skill boundary converts failures into envelopes
        return error_envelope(skill, exc)


def run_skill_cli(skill: str, execute: Callable[[dict[str, Any]], dict[str, Any]]) -> int:
    import argparse

    parser = argparse.ArgumentParser(description=f"Run the {skill} research skill")
    parser.add_argument("--input", required=True, help="Path to input JSON")
    parser.add_argument("--output", help="Optional path to write output JSON")
    args = parser.parse_args()
    payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    result = execute(payload)
    text = json.dumps(result, indent=2)
    if args.output:
        Path(args.output).write_text(text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text + "\n")
    return 0 if result.get("status") == "ok" else 1


def skill_dir(name: str) -> Path:
    return REPO_ROOT / "skills" / name
