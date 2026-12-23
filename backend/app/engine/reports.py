"""Twelve-section research reports for CLI, skills, and job endpoints."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from io import BytesIO
from typing import Any

from fpdf import FPDF

from app.engine.serialize import json_safe
from app.orchestration.roles import capability_matrix

SECTION_TITLES = [
    "Executive summary",
    "Market overview",
    "Ranked business opportunities",
    "Customer demand evidence",
    "Competitor weaknesses",
    "Supply-demand analysis",
    "Geographic analysis",
    "Estimated startup economics",
    "Confidence intervals",
    "Risk assessment",
    "Source citations and data-origin disclosure",
    "Recommended validation experiments",
]


def _pdf_safe(text: str) -> str:
    return (
        str(text)
        .replace("—", "-")
        .replace("–", "-")
        .replace("“", '"')
        .replace("”", '"')
        .replace("’", "'")
        .replace("•", "-")
    )


def build_report_payload(research: dict[str, Any]) -> dict[str, Any]:
    market = research.get("market") or {}
    query = market.get("query") or research.get("query") or {}
    scoring = research.get("opportunity_scoring") or {}
    if market.get("ranking_eligible") is False or scoring.get("ranking_eligibility") == "ineligible_missing_consumer_demand":
        opportunities = []
    else:
        opportunities = scoring.get("ranked") or market.get("opportunities") or []
        if market.get("data_origin") == "real_public":
            opportunities = [row for row in opportunities if row.get("ranking_eligible") is True]
    top_n = query.get("opportunities")
    if top_n is None:
        top_n = 5
    ranked = opportunities[: int(top_n)]
    demand = research.get("consumer_demand") or {}
    competitors = research.get("competitor_intelligence") or {}
    geography = research.get("geographic_analysis") or market.get("geography") or {}
    economics = research.get("economic_feasibility") or {}
    risks = research.get("risk_assessment") or {}
    evidence = research.get("evidence_validation") or {}
    discovery = research.get("market_discovery") or {}
    dataset = market.get("dataset") or {}
    data_origin = market.get("data_origin") or dataset.get("data_origin") or "unknown"
    is_synthetic = data_origin == "synthetic_demo" or bool(market.get("is_synthetic"))
    if data_origin == "synthetic_demo":
        disclaimer = "SYNTHETIC DEMONSTRATION DATA — not real consumer reviews or verified market outcomes."
    elif data_origin == "mixed":
        disclaimer = "MIXED DATA ORIGINS — record-level provenance is preserved; confidence is reduced."
    elif data_origin == "unknown":
        disclaimer = "UNKNOWN PROVENANCE — origin metadata is missing; findings are unverified."
    elif data_origin == "real_public":
        disclaimer = "Public-source records. Findings are statistical summaries, not guarantees."
    else:
        disclaimer = "Imported authorized dataset. Findings are statistical summaries, not guarantees."
    provenance = {
        "data_origin": data_origin,
        "origin_counts": market.get("origin_counts") or dataset.get("origin_counts") or {},
        "excluded_synthetic": market.get("excluded_synthetic") or 0,
        "excluded_synthetic_commercial": market.get("excluded_synthetic_commercial") or market.get("excluded_synthetic") or 0,
        "excluded_unknown_commercial": market.get("excluded_unknown_commercial") or 0,
        "excluded_missing_commercial_rights": market.get("excluded_missing_commercial_rights") or 0,
        "allow_synthetic": bool(market.get("allow_synthetic") or query.get("allow_synthetic")),
        "allow_unknown": bool(market.get("allow_unknown") or query.get("allow_unknown")),
        "pre_filter_data_origin": market.get("pre_filter_data_origin") or dataset.get("data_origin"),
        "retained_data_origin": market.get("retained_data_origin") or data_origin,
        "retained_origin_counts": market.get("retained_origin_counts") or market.get("origin_counts") or {},
        "warnings": market.get("warnings") or [],
        "geo_exclusions": market.get("geo_exclusions") or geography.get("geo_exclusions") or {},
    }
    citations = []
    for item in (evidence.get("citations") or [])[:40]:
        citations.append(item)
    if not citations:
        for review in (demand.get("evidence") or [])[:20]:
            citations.append(review)

    sections = {
        "executive_summary": {
            "title": SECTION_TITLES[0],
            "body": discovery.get("executive_summary")
            or (
                f"Research assignment for {query.get('location')} within {query.get('radius_miles')} miles. "
                f"Sample size {market.get('sample_size', 0)} reviews across {market.get('business_count', 0)} businesses. "
                f"Top opportunity: {(ranked[0].get('industry_label') if ranked else 'none')}."
            ),
            "top_opportunities": [
                {
                    "industry": o.get("industry_label"),
                    "score": o.get("commercial_opportunity_score", o.get("opportunity_score")),
                    "confidence": o.get("confidence_score"),
                    "ranking_eligibility": o.get("ranking_eligibility"),
                }
                for o in ranked
            ] if market.get("ranking_eligible") is not False else [],
            "ranking_eligibility": market.get("ranking_eligibility"),
            "insufficient_data_explanation": market.get("insufficient_data_explanation"),
        },
        "market_overview": {
            "title": SECTION_TITLES[1],
            "sample_size": market.get("sample_size"),
            "business_count": market.get("business_count"),
            "confidence": market.get("confidence"),
            "limitations": (market.get("confidence") or {}).get("limitations") or [],
            "industries_scored": [o.get("industry_label") for o in opportunities],
            "provenance": provenance,
        },
        "ranked_opportunities": {
            "title": SECTION_TITLES[2],
            "items": ranked if market.get("ranking_eligible") is not False else [],
            "ranking_eligibility": market.get("ranking_eligibility") or "eligible",
            "status": "ineligible" if market.get("ranking_eligible") is False else "eligible",
            "insufficient_data_explanation": market.get("insufficient_data_explanation"),
        },
        "customer_demand_evidence": {
            "title": SECTION_TITLES[3],
            "requests": demand.get("requests") or market.get("requests") or [],
            "complaints": demand.get("complaints") or market.get("complaints") or [],
            "evidence": demand.get("evidence") or [],
            "real_public_evidence": (market.get("real_demand") or {}).get("evidence") or demand.get("real_public_evidence") or [],
            "civic_311": (market.get("real_demand") or {}).get("civic_311"),
            "acs_household_context": (market.get("real_demand") or {}).get("acs_household_context"),
            "website_audit_summary": (market.get("real_demand") or {}).get("website_audit_summary"),
            "note": (
                "Review-derived customer demand is reported separately from civic 311 requests, "
                "ACS household context, and public website service-availability observations."
            ),
        },
        "competitor_weaknesses": {
            "title": SECTION_TITLES[4],
            "competitors": (competitors.get("competitors") or market.get("competitors") or [])[:12],
            "note": (
                "Named-business rows report sampled review metrics or public homepage observation states. "
                "Missing detections are not confirmed absent capabilities."
            ),
        },
        "supply_demand_analysis": {
            "title": SECTION_TITLES[5],
            "items": [
                {
                    "industry": o.get("industry_label"),
                    "unmet_demand_index": (o.get("submetrics") or {}).get("unmet_demand_index"),
                    "insufficient_supply": (o.get("components") or {}).get("insufficient_supply"),
                    "competitor_count": o.get("competitor_count"),
                    "request_count": o.get("request_count"),
                    "travel_gap_count": o.get("travel_gap_count"),
                }
                for o in ranked
            ],
        },
        "geographic_analysis": {
            "title": SECTION_TITLES[6],
            **{k: geography.get(k) for k in (
                "geo_provider",
                "geographic_intelligence",
                "geo_provider_note",
                "origin",
                "radius_miles",
                "cities",
                "travel_gaps",
                "travel_gap_interval",
                "supply_density_per_city",
                "geo_exclusions",
            )},
        },
        "estimated_startup_economics": {
            "title": SECTION_TITLES[7],
            "label": "ESTIMATE",
            "items": economics.get("estimates")
            or [
                {
                    "industry": o.get("industry_label"),
                    "estimates": o.get("estimates"),
                    "fits_budget": (o.get("filters") or {}).get("fits_budget"),
                }
                for o in ranked
            ],
            "disclaimer": "ESTIMATE — industry planning ranges, not verified financials or earnings claims.",
        },
        "confidence_intervals": {
            "title": SECTION_TITLES[8],
            "items": [
                {
                    "industry": o.get("industry_label"),
                    "sample_size": o.get("sample_size"),
                    "intervals": o.get("confidence_intervals"),
                }
                for o in ranked
            ],
            "note": "Wilson score intervals are shown for rates. Intervals with n < 30 are marked as not statistically justified.",
        },
        "risk_assessment": {
            "title": SECTION_TITLES[9],
            "items": risks.get("risks") or [],
            "overall": risks.get("overall"),
            "analyst": "Skeptical Investment Analyst",
        },
        "source_citations": {
            "title": SECTION_TITLES[10],
            "data_origin": market.get("data_origin") or dataset.get("data_origin"),
            "licensing": market.get("licensing") or dataset.get("licensing"),
            "is_synthetic": is_synthetic,
            "disclaimer": disclaimer,
            "citations": citations,
            "sources": (market.get("real_demand") or {}).get("sources") or [],
            "provenance_note": dataset.get("provenance_note"),
            "origin_counts": provenance["origin_counts"],
            "excluded_synthetic": provenance["excluded_synthetic"],
            "warnings": provenance["warnings"],
            "capability_transparency": capability_matrix(),
        },
        "validation_experiments": {
            "title": SECTION_TITLES[11],
            "items": research.get("validation_experiments")
            or (ranked[0].get("validation_experiments") if ranked else [])
            or [
                "Interview 10 local customers about the top unmet request.",
                "Mystery-shop two incumbents for the leading complaint category.",
                "Price-test the willingness-to-pay signal with a landing page.",
            ],
        },
    }
    return json_safe(
        {
            "report_type": "gapscout_agent_research",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "query": query,
            "disclaimer": disclaimer,
            "is_synthetic": is_synthetic,
            "data_origin": data_origin,
            "provenance": provenance,
            "capability_transparency": capability_matrix(),
            "geographic_market_overview": market.get("geographic_market_overview"),
            "preliminary_opportunity_hypotheses": market.get("preliminary_opportunity_hypotheses") or [],
            "consumer_demand_analysis": market.get("consumer_demand_analysis"),
            "evidence_backed_opportunity_ranking": market.get("evidence_backed_opportunity_ranking"),
            "ranking_eligibility": market.get("ranking_eligibility"),
            "evidence_coverage": market.get("evidence_coverage"),
            "evidence_quality": market.get("evidence_quality"),
            "evidence_sufficiency": market.get("evidence_sufficiency"),
            "insufficient_data_explanation": market.get("insufficient_data_explanation"),
            "data_coverage": market.get("data_coverage") or (dataset.get("data_coverage") if isinstance(dataset, dict) else None) or {
                key: (market.get("dataset") or {}).get(key) for key in (
                    "total_source_records_scanned",
                    "aggregate_statistics_count",
                    "retained_evidence_records",
                    "geographically_matched_evidence",
                    "commercially_eligible_evidence",
                )
            },
            "job_id": research.get("job_id"),
            "cost_usd": research.get("cost_usd") if research.get("cost_usd") is not None else 0.0,
            "provider": research.get("provider") if research.get("provider") is not None else "deterministic",
            "sections": sections,
            "section_order": list(sections.keys()),
        }
    )


def report_markdown(payload: dict[str, Any]) -> str:
    lines = [
        "# GapScout Market Research Report",
        "",
        f"**{payload['disclaimer']}**",
        "",
        f"- Location: {(payload.get('query') or {}).get('location')}",
        f"- Radius: {(payload.get('query') or {}).get('radius_miles')} miles",
        f"- Industry: {(payload.get('query') or {}).get('industry')}",
        f"- Data origin: {payload.get('data_origin')}",
        f"- Synthetic records: {(payload.get('provenance') or {}).get('origin_counts', {}).get('synthetic_demo', 0)}",
        f"- Provider: {payload.get('provider')} · Cost USD: {payload.get('cost_usd')}",
        f"- Origin counts: {(payload.get('provenance') or {}).get('origin_counts')}",
        f"- Pre-filter origin: {(payload.get('provenance') or {}).get('pre_filter_data_origin')}",
        f"- Retained origin: {(payload.get('provenance') or {}).get('retained_data_origin')}",
        f"- Synthetic records excluded: {(payload.get('provenance') or {}).get('excluded_synthetic_commercial')}",
        f"- Unknown-origin records excluded: {(payload.get('provenance') or {}).get('excluded_unknown_commercial')}",
        f"- Missing commercial rights excluded: {(payload.get('provenance') or {}).get('excluded_missing_commercial_rights')}",
        f"- Ranking eligibility: {payload.get('ranking_eligibility')}",
        f"- Evidence sufficiency: {(payload.get('evidence_sufficiency') or {}).get('label') or (payload.get('evidence_sufficiency') or {}).get('level')}",
        f"- Evidence sufficiency calibration: {(payload.get('evidence_sufficiency') or {}).get('calibration_status')}",
        f"- Evidence sample size: {(payload.get('evidence_quality') or {}).get('sample_size')}",
        f"- Unique evidence count: {(payload.get('evidence_quality') or {}).get('unique_evidence_count')}",
        f"- Source diversity: {((payload.get('evidence_quality') or {}).get('source_diversity') or {}).get('distinct_source_count')}",
        f"- Geographic coverage units: {((payload.get('evidence_quality') or {}).get('geographic_coverage') or {}).get('distinct_geo_units')}",
        f"- Total source records scanned: {(payload.get('data_coverage') or {}).get('total_source_records_scanned')}",
        f"- Aggregate statistics count: {(payload.get('data_coverage') or {}).get('aggregate_statistics_count')}",
        f"- Retained evidence records: {(payload.get('data_coverage') or {}).get('retained_evidence_records')}",
        f"- Geographically matched evidence: {(payload.get('data_coverage') or {}).get('geographically_matched_evidence')}",
        f"- Commercially eligible evidence: {(payload.get('data_coverage') or {}).get('commercially_eligible_evidence')}",
        "",
    ]
    for warning in (payload.get("provenance") or {}).get("warnings") or []:
        lines.append(f"- Warning: {warning}")
    if (payload.get("provenance") or {}).get("warnings"):
        lines.append("")
    sections = payload.get("sections") or {}
    exec_sum = sections.get("executive_summary") or {}
    lines += ["## 1. Executive summary", "", str(exec_sum.get("body") or ""), ""]
    overview = sections.get("market_overview") or {}
    lines += [
        "## 2. Market overview",
        "",
        f"- Sample size: {overview.get('sample_size')}",
        f"- Businesses: {overview.get('business_count')}",
        f"- Confidence: {(overview.get('confidence') or {}).get('score')}",
        "",
    ]
    for item in overview.get("limitations") or []:
        lines.append(f"- {item}")
    geo_overview = payload.get("geographic_market_overview") or {}
    if geo_overview:
        lines += [
            "",
            "## Geographic market overview",
            "",
            f"- Radius population: {geo_overview.get('population')}",
            f"- Population methodology: {(geo_overview.get('population_methodology') or {}).get('methodology')}",
            f"- Businesses in scope: {geo_overview.get('business_count')}",
        ]
    hypotheses = payload.get("preliminary_opportunity_hypotheses") or []
    if hypotheses:
        lines += ["", "## Preliminary opportunity hypotheses", ""]
        for item in hypotheses[:8]:
            lines.append(
                f"- {item.get('industry_label')}: competitors {item.get('competitor_count')}, "
                f"ease of entry {item.get('ease_of_market_entry')}. {item.get('note')}"
            )
    demand_block = payload.get("consumer_demand_analysis") or {}
    if demand_block:
        lines += [
            "",
            "## Consumer demand analysis",
            "",
            f"- Status: {demand_block.get('status')}",
            f"- {demand_block.get('note')}",
        ]
    ranking_block = payload.get("evidence_backed_opportunity_ranking") or {}
    if ranking_block:
        lines += [
            "",
            "## Evidence-backed opportunity ranking",
            "",
            f"- Status: {ranking_block.get('status')}",
            f"- Eligibility: {ranking_block.get('ranking_eligibility')}",
            f"- {ranking_block.get('insufficient_data_explanation') or ''}",
        ]
    lines += ["", "## 3. Ranked business opportunities", ""]
    ranked_section = sections.get("ranked_opportunities") or {}
    if ranked_section.get("status") == "ineligible":
        lines.append(
            f"- Ranking unavailable / ineligible. {ranked_section.get('insufficient_data_explanation') or payload.get('insufficient_data_explanation') or ''}"
        )
    elif not (ranked_section.get("items") or []):
        lines.append("- No ranked opportunities matched this assignment.")
    for opp in ranked_section.get("items") or []:
        lines.append(
            f"- **{opp.get('industry_label')}**: score {opp.get('commercial_opportunity_score', opp.get('opportunity_score'))} "
            f"(confidence {opp.get('confidence_score')}, n={opp.get('sample_size')})"
        )
    demand = sections.get("customer_demand_evidence") or {}
    lines += ["", "## 4. Customer demand evidence", ""]
    for req in (demand.get("requests") or [])[:8]:
        ids = ", ".join((req.get("review_ids") or [])[:5])
        examples = "; ".join(str(x) for x in (req.get("examples") or [])[:2])
        lines.append(f"- {req.get('kind')}: {req.get('count')} mentions. Examples: {examples}. Evidence IDs: {ids}")
    for ev in (demand.get("evidence") or [])[:8]:
        if not ev.get("review_id"):
            continue
        excerpt = (ev.get("text") or "")[:180]
        lines.append(f"- Review {ev.get('review_id')} ({ev.get('business_name')}): \"{excerpt}\"")
    civic = demand.get("civic_311") or {}
    if civic:
        lines.append(
            f"- Civic 311 source: {civic.get('row_count')} San Jose service requests; "
            f"sample citations {len(civic.get('sample_records') or [])}. Not customer reviews."
        )
    acs = demand.get("acs_household_context") or {}
    if acs:
        lines.append(
            f"- ACS household context: {acs.get('households')} households, "
            f"{acs.get('renter_occupied')} renter-occupied units. Not purchasing transactions."
        )
    for ev in (demand.get("real_public_evidence") or [])[:8]:
        excerpt = (ev.get("text") or ev.get("claim") or "")[:180]
        lines.append(
            f"- {ev.get('evidence_class')} {ev.get('id')}: {excerpt} "
            f"Source: {ev.get('source_url') or ev.get('source')}"
        )
    lines += ["", "## 5. Competitor weaknesses", ""]
    for row in (sections.get("competitor_weaknesses") or {}).get("competitors") or []:
        weaknesses = ", ".join(f"{name} ({count})" for name, count in (row.get("top_weaknesses") or [])[:3])
        if row.get("data_origin") == "real_public" or row.get("observation_state"):
            lines.append(
                f"- {row.get('name')} ({row.get('city')}): observation {row.get('observation_state')}. "
                f"{row.get('observation') or ''}"
            )
        else:
            lines.append(
                f"- {row.get('name')} ({row.get('city')}): n={row.get('review_count')}, "
                f"negative share {row.get('negative_share')}, themes: {weaknesses or 'none'}. "
                f"Evidence IDs: {', '.join((row.get('evidence_review_ids') or [])[:4])}"
            )
    lines += ["", "## 6. Supply-demand analysis", ""]
    for item in (sections.get("supply_demand_analysis") or {}).get("items") or []:
        lines.append(
            f"- {item.get('industry')}: unmet demand index {item.get('unmet_demand_index')}, "
            f"insufficient supply {item.get('insufficient_supply')}, competitors {item.get('competitor_count')}"
        )
    geo = sections.get("geographic_analysis") or {}
    supply = geo.get("geographic_intelligence") or {}
    lines += [
        "",
        "## 7. Geographic analysis",
        "",
        f"- Provider: {geo.get('geo_provider')}",
        f"- Note: {geo.get('geo_provider_note')}",
        f"- Cities: {geo.get('cities')}",
        f"- Travel-gap interval: {geo.get('travel_gap_interval')}",
        f"- Geographic exclusions: {geo.get('geo_exclusions')}",
        f"- Public candidate locations in radius: {supply.get('candidate_count', 'unavailable')}. {supply.get('limitation', '')}",
        f"- Snapshot: {supply.get('snapshot_id', 'unavailable')} {supply.get('attribution', '')}",
        "",
        "## 8. Estimated startup economics",
        "",
        "**ESTIMATE** — industry planning ranges, not verified financials.",
        "",
    ]
    for item in (sections.get("estimated_startup_economics") or {}).get("items") or []:
        est = item.get("estimates") or item
        lines.append(
            f"- {item.get('industry') or item.get('industry_label')}: "
            f"ESTIMATE startup ${est.get('startup_cost_low')}–${est.get('startup_cost_high')}; "
            f"owner earnings ${est.get('owner_earnings_low')}–${est.get('owner_earnings_high')}"
        )
    lines += ["", "## 9. Confidence intervals", ""]
    for item in (sections.get("confidence_intervals") or {}).get("items") or []:
        lines.append(f"- {item.get('industry')} (n={item.get('sample_size')}): {json.dumps(item.get('intervals'))}")
    lines += ["", "## 10. Risk assessment", ""]
    risk = sections.get("risk_assessment") or {}
    lines.append(str(risk.get("overall") or ""))
    for item in risk.get("items") or []:
        lines.append(f"- {item.get('title')}: {item.get('detail')}")
    cites = sections.get("source_citations") or {}
    lines += [
        "",
        "## 11. Source citations and data-origin disclosure",
        "",
        f"- Data origin: {cites.get('data_origin')}",
        f"- Synthetic: {cites.get('is_synthetic')}",
        f"- Licensing: {json.dumps(cites.get('licensing'))}",
        f"- Origin counts: {cites.get('origin_counts')}",
        f"- Warnings: {cites.get('warnings')}",
        "",
        "Capability transparency:",
    ]
    for row in cites.get("capability_transparency") or payload.get("capability_transparency") or []:
        caps = row.get("capabilities") or {}
        lines.append(
            f"- {row.get('title')}: deterministic={caps.get('deterministic_calculations')}, "
            f"rule-based NLP={caps.get('rule_based_nlp')}, external data={caps.get('external_data_retrieval')}, "
            f"LLM={caps.get('llm_reasoning')}, simulated/placeholder={caps.get('simulated_or_placeholder')}. "
            f"{row.get('notes')}"
        )
    lines.append("")
    for cite in (cites.get("citations") or [])[:15]:
        lines.append(
            f"- {cite.get('review_id') or cite.get('id')}: {(cite.get('text') or cite.get('claim') or '')[:160]}"
        )
    lines += ["", "## 12. Recommended validation experiments", ""]
    for item in (sections.get("validation_experiments") or {}).get("items") or []:
        lines.append(f"- {item}")
    return "\n".join(lines) + "\n"


def report_html(payload: dict[str, Any]) -> str:
    md_like = report_markdown(payload).replace("&", "&amp;").replace("<", "&lt;")
    banner = "#7c2d12" if payload.get("is_synthetic") else "#0f172a"
    body = "".join(f"<p>{line}</p>" if line and not line.startswith("#") else f"<h2>{line.lstrip('# ').strip()}</h2>" if line.startswith("#") else "" for line in md_like.splitlines())
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"/><title>GapScout Research Report</title>
<style>
body {{ font-family: Georgia, serif; margin: 40px; color: #111; }}
.banner {{ background: {banner}; color: white; padding: 12px 16px; font-family: sans-serif; }}
h2 {{ font-family: sans-serif; margin-top: 24px; }}
</style></head>
<body>
<div class="banner">{payload.get("disclaimer")}</div>
{body}
</body></html>
"""


def report_pdf(payload: dict[str, Any]) -> bytes:
    markdown = report_markdown(payload)
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    width = pdf.epw

    def write(text: str, h: float = 5) -> None:
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(width, h, _pdf_safe(text))

    pdf.set_font("Helvetica", "B", 14)
    write("GapScout Market Research Report", 8)
    pdf.set_font("Helvetica", "", 10)
    for line in markdown.splitlines():
        if line.startswith("# "):
            continue
        if line.startswith("## "):
            pdf.ln(2)
            pdf.set_font("Helvetica", "B", 12)
            write(line[3:], 7)
            pdf.set_font("Helvetica", "", 10)
        elif line.startswith("**") and line.endswith("**"):
            pdf.set_font("Helvetica", "B", 10)
            write(line.strip("*"), 5)
            pdf.set_font("Helvetica", "", 10)
        else:
            write(line or " ", 5)
    buf = BytesIO()
    pdf.output(buf)
    return buf.getvalue()


def render_research_report(research: dict[str, Any], fmt: str = "json") -> Any:
    payload = research.get("report") if research.get("report") and "sections" in (research.get("report") or {}) else build_report_payload(research)
    fmt = (fmt or "json").lower()
    if fmt == "json":
        return payload
    if fmt in {"md", "markdown"}:
        return report_markdown(payload)
    if fmt == "html":
        return report_html(payload)
    if fmt == "pdf":
        return report_pdf(payload)
    raise ValueError(f"Unsupported report format: {fmt}")
