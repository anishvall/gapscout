"""Model-provider abstraction. Deterministic Python is the default.

OpenAI/xAI hooks exist so a later authorized run can interpret or draft prose.
They make zero remote calls unless credentials, a positive spending limit, and
explicit authorization are all present. Development mode never spends money.
"""

from __future__ import annotations

import os
from abc import ABC, abstractmethod
from typing import Any

from app.engine.errors import GuardrailError


class ResearchModelProvider(ABC):
    name: str
    remote: bool

    @abstractmethod
    def interpret(self, prompt: str, *, max_cost_usd: float) -> dict[str, Any]:
        """Return interpretation text. Must not fabricate source evidence."""


class DeterministicResearchProvider(ResearchModelProvider):
    name = "deterministic"
    remote = False

    def interpret(self, prompt: str, *, max_cost_usd: float) -> dict[str, Any]:
        return {
            "provider": self.name,
            "remote_call": False,
            "cost_usd": 0.0,
            "text": "",
            "note": "Deterministic mode skips language-model interpretation; skills already computed structured results.",
        }


class OpenAIResearchProvider(ResearchModelProvider):
    name = "openai"
    remote = True

    def interpret(self, prompt: str, *, max_cost_usd: float) -> dict[str, Any]:
        authorized = os.getenv("GAPSCOUT_ALLOW_PAID_LLM") == "1"
        api_key = os.getenv("OPENAI_API_KEY")
        if not authorized or not api_key or max_cost_usd <= 0:
            raise GuardrailError(
                "paid_provider_blocked",
                "OpenAI interpretation is blocked in zero-paid-API development mode.",
                details={"authorized": authorized, "has_key": bool(api_key), "max_cost_usd": max_cost_usd},
            )
        raise GuardrailError(
            "paid_provider_not_wired",
            "OpenAI remote calls remain unwired until founder-authorized evaluation.",
        )


class XAIResearchProvider(ResearchModelProvider):
    name = "xai"
    remote = True

    def interpret(self, prompt: str, *, max_cost_usd: float) -> dict[str, Any]:
        authorized = os.getenv("GAPSCOUT_ALLOW_PAID_LLM") == "1"
        api_key = os.getenv("XAI_API_KEY")
        if not authorized or not api_key or max_cost_usd <= 0:
            raise GuardrailError(
                "paid_provider_blocked",
                "xAI interpretation is blocked in zero-paid-API development mode.",
                details={"authorized": authorized, "has_key": bool(api_key), "max_cost_usd": max_cost_usd},
            )
        raise GuardrailError(
            "paid_provider_not_wired",
            "xAI remote calls remain unwired until founder-authorized evaluation.",
        )


def get_research_provider(name: str | None = None) -> ResearchModelProvider:
    selected = (name or os.getenv("GAPSCOUT_RESEARCH_PROVIDER") or "deterministic").strip().lower()
    if selected in {"openai", "openai-adapter-stub"}:
        return OpenAIResearchProvider()
    if selected in {"xai", "xai-adapter-stub"}:
        return XAIResearchProvider()
    return DeterministicResearchProvider()
