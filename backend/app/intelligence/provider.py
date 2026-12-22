"""NLP / classifier provider layer.

The deterministic local engine is the default. OpenAI and xAI adapters are
ready-to-wire stubs: they never invent evidence, and they fall back to the
local engine unless explicitly enabled with credentials.

Scoring and the rest of the pipeline depend only on this interface.
"""

from __future__ import annotations

import os
from abc import ABC, abstractmethod
from typing import Any

from app.intelligence.classifier import CLASSIFIER_VERSION, classify_review


class NLPProvider(ABC):
    """Abstract classification provider."""

    name: str
    status: str  # fully_implemented_and_tested | simulated | planned

    @abstractmethod
    def classify(self, text: str, rating: float | None = None, industry: str | None = None) -> dict[str, Any]:
        """Return structured labels. Must not fabricate source evidence."""


# Alias requested by founder review process.
ClassifierProvider = NLPProvider


class DeterministicNLPProvider(NLPProvider):
    name = "deterministic-lexicon-v1"
    status = "fully_implemented_and_tested"

    def classify(self, text: str, rating: float | None = None, industry: str | None = None) -> dict[str, Any]:
        result = classify_review(text, rating=rating, industry=industry)
        result["provider"] = self.name
        result["provider_status"] = self.status
        return result


class OpenAINLPProvider(NLPProvider):
    """Adapter stub for optional OpenAI enrichment.

    Status: planned / simulated until credentials and a founder-authorized
    evaluation are in place. classify() currently delegates to the deterministic
    engine and records that no remote call was made.
    """

    name = "openai-adapter-stub"
    status = "planned"

    def __init__(self, api_key: str | None = None, model: str = "gpt-4o-mini") -> None:
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.model = model
        self._fallback = DeterministicNLPProvider()

    def classify(self, text: str, rating: float | None = None, industry: str | None = None) -> dict[str, Any]:
        result = self._fallback.classify(text, rating=rating, industry=industry)
        result["provider"] = self.name
        result["provider_status"] = self.status
        result["remote_call"] = False
        result["adapter_note"] = (
            "OpenAI adapter stub: no remote request was made. "
            "Deterministic labels were returned so scoring stays unchanged."
        )
        return result


class XAINLPProvider(NLPProvider):
    """Adapter stub for optional xAI enrichment. Same fallback contract as OpenAI."""

    name = "xai-adapter-stub"
    status = "planned"

    def __init__(self, api_key: str | None = None, model: str = "grok-2") -> None:
        self.api_key = api_key or os.getenv("XAI_API_KEY")
        self.model = model
        self._fallback = DeterministicNLPProvider()

    def classify(self, text: str, rating: float | None = None, industry: str | None = None) -> dict[str, Any]:
        result = self._fallback.classify(text, rating=rating, industry=industry)
        result["provider"] = self.name
        result["provider_status"] = self.status
        result["remote_call"] = False
        result["adapter_note"] = (
            "xAI adapter stub: no remote request was made. "
            "Deterministic labels were returned so scoring stays unchanged."
        )
        return result


def get_nlp_provider(name: str | None = None) -> NLPProvider:
    selected = (name or os.getenv("GAPSCOUT_NLP_PROVIDER") or "deterministic").strip().lower()
    if selected in {"openai", "openai-adapter-stub"}:
        return OpenAINLPProvider()
    if selected in {"xai", "xai-adapter-stub"}:
        return XAINLPProvider()
    return DeterministicNLPProvider()


# Backwards-compatible names used earlier in the MVP.
class NullEnrichmentProvider:
    name = "none"

    def enrich(self, text: str, baseline: dict[str, Any]) -> dict[str, Any]:
        return baseline


DEFAULT_PROVIDER = DeterministicNLPProvider()
CLASSIFIER_VERSION = CLASSIFIER_VERSION
