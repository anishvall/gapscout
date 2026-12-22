"""Load hyphenated skill directories and execute them as Python callables."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any, Callable

from app.skills.runtime import REPO_ROOT, skill_dir

SKILL_NAMES = [
    "market-discovery",
    "competitor-intelligence",
    "consumer-demand-analysis",
    "geographic-analysis",
    "economic-feasibility",
    "opportunity-scoring",
    "acquisition-analysis",
    "agency-prospecting",
    "evidence-validation",
    "report-generation",
]


def _load_module(skill_name: str):
    path = skill_dir(skill_name) / "run.py"
    if not path.exists():
        raise FileNotFoundError(f"Skill runner missing: {path}")
    spec = importlib.util.spec_from_file_location(f"gapscout_skill_{skill_name.replace('-', '_')}", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load skill {skill_name}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_skill(skill_name: str) -> Callable[[dict[str, Any]], dict[str, Any]]:
    if skill_name not in SKILL_NAMES:
        raise KeyError(f"Unknown skill: {skill_name}")
    module = _load_module(skill_name)
    execute = getattr(module, "execute", None)
    if not callable(execute):
        raise AttributeError(f"Skill {skill_name} does not define execute()")
    return execute


def execute_skill(skill_name: str, payload: dict[str, Any]) -> dict[str, Any]:
    return load_skill(skill_name)(payload)


def list_skills() -> list[dict[str, Any]]:
    out = []
    for name in SKILL_NAMES:
        directory = skill_dir(name)
        out.append(
            {
                "name": name,
                "path": str(directory),
                "has_skill_md": (directory / "SKILL.md").exists(),
                "has_schema": (directory / "schema.py").exists(),
                "has_runner": (directory / "run.py").exists(),
            }
        )
    return out


def skills_root() -> Path:
    return REPO_ROOT / "skills"
