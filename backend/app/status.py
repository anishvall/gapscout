"""Explicit implementation-status vocabulary used in API, UI, and docs."""

FULLY_IMPLEMENTED_AND_TESTED = "Fully implemented and tested"
IMPLEMENTED_BUT_UNTESTED = "Implemented but untested"
PARTIALLY_IMPLEMENTED = "Partially implemented"
SIMULATED = "Simulated functionality"
SYNTHETIC_DATA = "Synthetic data"
REAL_PUBLIC_DATA = "Real public data"
PLANNED = "Planned functionality"

FEATURE_STATUS = {
    "auth_tenant_isolation": FULLY_IMPLEMENTED_AND_TESTED,
    "market_selection": FULLY_IMPLEMENTED_AND_TESTED,
    "industry_selection": FULLY_IMPLEMENTED_AND_TESTED,
    "csv_json_import": FULLY_IMPLEMENTED_AND_TESTED,
    "synthetic_seed_dataset": SYNTHETIC_DATA,
    "analyze_1000_records": FULLY_IMPLEMENTED_AND_TESTED,
    "complaint_and_request_views": FULLY_IMPLEMENTED_AND_TESTED,
    "competitor_comparison": FULLY_IMPLEMENTED_AND_TESTED,
    "opportunity_discovery": FULLY_IMPLEMENTED_AND_TESTED,
    "demand_query": FULLY_IMPLEMENTED_AND_TESTED,
    "evidence_traceability": FULLY_IMPLEMENTED_AND_TESTED,
    "confidence_and_limitations": FULLY_IMPLEMENTED_AND_TESTED,
    "report_export": FULLY_IMPLEMENTED_AND_TESTED,
    "saved_analyses": FULLY_IMPLEMENTED_AND_TESTED,
    "deterministic_nlp": FULLY_IMPLEMENTED_AND_TESTED,
    "openai_adapter": PLANNED,
    "xai_adapter": PLANNED,
    "live_geographic_intelligence": REAL_PUBLIC_DATA,
    "live_yelp_google_apis": PLANNED,
    "subscription_billing": PLANNED,
    "market_alerts": PLANNED,
    "acquisition_analyzer": PLANNED,
    "drive_time_isochrones": PLANNED,
    "profitability_estimates": SIMULATED,
    "scoring_v1": "Preserved for comparison",
    "scoring_v2": FULLY_IMPLEMENTED_AND_TESTED,
    "research_skills": FULLY_IMPLEMENTED_AND_TESTED,
    "research_orchestration": FULLY_IMPLEMENTED_AND_TESTED,
    "research_cli": FULLY_IMPLEMENTED_AND_TESTED,
    "real_public_demand_intelligence": REAL_PUBLIC_DATA,
    "authorized_consumer_feedback_upload": FULLY_IMPLEMENTED_AND_TESTED,
    "first_party_survey_collection": FULLY_IMPLEMENTED_AND_TESTED,
    "consumer_evidence_classification": FULLY_IMPLEMENTED_AND_TESTED,
    "scheduled_research_jobs": PLANNED,
}
