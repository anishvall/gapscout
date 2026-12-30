import json
from pathlib import Path

import pytest

from fastapi.testclient import TestClient

from app.cli import main
from app.demand.intake import (
    classify_public_signal,
    load_authorized_reviews,
    load_survey_records,
    map_survey_to_tiers,
)
from app.demand.website_audit import (
    classify_website_observation,
    extract_booking_links,
    extract_opening_hours,
)
from app.engine.errors import DatasetError
from app.skills.registry import execute_skill
from app.demand.snapshot import load_real_demand_snapshot, real_demand_snapshot_path
from app.demand.website_audit import audit_homepage
from app.engine.market import prepare_market
from app.engine.reports import render_research_report
from app.orchestration.orchestrator import ResearchOrchestrator
from app.orchestration.store import ResearchStore
from tests.conftest import auth_header, register

SNAPSHOT = real_demand_snapshot_path()
TEMPLATES = Path(__file__).resolve().parents[1] / "data" / "templates"


def test_snapshot_is_real_public_with_provenance():
    snapshot = load_real_demand_snapshot()
    dataset = snapshot["dataset"]
    assert dataset["data_origin"] == "real_public"
    assert dataset["commercial_rights"] is True
    assert dataset["is_synthetic"] is False
    assert dataset["retrieved_at"]
    assert snapshot["civic_311"]["row_count"] > 0
    assert snapshot["civic_311"]["source_url"].startswith("https://data.sanjoseca.gov/")
    assert snapshot["acs_household_context"]["households"] > 0
    assert snapshot["website_audits"]
    for source in snapshot["sources"]:
        assert source["data_origin"] == "real_public"
        assert source["commercial_rights"] is True
        assert source.get("license")
        assert source.get("retrieved_at") or dataset["retrieved_at"]
    for row in snapshot["civic_311"]["sample_records"]:
        assert row["evidence_class"] == "civic_service_request"
        assert row["is_customer_review"] is False
        assert row["is_verified_transaction"] is False
        assert row["commercial_rights"] is True
    for row in snapshot["website_audits"]:
        assert row["evidence_class"] == "public_service_availability"
        assert row["is_customer_review"] is False
        assert "robots" in row
        if row.get("skip_reason") == "robots_disallowed":
            assert row["reachable"] is False


def test_templates_are_not_mixed_into_snapshot():
    snapshot = load_real_demand_snapshot()
    blob = json.dumps(snapshot)
    assert "TEMPLATE-SURVEY-001" not in blob
    assert "TEMPLATE-REVIEW-001" not in blob
    survey = json.loads((TEMPLATES / "first_party_survey_template.json").read_text(encoding="utf-8"))
    reviews = json.loads((TEMPLATES / "authorized_review_export_template.json").read_text(encoding="utf-8"))
    assert survey["dataset"]["template"] is True
    assert reviews["dataset"]["not_real_san_jose_demand"] is True


def test_robots_disallow_skips_homepage_fetch():
    calls = []

    def robots_loader(url):
        return {
            "robots_url": "https://example.test/robots.txt",
            "fetched": True,
            "status": 200,
            "allowed": False,
            "reason": "disallowed by robots.txt",
        }

    def fetcher(url, timeout=12, max_bytes=None):
        calls.append(url)
        return 200, "text/html", b"<html><body>secret</body></html>"

    result = audit_homepage(
        "https://example.test/private",
        robots_loader=robots_loader,
        fetcher=fetcher,
    )
    assert result["skip_reason"] == "robots_disallowed"
    assert result["reachable"] is False
    assert calls == []
    assert result["online_booking"]["status"] == "unavailable"
    assert result["opening_hours"]["status"] == "unavailable"


def test_homepage_extracts_published_fields_and_marks_missing_unavailable():
    html = b"""
    <html><head><title>Cafe</title>
    <script type="application/ld+json">
    {"@type":"CafeOrCoffeeShop","openingHours":["Mo-Fr 07:00-19:00","Sa 08:00-18:00"]}
    </script></head>
    <body><a href="/book-appointment">Book appointment</a><p>Espresso and weekend brunch.</p></body></html>
    """

    def robots_loader(url):
        return {"robots_url": url, "fetched": True, "status": 200, "allowed": True, "reason": "allowed"}

    def fetcher(url, timeout=12, max_bytes=None):
        return 200, "text/html", html

    result = audit_homepage(
        "https://cafe.example.test/",
        industry="coffee_shops",
        robots_loader=robots_loader,
        fetcher=fetcher,
    )
    assert result["reachable"] is True
    assert result["opening_hours"]["status"] == "published"
    assert result["online_booking"]["status"] == "published"
    assert "coffee" in result["service_keywords"]["industry_keywords"] or result["service_keywords"]["status"] == "published"

    bare = audit_homepage(
        "https://bare.example.test/",
        industry="coffee_shops",
        robots_loader=robots_loader,
        fetcher=lambda url, timeout=12, max_bytes=None: (200, "text/html", b"<html><body>Hello</body></html>"),
    )
    assert bare["opening_hours"]["status"] == "unavailable"
    assert bare["online_booking"]["status"] == "unavailable"


def test_public_signals_are_not_reviews_or_transactions():
    civic = classify_public_signal(
        {"id": "sj311-1", "evidence_class": "civic_service_request", "data_origin": "real_public"}
    )
    website = classify_public_signal(
        {"id": "web-1", "evidence_class": "public_service_availability", "data_origin": "real_public"}
    )
    assert civic["is_customer_review"] is False
    assert civic["is_verified_transaction"] is False
    assert website["is_customer_review"] is False
    assert website["eight_tier_mapping"] == "unavailable"


def test_survey_intake_keeps_transaction_tiers_unavailable_without_provenance():
    tiers = map_survey_to_tiers(
        {
            "general_consumer_interest": True,
            "explicit_customer_request": "Need weekend hours",
            "stated_willingness_to_pay": "Would pay more for mobile service",
        }
    )
    by_key = {row["key"]: row for row in tiers}
    assert by_key["general_consumer_interest"]["status"] == "measured"
    assert by_key["stated_willingness_to_pay"]["status"] == "measured"
    assert by_key["verified_transactions"]["status"] == "unavailable"
    assert by_key["repeat_transactions"]["status"] == "unavailable"
    loaded = load_survey_records(
        [
            {
                "survey_id": "s1",
                "city": "San Jose",
                "industry": "coffee_shops",
                "collected_at": "2026-12-01",
                "consent_to_analyze": True,
                "commercial_rights": True,
                "general_consumer_interest": True,
            }
        ]
    )
    assert loaded[0]["data_origin"] == "authorized_import"
    reviews = load_authorized_reviews(
        [
            {
                "business_name": "Owner Cafe",
                "review_text": "Please stay open later.",
                "city": "San Jose",
                "rights_declaration": "Owner authorized this export for analysis.",
                "commercial_rights": True,
            }
        ]
    )
    assert reviews[0]["evidence_class"] == "authorized_customer_review"
    unverified = map_survey_to_tiers(
        {
            "financial_commitment": {"amount": 20},
            "verified_transaction": {"verified": True},
            "repeat_transaction": {"verified": True, "repeat_count": 2},
        }
    )
    by_key = {row["key"]: row for row in unverified}
    assert by_key["financial_commitments"]["status"] == "unavailable"
    assert by_key["verified_transactions"]["status"] == "unavailable"
    assert by_key["repeat_transactions"]["status"] == "unavailable"
    assert by_key["verified_transactions"]["transaction_validated"] is False


def test_commercial_san_jose_research_uses_zero_synthetic_records(tmp_path):
    market = prepare_market(
        {
            "location": "San Jose, CA",
            "radius_miles": 15,
            "industry": "any",
            "budget": 100000,
            "dataset_path": str(SNAPSHOT),
        }
    )
    assert market["data_origin"] == "real_public"
    assert market["is_synthetic"] is False
    assert market["synthetic_records"] == 0
    assert market["origin_counts"].get("synthetic_demo", 0) == 0
    assert market["sample_size"] == 0
    assert market["reviews"] == []
    assert market["real_public_evidence_count"] > 0
    assert market["licensing"]["data_origin"] == "real_public"
    assert market["opportunities"]
    top = market["opportunities"][0]
    assert top["scoring_version"] == "v2"
    tiers = {row["key"]: row for row in top.get("evidence_tiers") or []}
    assert tiers["verified_transactions"]["status"] == "unavailable"
    assert tiers["general_consumer_interest"]["status"] == "unavailable"
    assert all(item.get("is_customer_review") is False for item in market["real_demand"]["evidence"])

    store = ResearchStore(tmp_path / "jobs.sqlite")
    job = ResearchOrchestrator(store).submit(
        {
            "location": "San Jose, CA",
            "radius_miles": 15,
            "industry": "any",
            "budget": 100000,
            "opportunities": 5,
            "dataset_path": str(SNAPSHOT),
            "provider": "deterministic",
            "max_cost_usd": 0,
        }
    )
    assert job["status"] == "complete", job.get("error")
    assert job["cost_usd"] == 0.0
    report = job["result"]["report"]
    assert report["data_origin"] == "real_public"
    assert report["is_synthetic"] is False
    assert len(report["sections"]) == 12
    payload = render_research_report(job["result"], fmt="json")
    assert payload["data_origin"] == "real_public"
    assert payload["cost_usd"] == 0.0


def test_cli_commercial_default_writes_real_public_report(tmp_path):
    code = main(
        [
            "research",
            "--location",
            "San Jose, CA",
            "--radius",
            "15",
            "--industry",
            "any",
            "--budget",
            "100000",
            "--opportunities",
            "5",
            "--output",
            "pdf",
            "--out-dir",
            str(tmp_path),
            "--out-stem",
            "sj-real",
            "--job-db",
            str(tmp_path / "jobs.sqlite"),
            "--no-cache",
        ]
    )
    assert code == 0
    payload = json.loads((tmp_path / "sj-real.json").read_text(encoding="utf-8"))
    assert payload["data_origin"] == "real_public"
    assert payload["is_synthetic"] is False
    assert (tmp_path / "sj-real.pdf").read_bytes()[:4] == b"%PDF"
    md = (tmp_path / "sj-real.md").read_text(encoding="utf-8")
    assert "real_public" in md
    assert "SYNTHETIC DEMONSTRATION DATA" not in md


def test_real_demand_api_returns_snapshot_provenance(client: TestClient):
    user = register(client, "demand@example.com", "Demand Org")
    headers = auth_header(user["access_token"])
    res = client.get("/api/demand/real-public/san-jose", headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["available"] is True
    assert body["data_origin"] == "real_public"
    assert body["commercial_rights"] is True
    assert body["civic_311_row_count"] > 0
    job = client.post(
        "/api/research/jobs",
        headers=headers,
        json={
            "location": "San Jose, CA",
            "radius": 15,
            "industry": "any",
            "budget": 100000,
            "opportunities": 5,
            "allow_synthetic": False,
        },
    )
    assert job.status_code == 200, job.text
    assert job.json()["status"] == "complete"
    assert job.json()["data_origin"] == "real_public"
    assert job.json()["cost_usd"] == 0.0


def test_facebook_mention_is_not_online_booking():
    result = extract_booking_links(
        "https://cafe.example.test/",
        [("https://facebook.com/cafe", "Facebook")],
        "Find us on Facebook.",
    )
    assert result["status"] == "unavailable"


def test_weekend_hours_require_day_tokens():
    weekday = extract_opening_hours(['{"openingHours":"Mo-Fr 07:00-19:00"}'])
    assert weekday["status"] == "published"
    assert weekday["weekend_mentioned"] is False
    weekend = extract_opening_hours(['{"openingHours":["Mo-Fr 07:00-19:00","Sa 08:00-18:00"]}'])
    assert weekend["weekend_mentioned"] is True


def test_campbell_commercial_research_does_not_load_san_jose_snapshot():
    with pytest.raises(DatasetError) as exc:
        prepare_market({"location": "Campbell, CA", "radius_miles": 15, "industry": "any"})
    assert exc.value.code == "no_commercial_records"


def test_explicit_san_jose_snapshot_rejects_other_cities():
    with pytest.raises(DatasetError) as exc:
        prepare_market(
            {
                "location": "Campbell, CA",
                "radius_miles": 15,
                "dataset_path": str(SNAPSHOT),
            }
        )
    assert exc.value.code == "real_demand_location_mismatch"


def test_industry_query_filters_website_audits():
    market = prepare_market(
        {
            "location": "San Jose, CA",
            "radius_miles": 15,
            "industry": "coffee_shops",
            "dataset_path": str(SNAPSHOT),
        }
    )
    assert market["competitors"]
    assert all(row["industry"] == "coffee_shops" for row in market["competitors"])
    skipped = [row for row in market["competitors"] if (row.get("website_audit") or {}).get("skip_reason")]
    for row in skipped:
        labels = [name for name, _count in row.get("top_weaknesses") or []]
        assert "online_booking_unavailable" not in labels
        assert "published_opening_hours_unavailable" not in labels


def test_agency_prospecting_does_not_call_website_gaps_reviews():
    market = prepare_market(
        {
            "location": "San Jose, CA",
            "radius_miles": 15,
            "industry": "any",
            "dataset_path": str(SNAPSHOT),
        }
    )
    result = execute_skill(
        "agency-prospecting",
        {"location": "San Jose, CA", "prepared_market": market, "dataset_path": str(SNAPSHOT)},
    )
    assert result["status"] == "ok"
    observations = " ".join(item.get("observation") or "" for item in result["result"]["prospects"])
    assert "sampled reviews mention" not in observations
    assert "not review complaints" in observations or "service-availability" in observations or "observation" in observations.lower()


def test_real_public_evidence_ids_validate():
    market = prepare_market(
        {
            "location": "San Jose, CA",
            "radius_miles": 15,
            "dataset_path": str(SNAPSHOT),
        }
    )
    demand = execute_skill(
        "consumer-demand-analysis",
        {"location": "San Jose, CA", "prepared_market": market, "dataset_path": str(SNAPSHOT)},
    )
    validation = execute_skill(
        "evidence-validation",
        {
            "location": "San Jose, CA",
            "prepared_market": market,
            "dataset_path": str(SNAPSHOT),
            "prior_outputs": {"consumer-demand-analysis": demand},
        },
    )
    assert validation["status"] == "ok"
    assert validation["result"]["validated_count"] > 0


def test_radius_search_does_not_use_san_jose_citywide_population():
    market = prepare_market(
        {
            "location": "San Jose, CA",
            "radius_miles": 15,
            "industry": "any",
            "dataset_path": str(SNAPSHOT),
        }
    )
    overview = market["geographic_market_overview"]
    methodology = overview.get("population_methodology") or {}
    citywide = None
    from app.geo_live.snapshot import load_snapshot

    for row in load_snapshot()["markets"]:
        if row.get("city") == "San Jose":
            citywide = row.get("population")
    assert overview.get("geographic_scope", {}).get("scope_type") == "radius"
    assert methodology.get("methodology") != "acs_2020_2024_place"
    if overview.get("population") is not None and citywide is not None:
        assert overview["population"] != citywide
    for opp in market["opportunities"]:
        density = opp.get("provider_density") or {}
        assert density.get("population") != citywide or density.get("population") is None or methodology.get("methodology") == "centroid_in_radius_zcta_aggregation"


def test_missing_consumer_demand_withholds_commercial_ranking(tmp_path):
    market = prepare_market(
        {
            "location": "San Jose, CA",
            "radius_miles": 15,
            "industry": "any",
            "dataset_path": str(SNAPSHOT),
        }
    )
    assert market["ranking_eligibility"] == "ineligible_missing_consumer_demand"
    assert market["ranking_eligible"] is False
    assert market["insufficient_data_explanation"]
    assert market["evidence_backed_opportunity_ranking"]["status"] == "ineligible"
    assert market["evidence_backed_opportunity_ranking"]["items"] == []
    assert market["preliminary_opportunity_hypotheses"]
    assert all(item.get("ranked") is False for item in market["preliminary_opportunity_hypotheses"])
    assert all(opp.get("commercial_opportunity_score") is None for opp in market["opportunities"])
    assert all(opp.get("ranking_eligibility") == "ineligible_missing_consumer_demand" for opp in market["opportunities"])
    store = ResearchStore(tmp_path / "rank.sqlite")
    job = ResearchOrchestrator(store).submit(
        {
            "location": "San Jose, CA",
            "radius_miles": 15,
            "industry": "any",
            "dataset_path": str(SNAPSHOT),
            "allow_synthetic": False,
        }
    )
    report = job["result"]["report"]
    assert report["ranking_eligibility"] == "ineligible_missing_consumer_demand"
    assert report["geographic_market_overview"]
    assert report["preliminary_opportunity_hypotheses"]
    assert report["consumer_demand_analysis"]["status"] == "unavailable"
    assert report["evidence_backed_opportunity_ranking"]["status"] == "ineligible"
    md = render_research_report(job["result"], fmt="md")
    assert "Preliminary opportunity hypotheses" in md
    assert "Evidence-backed opportunity ranking" in md
    assert "ineligible" in md


def test_website_observation_states_do_not_confirm_missing_capabilities():
    prohibited = classify_website_observation(
        {"reachable": False, "skip_reason": "robots_disallowed", "robots": {"allowed": False, "fetched": True}}
    )
    unreachable = classify_website_observation({"reachable": False, "skip_reason": "http_403"})
    missing = classify_website_observation(
        {
            "reachable": True,
            "online_booking": {"status": "unavailable"},
            "opening_hours": {"status": "unavailable"},
            "service_keywords": {"status": "unavailable"},
        }
    )
    published = classify_website_observation(
        {
            "reachable": True,
            "online_booking": {"status": "published", "links": ["https://cafe.example.test/book"]},
            "opening_hours": {"status": "published", "weekend_mentioned": True},
            "service_keywords": {"status": "published"},
        }
    )
    assert prohibited["observation_state"] == "automated_access_prohibited"
    assert unreachable["observation_state"] == "website_unreachable"
    assert missing["observation_state"] == "information_not_observed"
    assert missing["booking_observation"] == "information_not_observed"
    assert published["booking_observation"] == "confirmed_service_availability"
    assert published["hours_observation"] == "published_information_detected"
    market = prepare_market(
        {
            "location": "San Jose, CA",
            "radius_miles": 15,
            "dataset_path": str(SNAPSHOT),
        }
    )
    for row in market["competitors"]:
        assert row.get("confirmed_weakness") is False
        labels = [name for name, _count in row.get("top_weaknesses") or []]
        assert "online_booking_unavailable" not in labels
        assert "published_opening_hours_unavailable" not in labels
        assert row.get("observation_state") in {
            "confirmed_service_availability",
            "published_information_detected",
            "information_not_observed",
            "website_unreachable",
            "automated_access_prohibited",
            "service_explicitly_unavailable",
        }


def test_data_coverage_counts_are_distinct_and_populated():
    market = prepare_market(
        {
            "location": "San Jose, CA",
            "radius_miles": 15,
            "dataset_path": str(SNAPSHOT),
        }
    )
    coverage = market["data_coverage"]
    keys = [
        "total_source_records_scanned",
        "aggregate_statistics_count",
        "retained_evidence_records",
        "geographically_matched_evidence",
        "commercially_eligible_evidence",
    ]
    values = [coverage[key] for key in keys]
    assert all(isinstance(value, int) and value > 0 for value in values)
    assert coverage["total_source_records_scanned"] > coverage["retained_evidence_records"]
    assert coverage["retained_evidence_records"] >= coverage["geographically_matched_evidence"]
    assert coverage["geographically_matched_evidence"] >= coverage["commercially_eligible_evidence"]
    assert len(set(values)) >= 3


def test_social_host_check_does_not_match_unrelated_domains():
    result = extract_booking_links(
        "https://ship.example.test/",
        [("https://www.fedex.com/book-appointment", "Book appointment")],
        "Schedule a pickup.",
    )
    assert result["status"] == "published"
    assert any("fedex.com" in link for link in result["links"])


def test_robots_http_error_is_unreachable_not_prohibited():
    state = classify_website_observation(
        {
            "reachable": False,
            "skip_reason": "robots_fetch_failed",
            "robots": {"allowed": False, "fetched": True, "status": 403},
        }
    )
    assert state["observation_state"] == "website_unreachable"


def test_market_discovery_keeps_demo_opportunity_scores():
    from app.engine.dataset import default_dataset_path

    result = execute_skill(
        "market-discovery",
        {
            "location": "San Jose, CA",
            "radius_miles": 15,
            "industry": "any",
            "dataset_path": str(default_dataset_path()),
            "allow_synthetic": True,
        },
    )
    assert result["status"] == "ok"
    scores = [item.get("opportunity_score") for item in result["result"]["candidate_industries"]]
    assert scores and all(score is not None for score in scores)


def test_withheld_ranking_is_not_restored_in_report(tmp_path):
    store = ResearchStore(tmp_path / "withheld.sqlite")
    job = ResearchOrchestrator(store).submit(
        {
            "location": "San Jose, CA",
            "radius_miles": 15,
            "dataset_path": str(SNAPSHOT),
        }
    )
    report = job["result"]["report"]
    assert report["sections"]["ranked_opportunities"]["items"] == []
    assert report["sections"]["supply_demand_analysis"]["items"] == []
    md = render_research_report(job["result"], fmt="md")
    assert "negative share" not in md or "observation" in md


def test_snapshot_api_aggregate_count_matches_research(client: TestClient):
    user = register(client, "coverage@example.com", "Coverage Org")
    headers = auth_header(user["access_token"])
    api = client.get("/api/demand/real-public/san-jose", headers=headers).json()
    market = prepare_market(
        {"location": "San Jose, CA", "radius_miles": 15, "dataset_path": str(SNAPSHOT)}
    )
    assert api["aggregate_statistics_count"] == market["data_coverage"]["aggregate_statistics_count"]
    assert api["total_source_records_scanned"] == market["data_coverage"]["total_source_records_scanned"]


def _mutated_snapshot(tmp_path, mutator):
    snapshot = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    mutator(snapshot)
    path = tmp_path / "san_jose_real_demand.json"
    path.write_text(json.dumps(snapshot), encoding="utf-8")
    return path


def test_radius_search_excludes_website_audits_missing_coordinates(tmp_path):
    missing_id = {"value": None}

    def mutate(snapshot):
        audit = snapshot["website_audits"][0]
        missing_id["value"] = audit["id"]
        audit["lat"] = None
        audit["lng"] = None
        audit.pop("latitude", None)
        audit.pop("longitude", None)

    path = _mutated_snapshot(tmp_path, mutate)
    market = prepare_market(
        {"location": "San Jose, CA", "radius_miles": 15, "industry": "any", "dataset_path": str(path)}
    )
    evidence_ids = {row.get("id") for row in (market.get("real_demand") or {}).get("evidence") or []}
    competitor_ids = {row.get("id") for row in market.get("competitors") or []}
    assert missing_id["value"] not in evidence_ids
    assert missing_id["value"] not in competitor_ids
    assert market["geo_exclusions"]["website_missing_coordinates"] >= 1
    assert market["geo_exclusions"]["missing_coordinates"] >= 1
    baseline = prepare_market(
        {"location": "San Jose, CA", "radius_miles": 15, "industry": "any", "dataset_path": str(SNAPSHOT)}
    )
    assert market["data_coverage"]["geographically_matched_evidence"] == (
        baseline["data_coverage"]["geographically_matched_evidence"] - 1
    )


def test_radius_search_excludes_website_audits_missing_only_longitude(tmp_path):
    missing_id = {"value": None}

    def mutate(snapshot):
        audit = snapshot["website_audits"][1]
        missing_id["value"] = audit["id"]
        audit["lng"] = None
        audit["longitude"] = None

    path = _mutated_snapshot(tmp_path, mutate)
    market = prepare_market(
        {"location": "San Jose, CA", "radius_miles": 15, "dataset_path": str(path)}
    )
    evidence_ids = {row.get("id") for row in (market.get("real_demand") or {}).get("evidence") or []}
    assert missing_id["value"] not in evidence_ids
    assert market["geo_exclusions"]["website_missing_coordinates"] >= 1


def test_commercial_eligibility_is_enforced_before_evidence_and_reports(tmp_path):
    blocked = {"civic": None, "audit": None}

    def mutate(snapshot):
        civic = snapshot["civic_311"]["sample_records"][0]
        audit = snapshot["website_audits"][0]
        blocked["civic"] = civic["id"]
        blocked["audit"] = audit["id"]
        civic["commercial_rights"] = False
        audit["commercial_rights"] = False

    path = _mutated_snapshot(tmp_path, mutate)
    market = prepare_market(
        {"location": "San Jose, CA", "radius_miles": 15, "industry": "any", "dataset_path": str(path)}
    )
    evidence_ids = {row.get("id") for row in (market.get("real_demand") or {}).get("evidence") or []}
    competitor_ids = {row.get("id") for row in market.get("competitors") or []}
    assert blocked["civic"] not in evidence_ids
    assert blocked["audit"] not in evidence_ids
    assert blocked["audit"] not in competitor_ids
    assert market["excluded_missing_commercial_rights"] >= 2
    assert market["data_coverage"]["commercially_eligible_evidence"] == len(evidence_ids)
    store = ResearchStore(tmp_path / "rights.sqlite")
    job = ResearchOrchestrator(store).submit(
        {
            "location": "San Jose, CA",
            "radius_miles": 15,
            "industry": "any",
            "dataset_path": str(path),
        }
    )
    report_blob = json.dumps(job["result"]["report"])
    assert blocked["civic"] not in report_blob
    assert blocked["audit"] not in report_blob
    assert (job["result"]["market"].get("excluded_missing_commercial_rights") or 0) >= 2
