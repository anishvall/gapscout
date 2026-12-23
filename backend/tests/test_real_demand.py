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
from app.demand.website_audit import extract_booking_links, extract_opening_hours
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
    assert "not review complaints" in observations or "service-availability" in observations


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
