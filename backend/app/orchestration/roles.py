"""Operational research roles. These are not software-engineering agents."""

from __future__ import annotations

from typing import Any

# Capability flags describe the current implementation, not a future roadmap.
# Zero-cost deterministic mode uses only deterministic calculations and rule-based NLP.
_BASE_CAPS = {
    "deterministic_calculations": True,
    "rule_based_nlp": False,
    "external_data_retrieval": False,
    "llm_reasoning": False,
    "simulated_or_placeholder": False,
}


def _caps(**overrides: bool) -> dict[str, bool]:
    caps = dict(_BASE_CAPS)
    caps.update(overrides)
    return caps


RESEARCH_ROLES: dict[str, dict[str, Any]] = {
    "research_director": {
        "title": "Research Director",
        "skills": ["market-discovery"],
        "responsibility": "Scope the assignment, confirm the market slice, and write the executive framing.",
        "capabilities": _caps(rule_based_nlp=True),
        "capability_notes": "Uses classified review counts and catalog geography. No LLM or live data retrieval.",
    },
    "consumer_intelligence_analyst": {
        "title": "Consumer Intelligence Analyst",
        "skills": ["consumer-demand-analysis"],
        "responsibility": "Extract explicit demand, requests, and willingness-to-pay evidence.",
        "capabilities": _caps(rule_based_nlp=True),
        "capability_notes": "Demand signals come from the deterministic lexicon classifier.",
    },
    "competitive_intelligence_analyst": {
        "title": "Competitive Intelligence Analyst",
        "skills": ["competitor-intelligence"],
        "responsibility": "Summarize sampled competitor metrics and cited complaint themes.",
        "capabilities": _caps(rule_based_nlp=True),
        "capability_notes": "Competitor metrics are aggregated from classified reviews.",
    },
    "geographic_intelligence_analyst": {
        "title": "Geographic Intelligence Analyst",
        "skills": ["geographic-analysis"],
        "responsibility": "Describe coverage, radius filtering, and travel-gap geography.",
        "capabilities": _caps(rule_based_nlp=True),
        "capability_notes": "Uses catalog centroids and haversine distance. Live Overture/Census retrieval is not active on this branch.",
    },
    "economic_analyst": {
        "title": "Economic Analyst",
        "skills": ["economic-feasibility"],
        "responsibility": "Attach ESTIMATE startup economics and budget fit.",
        "capabilities": _caps(simulated_or_placeholder=True),
        "capability_notes": "Startup costs and earnings are simulated catalog planning ranges labeled ESTIMATE.",
    },
    "opportunity_discovery_analyst": {
        "title": "Opportunity Discovery Analyst",
        "skills": ["opportunity-scoring", "agency-prospecting"],
        "responsibility": "Rank opportunities and optionally assemble factual agency prospect observations.",
        "capabilities": _caps(rule_based_nlp=True, simulated_or_placeholder=True),
        "capability_notes": "Scores wrap the current MVP scorer. Profitability components remain simulated estimates.",
    },
    "skeptical_investment_analyst": {
        "title": "Skeptical Investment Analyst",
        "skills": ["acquisition-analysis"],
        "responsibility": "Challenge the ranking, list risks, and screen acquisition hypotheses.",
        "capabilities": _caps(rule_based_nlp=True, simulated_or_placeholder=True),
        "capability_notes": "Risk screens are rule-based. Acquisition analysis is a screening aid, not a valuation.",
    },
    "evidence_verification_analyst": {
        "title": "Evidence Verification Analyst",
        "skills": ["evidence-validation"],
        "responsibility": "Reject claims that lack source record IDs.",
        "capabilities": _caps(),
        "capability_notes": "Validation is a deterministic ID check against the market slice.",
    },
    "report_generation_specialist": {
        "title": "Report Generation Specialist",
        "skills": ["report-generation"],
        "responsibility": "Assemble the 12-section research report.",
        "capabilities": _caps(simulated_or_placeholder=True),
        "capability_notes": "Reports are assembled from structured skill outputs. LLM prose generation is not used in $0 mode.",
    },
    "market_monitoring_agent": {
        "title": "Market Monitoring Agent",
        "skills": ["market-discovery", "consumer-demand-analysis"],
        "responsibility": "Prepare a baseline snapshot. Recurring external jobs stay disabled unless founder-authorized.",
        "capabilities": _caps(rule_based_nlp=True, simulated_or_placeholder=True),
        "capability_notes": "Only a baseline snapshot is recorded. Scheduled monitoring is a disabled placeholder.",
    },
}

# DAG: independent analyst stages run in parallel after the director scopes the market.
TASK_GRAPH: list[dict[str, Any]] = [
    {"id": "direct", "role": "research_director", "skill": "market-discovery", "depends_on": []},
    {
        "id": "demand",
        "role": "consumer_intelligence_analyst",
        "skill": "consumer-demand-analysis",
        "depends_on": ["direct"],
    },
    {
        "id": "compete",
        "role": "competitive_intelligence_analyst",
        "skill": "competitor-intelligence",
        "depends_on": ["direct"],
    },
    {
        "id": "geo",
        "role": "geographic_intelligence_analyst",
        "skill": "geographic-analysis",
        "depends_on": ["direct"],
    },
    {
        "id": "score",
        "role": "opportunity_discovery_analyst",
        "skill": "opportunity-scoring",
        "depends_on": ["demand", "compete", "geo"],
    },
    {
        "id": "prospect",
        "role": "opportunity_discovery_analyst",
        "skill": "agency-prospecting",
        "depends_on": ["compete"],
    },
    {
        "id": "economics",
        "role": "economic_analyst",
        "skill": "economic-feasibility",
        "depends_on": ["score"],
    },
    {
        "id": "skeptic",
        "role": "skeptical_investment_analyst",
        "skill": "acquisition-analysis",
        "depends_on": ["score", "economics"],
    },
    {
        "id": "verify",
        "role": "evidence_verification_analyst",
        "skill": "evidence-validation",
        "depends_on": ["direct", "demand", "compete", "geo", "score", "prospect", "economics", "skeptic"],
    },
    {
        "id": "report",
        "role": "report_generation_specialist",
        "skill": "report-generation",
        "depends_on": ["verify"],
    },
]


def capability_matrix() -> list[dict[str, Any]]:
    rows = []
    for role_id, role in RESEARCH_ROLES.items():
        rows.append(
            {
                "role_id": role_id,
                "title": role["title"],
                "skills": role["skills"],
                "capabilities": role["capabilities"],
                "notes": role["capability_notes"],
            }
        )
    return rows
