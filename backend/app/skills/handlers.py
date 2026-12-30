"""Deterministic handlers for the ten reusable research skills."""

from __future__ import annotations

from typing import Any

from app.engine.reports import build_report_payload
from app.engine.stats import rate_block
from app.skills.runtime import collect_evidence, envelope, run_skill


def _ids_from_clusters(clusters: list[dict[str, Any]], limit: int = 20) -> list[str]:
    ids: list[str] = []
    for cluster in clusters:
        for review_id in cluster.get("review_ids") or []:
            if review_id not in ids:
                ids.append(review_id)
            if len(ids) >= limit:
                return ids
    return ids


def handle_market_discovery(payload: dict[str, Any], market: dict[str, Any]) -> dict[str, Any]:
    query = market["query"]
    ranked = list(market["opportunities"])
    if market.get("data_origin") == "real_public":
        ranked = [row for row in ranked if row.get("ranking_eligible") is True]
    ranked = ranked[: query.get("opportunities") or 5]
    top = ranked[0] if ranked else None
    if market.get("data_origin") == "real_public" and not market.get("sample_size"):
        summary = (
            f"Commercial real-public research for {query.get('location')} within {query.get('radius_miles')} miles "
            f"(industry={query.get('industry')}). "
            f"{market.get('real_public_evidence_count') or 0} civic and website evidence records and "
            f"{market['business_count']} Overture businesses were used. "
            "Authorized customer reviews were not present, so review-derived demand scores are unavailable. "
        )
    else:
        summary = (
            f"{market['sample_size']} classified reviews and {market['business_count']} businesses "
            f"matched {query.get('location')} within {query.get('radius_miles')} miles "
            f"(industry={query.get('industry')}). "
        )
    if market.get("ranking_eligible") is False:
        summary += market.get("insufficient_data_explanation") or (
            "Commercial opportunity ranking is withheld because consumer demand evidence is unavailable."
        )
    elif top:
        summary += (
            f"Highest current opportunity score is {top['industry_label']} at {top['opportunity_score']} "
            f"(confidence {top['confidence_score']})."
        )
    else:
        summary += "No industry slice produced a score."
    evidence_ids = []
    for opp in ranked:
        evidence_ids.extend(opp.get("evidence_review_ids") or [])
    evidence = collect_evidence(market, evidence_ids[:20], "Market discovery ranking cites classified reviews.")
    warnings = list(market.get("warnings") or [])
    if market["sample_size"] == 0:
        warnings.append("No reviews matched the requested market slice.")
    return envelope(
        skill="market-discovery",
        market=market,
        result={
            "executive_summary": summary,
            "query": query,
            "sample_size": market["sample_size"],
            "business_count": market["business_count"],
            "confidence": market["confidence"],
            "candidate_industries": [
                {
                    "industry": o["industry"],
                    "industry_label": o["industry_label"],
                    "opportunity_score": (
                        o.get("commercial_opportunity_score")
                        if market.get("data_origin") == "real_public" or market.get("ranking_eligible") is False
                        else o.get("opportunity_score")
                    ),
                    "sample_size": o["sample_size"],
                    "ranking_eligibility": o.get("ranking_eligibility"),
                    "evidence_review_ids": o.get("evidence_review_ids") or [],
                }
                for o in ranked
            ],
            "ranking_eligibility": market.get("ranking_eligibility"),
            "insufficient_data_explanation": market.get("insufficient_data_explanation"),
            "cities": market["geography"].get("cities"),
            "geo_exclusions": market.get("geo_exclusions"),
            "excluded_synthetic": market.get("excluded_synthetic"),
            "excluded_synthetic_commercial": market.get("excluded_synthetic_commercial"),
            "excluded_unknown_commercial": market.get("excluded_unknown_commercial"),
            "excluded_missing_commercial_rights": market.get("excluded_missing_commercial_rights"),
            "pre_filter_data_origin": market.get("pre_filter_data_origin"),
            "retained_data_origin": market.get("retained_data_origin"),
            "origin_counts": market.get("origin_counts"),
        },
        evidence=evidence,
        warnings=warnings,
    )


def handle_competitor_intelligence(payload: dict[str, Any], market: dict[str, Any]) -> dict[str, Any]:
    competitors = market["competitors"]
    evidence_ids = []
    for row in competitors[:12]:
        evidence_ids.extend(row.get("evidence_review_ids") or [])
    evidence = collect_evidence(
        market,
        evidence_ids[:24],
        "Competitor theme counts are computed from classified review records.",
    )
    return envelope(
        skill="competitor-intelligence",
        market=market,
        result={
            "competitors": competitors[:20],
            "business_count": market["business_count"],
            "note": (
                "Rows report sampled review metrics and cited review IDs. "
                "They do not label a named business as weak or failing."
            ),
        },
        evidence=evidence,
        warnings=["SYNTHETIC DEMONSTRATION DATA is in use."] if market.get("is_synthetic") else [],
    )


def handle_consumer_demand(payload: dict[str, Any], market: dict[str, Any]) -> dict[str, Any]:
    reviews = market["reviews"]
    n = len(reviews)
    request_n = sum(1 for r in reviews if r["classification"].get("requests"))
    travel_n = sum(1 for r in reviews if (r["classification"].get("travel_minutes") or 0) >= 20)
    wtp_n = sum(1 for r in reviews if r["classification"].get("willingness_to_pay"))
    evidence_ids = _ids_from_clusters(market["requests"]) + _ids_from_clusters(market["complaints"])
    evidence = collect_evidence(market, evidence_ids[:24], "Customer demand evidence is tied to explicit review language.")
    real_demand = market.get("real_demand") or {}
    real_evidence = real_demand.get("evidence") or []
    if real_evidence:
        evidence = evidence + [
            {
                "claim": item.get("text") or item.get("note"),
                "review_ids": [item.get("id")] if item.get("id") else [],
                "evidence_id": item.get("id"),
                "evidence_class": item.get("evidence_class"),
                "source": item.get("source"),
                "source_url": item.get("source_url"),
                "data_origin": item.get("data_origin") or market.get("data_origin"),
                "is_customer_review": False,
            }
            for item in real_evidence[:12]
        ]
    return envelope(
        skill="consumer-demand-analysis",
        market=market,
        result={
            "sample_size": n,
            "requests": market["requests"],
            "complaints": market["complaints"],
            "request_rate": rate_block(request_n, n, "explicit request rate") if n else {"status": "unavailable", "reason": "No authorized customer reviews."},
            "travel_gap_rate": rate_block(travel_n, n, "travel-gap rate") if n else {"status": "unavailable", "reason": "No authorized customer reviews."},
            "wtp_rate": rate_block(wtp_n, n, "willingness-to-pay rate") if n else {"status": "unavailable", "reason": "No authorized customer reviews."},
            "evidence": evidence[:12],
            "real_public_evidence": real_evidence[:20],
            "civic_311": real_demand.get("civic_311"),
            "acs_household_context": real_demand.get("acs_household_context"),
            "website_audit_summary": real_demand.get("website_audit_summary"),
            "note": "Complaint volume is not treated as proof of demand. Civic and website signals are not customer reviews.",
        },
        evidence=evidence,
        warnings=["SYNTHETIC DEMONSTRATION DATA is in use."] if market.get("is_synthetic") else [],
    )


def handle_geographic_analysis(payload: dict[str, Any], market: dict[str, Any]) -> dict[str, Any]:
    geo = {**market["geography"], "geographic_intelligence": market["geographic_intelligence"]}
    evidence_ids = [item["review_id"] for item in geo.get("travel_gaps") or []]
    evidence = collect_evidence(market, evidence_ids[:20], "Travel-gap geography is cited to reviews reporting drive time.")
    return envelope(
        skill="geographic-analysis",
        market=market,
        result=geo,
        evidence=evidence,
        warnings=[
            geo.get("geo_provider_note") or "",
            *(["SYNTHETIC DEMONSTRATION DATA is in use."] if market.get("is_synthetic") else []),
        ],
    )


def handle_economic_feasibility(payload: dict[str, Any], market: dict[str, Any]) -> dict[str, Any]:
    budget = market["query"].get("budget")
    estimates = []
    for opp in market["opportunities"]:
        est = dict(opp.get("estimates") or {})
        estimates.append(
            {
                "industry": opp["industry"],
                "industry_label": opp["industry_label"],
                "estimates": est,
                "fits_budget": (opp.get("filters") or {}).get("fits_budget"),
                "budget": budget,
                "label": "ESTIMATE",
            }
        )
    return envelope(
        skill="economic-feasibility",
        market=market,
        result={
            "label": "ESTIMATE",
            "budget": budget,
            "estimates": estimates,
            "disclaimer": "ESTIMATE — industry planning ranges from the GapScout catalog, not verified financials.",
            "catalog_source": "backend/app/geo.py INDUSTRIES planning ranges",
        },
        evidence=[
            {
                "claim": "Startup cost and earnings figures are catalog planning ranges labeled ESTIMATE.",
                "review_ids": [],
                "data_origin": market.get("data_origin"),
                "source": "industry_catalog",
            }
        ],
        warnings=["Profitability figures are simulated planning ranges, not verified financials."],
    )


def handle_opportunity_scoring(payload: dict[str, Any], market: dict[str, Any]) -> dict[str, Any]:
    budget = market["query"].get("budget")
    ranked = list(market["opportunities"])
    if market.get("data_origin") == "real_public":
        ranked = [row for row in ranked if row.get("ranking_eligible") is True]
    if budget is not None:
        fitted = [o for o in ranked if (o.get("filters") or {}).get("fits_budget")]
        ranked = fitted or ranked
    top_n = int(market["query"].get("opportunities") or 5)
    selected = ranked[:top_n]
    evidence_ids = []
    for opp in selected:
        evidence_ids.extend(opp.get("evidence_review_ids") or [])
    evidence = collect_evidence(market, evidence_ids[:24], "Opportunity scores cite the classified reviews in each industry slice.")
    return envelope(
        skill="opportunity-scoring",
        market=market,
        result={
            "ranked": selected if market.get("ranking_eligible") is not False else [],
            "all_ranked": ranked if market.get("ranking_eligible") is not False else [],
            "preliminary_hypotheses": market.get("preliminary_opportunity_hypotheses") or [],
            "ranking_eligibility": market.get("ranking_eligibility") or "eligible",
            "insufficient_data_explanation": market.get("insufficient_data_explanation"),
            "weights_source": "ranked[].active_weights",
            "scoring_module": "app.intelligence.engine.score_slice_with_versions",
            "note": (
                "Commercial ranking withheld because consumer demand evidence is unavailable."
                if market.get("ranking_eligible") is False
                else "Scoring v2 with preserved v1 comparison."
            ),
        },
        evidence=evidence,
        warnings=["SYNTHETIC DEMONSTRATION DATA is in use."] if market.get("is_synthetic") else [],
    )


def handle_acquisition_analysis(payload: dict[str, Any], market: dict[str, Any]) -> dict[str, Any]:
    candidates = []
    for row in market["competitors"]:
        if row["review_count"] < 3:
            continue
        if row["negative_share"] < 0.25 and row["complaint_mentions"] < 2:
            continue
        candidates.append(
            {
                "business_id": row["id"],
                "name": row["name"],
                "city": row["city"],
                "industry": row["industry"],
                "review_count": row["review_count"],
                "negative_share": row["negative_share"],
                "avg_rating": row["avg_rating"],
                "top_weaknesses": row["top_weaknesses"],
                "evidence_review_ids": row["evidence_review_ids"],
                "observation": row["observation"],
                "label": "ESTIMATE",
                "note": "Operational improvement or acquisition screen based on sampled reviews, not a valuation.",
            }
        )
    evidence_ids = []
    for row in candidates[:10]:
        evidence_ids.extend(row.get("evidence_review_ids") or [])
    evidence = collect_evidence(market, evidence_ids[:20], "Acquisition screens cite sampled review IDs.")
    risks = [
        {
            "title": "Synthetic or thin samples can overstate operational problems",
            "detail": "Require primary interviews and on-site visits before any acquisition conversation.",
            "severity": "high" if market.get("is_synthetic") else "medium",
        },
        {
            "title": "Complaint share is not proof of a transferable cash-flow opportunity",
            "detail": "Review language measures reported experience, not revenue, lease terms, or owner willingness to sell.",
            "severity": "high",
        },
        {
            "title": "Startup economics remain catalog estimates",
            "detail": "ESTIMATE ranges cannot support an offer price.",
            "severity": "medium",
        },
    ]
    if market["sample_size"] < 30:
        risks.append(
            {
                "title": "Sample size is insufficient for a confident ranking",
                "detail": f"Only {market['sample_size']} reviews matched this assignment.",
                "severity": "high",
            }
        )
    return envelope(
        skill="acquisition-analysis",
        market=market,
        result={
            "candidates": candidates[:15],
            "risks": risks,
            "overall": (
                "Skeptical screen: treat rankings as hypotheses. Synthetic demonstration data cannot justify an investment."
                if market.get("is_synthetic")
                else "Skeptical screen: verify demand, unit economics, and competitive response before committing capital."
            ),
        },
        evidence=evidence,
        warnings=["Acquisition analysis is a screening aid, not investment advice."],
    )


def handle_agency_prospecting(payload: dict[str, Any], market: dict[str, Any]) -> dict[str, Any]:
    prospects = []
    service_map = {
        "Long wait times": "operations and staffing process review",
        "Pricing dissatisfaction": "offer and pricing communication audit",
        "Customer service issues": "frontline service training",
        "Limited operating hours": "hours and demand-coverage assessment",
        "Scheduling and availability issues": "booking workflow improvement",
        "Communication problems": "follow-up and CRM process design",
        "Capacity and crowding": "capacity planning",
        "Cleanliness issues": "facility standards checklist",
        "Geographic availability gaps": "service-area coverage analysis",
        "Product or service quality problems": "quality assurance review",
    }
    for row in market["competitors"]:
        if row.get("data_origin") == "real_public":
            state = row.get("observation_state") or "information_not_observed"
            if state in {"confirmed_service_availability", "published_information_detected"}:
                continue
            prospects.append(
                {
                    "business_id": row["id"],
                    "name": row["name"],
                    "city": row["city"],
                    "industry": row["industry"],
                    "observed_theme": state,
                    "theme_mentions": 0,
                    "review_count": 0,
                    "suggested_service": "verify published service availability before any outreach",
                    "evidence_review_ids": row.get("evidence_review_ids") or [],
                    "observation": row.get("observation"),
                    "observation_state": state,
                    "confirmed_weakness": False,
                }
            )
            continue
        if not row.get("top_weaknesses"):
            continue
        theme, count = row["top_weaknesses"][0]
        prospects.append(
            {
                "business_id": row["id"],
                "name": row["name"],
                "city": row["city"],
                "industry": row["industry"],
                "observed_theme": theme,
                "theme_mentions": count,
                "review_count": row["review_count"],
                "suggested_service": service_map.get(theme, "customer-experience diagnostic"),
                "evidence_review_ids": row["evidence_review_ids"],
                "observation": (
                    row.get("observation")
                    if row.get("data_origin") == "real_public" or not row.get("review_count")
                    else (
                        f"{count} sampled reviews mention '{theme}' at this location "
                        f"(n={row['review_count']})."
                    )
                ),
            }
        )
    prospects.sort(key=lambda p: (p["theme_mentions"], p["review_count"]), reverse=True)
    evidence_ids = []
    for row in prospects[:10]:
        evidence_ids.extend(row.get("evidence_review_ids") or [])
    evidence = collect_evidence(market, evidence_ids[:20], "Agency prospect observations cite sampled reviews.")
    return envelope(
        skill="agency-prospecting",
        market=market,
        result={
            "prospects": prospects[:20],
            "note": "Prospect lists use factual sampled observations and suggested service improvements, not pejorative labels.",
        },
        evidence=evidence,
        warnings=["Do not export prospect lists with evaluative labels such as weak or failing."],
    )


def handle_evidence_validation(payload: dict[str, Any], market: dict[str, Any]) -> dict[str, Any]:
    known_ids = {r["id"] for r in market["reviews"]}
    known_ids.update(item.get("id") for item in ((market.get("real_demand") or {}).get("evidence") or []) if item.get("id"))
    prior = payload.get("prior_outputs") or {}
    claims = list(payload.get("claims") or [])
    if not claims:
        for skill_name, output in prior.items():
            if skill_name == "prepared_market" or not isinstance(output, dict):
                continue
            for item in output.get("evidence") or []:
                claims.append(
                    {
                        "skill": skill_name,
                        "claim": item.get("claim"),
                        "review_ids": item.get("review_ids")
                        or ([item["review_id"]] if item.get("review_id") else [])
                        or ([item["evidence_id"]] if item.get("evidence_id") else []),
                    }
                )
    validated = []
    rejected = []
    citations = []
    for claim in claims:
        ids = [i for i in (claim.get("review_ids") or []) if i]
        missing = [i for i in ids if i not in known_ids]
        record = {
            "claim": claim.get("claim"),
            "skill": claim.get("skill"),
            "review_ids": ids,
            "missing_review_ids": missing,
            "data_origin": market.get("data_origin"),
            "valid": bool(ids) and not missing,
        }
        if record["valid"]:
            validated.append(record)
            citations.extend(collect_evidence(market, ids[:3], claim.get("claim") or "validated claim"))
        else:
            if not ids:
                record["reason"] = "Claim has no source record IDs."
            else:
                record["reason"] = "One or more cited review IDs are not in the market slice."
            rejected.append(record)
    status = "ok" if not rejected else "ok"
    warnings = []
    if rejected:
        warnings.append(f"{len(rejected)} claims failed evidence validation.")
    if market.get("is_synthetic"):
        warnings.append("All validated citations inherit synthetic_demo origin.")
    evidence = citations[:20] or [
        {
            "claim": "Evidence validation inspected the market slice and upstream citations.",
            "review_ids": list(known_ids)[:8],
            "data_origin": market.get("data_origin"),
        }
    ]
    return envelope(
        skill="evidence-validation",
        market=market,
        result={
            "validated_count": len(validated),
            "rejected_count": len(rejected),
            "validated": validated[:50],
            "rejected": rejected[:50],
            "citations": citations[:40],
            "known_review_count": len(known_ids),
        },
        evidence=evidence,
        warnings=warnings,
        status=status,
    )


def handle_report_generation(payload: dict[str, Any], market: dict[str, Any]) -> dict[str, Any]:
    prior = payload.get("prior_outputs") or {}
    research = {
        "market": market,
        "query": market.get("query"),
        "market_discovery": (prior.get("market-discovery") or {}).get("result") or {},
        "consumer_demand": (prior.get("consumer-demand-analysis") or {}).get("result") or {},
        "competitor_intelligence": (prior.get("competitor-intelligence") or {}).get("result") or {},
        "geographic_analysis": (prior.get("geographic-analysis") or {}).get("result") or market.get("geography"),
        "economic_feasibility": (prior.get("economic-feasibility") or {}).get("result") or {},
        "opportunity_scoring": (prior.get("opportunity-scoring") or {}).get("result") or {"ranked": market.get("opportunities")},
        "risk_assessment": (prior.get("acquisition-analysis") or {}).get("result") or {},
        "evidence_validation": (prior.get("evidence-validation") or {}).get("result") or {},
        "job_id": payload.get("job_id"),
        "cost_usd": payload.get("cost_usd", 0.0),
        "provider": payload.get("provider") or "deterministic",
        "validation_experiments": None,
    }
    if not research["consumer_demand"]:
        demand = handle_consumer_demand(payload, market)
        research["consumer_demand"] = demand["result"]
    if not research["competitor_intelligence"]:
        research["competitor_intelligence"] = handle_competitor_intelligence(payload, market)["result"]
    if not research["economic_feasibility"]:
        research["economic_feasibility"] = handle_economic_feasibility(payload, market)["result"]
    if not research["risk_assessment"]:
        research["risk_assessment"] = handle_acquisition_analysis(payload, market)["result"]
    if not research["market_discovery"]:
        research["market_discovery"] = handle_market_discovery(payload, market)["result"]
    report = build_report_payload(research)
    required = [
        "executive_summary",
        "market_overview",
        "ranked_opportunities",
        "customer_demand_evidence",
        "competitor_weaknesses",
        "supply_demand_analysis",
        "geographic_analysis",
        "estimated_startup_economics",
        "confidence_intervals",
        "risk_assessment",
        "source_citations",
        "validation_experiments",
    ]
    missing = [key for key in required if key not in (report.get("sections") or {})]
    evidence = collect_evidence(
        market,
        _ids_from_clusters(market.get("requests") or [])[:12],
        "Report sections cite source review IDs collected by upstream skills.",
    )
    return envelope(
        skill="report-generation",
        market=market,
        result={"report": report, "missing_sections": missing, "section_count": len(report.get("sections") or {})},
        evidence=evidence,
        warnings=["SYNTHETIC DEMONSTRATION DATA is in use."] if market.get("is_synthetic") else [],
        status="ok" if not missing else "error",
    )


HANDLERS = {
    "market-discovery": handle_market_discovery,
    "competitor-intelligence": handle_competitor_intelligence,
    "consumer-demand-analysis": handle_consumer_demand,
    "geographic-analysis": handle_geographic_analysis,
    "economic-feasibility": handle_economic_feasibility,
    "opportunity-scoring": handle_opportunity_scoring,
    "acquisition-analysis": handle_acquisition_analysis,
    "agency-prospecting": handle_agency_prospecting,
    "evidence-validation": handle_evidence_validation,
    "report-generation": handle_report_generation,
}


def execute_named(skill: str, payload: dict[str, Any]) -> dict[str, Any]:
    handler = HANDLERS[skill]
    return run_skill(skill, payload, handler)
