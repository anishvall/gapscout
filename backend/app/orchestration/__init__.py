"""Lean research-agent orchestration for GapScout assignments."""

from app.orchestration.orchestrator import ResearchOrchestrator, run_research_assignment
from app.orchestration.roles import RESEARCH_ROLES

__all__ = ["RESEARCH_ROLES", "ResearchOrchestrator", "run_research_assignment"]
