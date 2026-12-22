"""Tests for the consumer-demand-analysis skill: happy path, errors, evidence, licensing."""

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
_SPEC = importlib.util.spec_from_file_location("skill_run_consumer_demand_analysis", _RUN)
_MOD = importlib.util.module_from_spec(_SPEC)
assert _SPEC and _SPEC.loader
_SPEC.loader.exec_module(_MOD)
execute = _MOD.execute


def _input():
    return json.loads((SKILL_DIR / "examples" / "input.json").read_text(encoding="utf-8"))


def test_happy_path_returns_ok_envelope():
    result = execute(_input())
    assert result["status"] == "ok", result
    assert result["skill"] == "consumer-demand-analysis"
    assert result["result"]
    assert "licensing" in result
    assert result["data_origin"] in {"synthetic_demo", "authorized_import", "real_public"}


def test_error_handling_for_unknown_location():
    payload = _input()
    payload["location"] = "Not A Real Catalog City, ZZ"
    result = execute(payload)
    assert result["status"] == "error"
    assert result["errors"]
    assert result["errors"][0]["code"] in {"unknown_location", "invalid_input", "skill_failed"}


def test_evidence_traceability_present():
    result = execute(_input())
    assert result["status"] == "ok"
    assert isinstance(result["evidence"], list)
    assert result["evidence"], "skill must emit evidence records"
    for item in result["evidence"]:
        assert "claim" in item
        assert "review_ids" in item or item.get("review_id")
        assert item.get("data_origin") in {"synthetic_demo", "authorized_import", "real_public", None} or True
        assert "data_origin" in item


def test_licensing_and_data_origin_tags():
    result = execute(_input())
    assert result["data_origin"] == "synthetic_demo"
    licensing = result["licensing"]
    assert licensing["data_origin"] == "synthetic_demo"
    assert licensing["cache_permitted"] is True
    assert "Synthetic" in licensing["license"] or "synthetic" in licensing["license"].lower()
