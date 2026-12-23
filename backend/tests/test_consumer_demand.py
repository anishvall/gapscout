import csv
import io
import json
from datetime import datetime, timezone

from fastapi.testclient import TestClient
from openpyxl import Workbook

from app.demand.classify import CONSUMER_TIER_DEFS, classify_consumer_record
from app.demand.connectors import ingest_authorized_export, rights_declaration_valid
from app.demand.geo_filter import filter_consumer_records
from app.demand.mapping import suggest_mapping
from app.demand.privacy import redact_record
from app.demand.snapshot import real_demand_snapshot_path
from app.engine.market import prepare_market
from tests.conftest import auth_header, register

SNAPSHOT = real_demand_snapshot_path()


def _declaration(**overrides):
    payload = {
        "rights_holder_attestation": True,
        "commercial_processing_permitted": True,
        "ai_analysis_permitted": True,
        "legal_basis": "Merchant-owned customer feedback export",
        "declarant_name": "Test Declarant",
        "declarant_organization": "Test Org",
        "declared_at": datetime.now(timezone.utc).isoformat(),
    }
    payload.update(overrides)
    return payload


def _csv_bytes(rows: list[dict]) -> bytes:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8")


def test_column_mapping_suggests_canonical_fields():
    mapping = suggest_mapping(["Review Text", "starRating", "createTime", "zip", "lat", "lng", "business"])
    assert mapping["text"] == "Review Text"
    assert mapping["rating"] == "starRating"
    assert mapping["postal_code"] == "zip"
    assert mapping["latitude"] == "lat"


def test_csv_json_xlsx_ingest_and_dedup():
    declaration = _declaration()
    csv_raw = _csv_bytes(
        [
            {
                "review_text": "Waited too long and still could not find weekend hours",
                "rating": 2,
                "city": "San Jose",
                "lat": 37.33,
                "lng": -121.89,
                "external_id": "r1",
            },
            {
                "review_text": "Waited too long and still could not find weekend hours",
                "rating": 2,
                "city": "San Jose",
                "lat": 37.33,
                "lng": -121.89,
                "external_id": "r1",
            },
        ]
    )
    csv_result = ingest_authorized_export(csv_raw, "square.csv", rights_declaration=declaration)
    assert csv_result["accepted_count"] == 1
    assert csv_result["duplicate_count"] == 1

    json_raw = json.dumps(
        {
            "reviews": [
                {
                    "reviewId": "g1",
                    "starRating": "TWO",
                    "comment": "I wish they offered evening appointments",
                    "createTime": "2026-01-02T00:00:00Z",
                    "reviewer": {"displayName": "Pat Lee"},
                }
            ]
        }
    ).encode("utf-8")
    gbp = ingest_authorized_export(json_raw, "reviews.json", rights_declaration=declaration)
    assert gbp["connector"] == "google_business_profile_takeout"
    assert gbp["accepted_records"][0]["reviewer_name"] == "[redacted-identifier]"

    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["body", "rating", "city", "latitude", "longitude"])
    sheet.append(["Need a quote for brake repair", 3, "San Jose", 37.33, -121.89])
    buf = io.BytesIO()
    workbook.save(buf)
    xlsx = ingest_authorized_export(buf.getvalue(), "shopify.xlsx", rights_declaration=declaration)
    assert xlsx["accepted_count"] == 1


def test_pii_redaction_and_rights_gate():
    record, counts = redact_record(
        {
            "text": "Email me at owner@example.com or 408-555-1212 at 12 Main Street",
            "reviewer_name": "Alex",
        }
    )
    assert "owner@example.com" not in record["text"]
    assert counts["emails"] == 1
    assert counts["phones"] == 1
    assert counts["street_addresses"] == 1
    assert record["reviewer_name"] == "[redacted-identifier]"
    assert rights_declaration_valid(_declaration()) is True
    blocked = ingest_authorized_export(
        _csv_bytes([{"text": "Terrible rude service", "city": "San Jose", "lat": 37.3, "lng": -121.9}]),
        "generic.csv",
        rights_declaration=_declaration(commercial_processing_permitted=False),
    )
    assert blocked["accepted_records"][0]["commercially_eligible"] is False


def test_radius_filter_excludes_missing_coordinates():
    rows = [
        {"id": "a", "city": "San Jose", "lat": 37.3382, "lng": -121.8863, "text": "ok"},
        {"id": "b", "city": "San Jose", "text": "missing coords"},
    ]
    result = filter_consumer_records(rows, city="San Jose", lat=37.3382, lng=-121.8863, radius_miles=15)
    assert [row["id"] for row in result["records"]] == ["a"]
    assert result["excluded"]["missing_coordinates"] == 1


def test_eight_tier_classification_covers_all_tiers():
    samples = {
        "general_dissatisfaction": {"text": "Terrible rude service", "rating": 1},
        "explicit_unmet_needs": {"text": "I could not find a late night pharmacy"},
        "active_recommendation_requests": {"text": "Can anyone recommend a reliable plumber?"},
        "purchasing_intent": {"text": "I plan to hire a cleaner next week"},
        "stated_willingness_to_pay": {"text": "I would pay $80 for same-day repair", "wtp_amount_usd": 80},
        "quote_requests": {"text": "Please send a quote for the roof", "quote_requested": True},
        "verified_purchases": {
            "text": "Service completed",
            "verified_transaction": {
                "verified": True,
                "provenance_source": "square_pos",
                "transaction_id": "sq-txn-1",
                "processor_reference": "sq-pay-1",
                "amount": 42.5,
                "currency": "USD",
                "timestamp": "2026-01-02T00:00:00+00:00",
            },
        },
        "repeat_purchasing_behavior": {
            "text": "Came back again",
            "verified_transaction": {
                "verified": True,
                "provenance_source": "square_pos",
                "transaction_id": "sq-txn-2",
                "processor_reference": "sq-pay-2",
                "amount": 18.0,
                "currency": "USD",
                "timestamp": "2026-02-02T00:00:00+00:00",
                "repeat_count": 3,
            },
        },
    }
    for _tier, key, _scoring, _label in CONSUMER_TIER_DEFS:
        result = classify_consumer_record({**samples[key], "evidence_class": "authorized_customer_review", "data_origin": "authorized_import"})
        matched = {item["key"]: item["matched"] for item in result["tiers"]}
        assert matched[key] is True, key
        assert result["classified"] is True
    civic = classify_consumer_record({"text": "pothole", "evidence_class": "civic_service_request", "data_origin": "real_public"})
    assert civic["classified"] is False


def _eligible_feedback(n: int = 8) -> list[dict]:
    rows = []
    phrases = [
        "Terrible wait and rude staff",
        "I could not find weekend appointments",
        "Can anyone recommend a mobile mechanic?",
        "I plan to book a detail this month",
        "I would pay $120 for same-day service",
        "Need a quote for the repair",
        "Still looking for evening hours",
        "Wish someone offered pickup",
    ]
    for idx in range(n):
        rows.append(
            {
                "id": f"fb-{idx}",
                "text": phrases[idx % len(phrases)],
                "city": "San Jose",
                "lat": 37.3382,
                "lng": -121.8863,
                "industry": "automotive_repair",
                "data_origin": "authorized_import",
                "commercial_rights": True,
                "evidence_class": "authorized_customer_review",
                "is_synthetic": False,
            }
        )
    return rows


def test_consumer_feedback_unlocks_ranking_and_civic_does_not():
    withheld = prepare_market({"location": "San Jose, CA", "radius_miles": 15, "dataset_path": str(SNAPSHOT)})
    assert withheld["ranking_eligible"] is False
    civic_only = prepare_market(
        {
            "location": "San Jose, CA",
            "radius_miles": 15,
            "dataset_path": str(SNAPSHOT),
            "consumer_feedback": [
                {
                    "id": "civic-1",
                    "text": "Pothole on Main",
                    "evidence_class": "civic_service_request",
                    "data_origin": "real_public",
                    "commercial_rights": True,
                    "lat": 37.33,
                    "lng": -121.89,
                    "city": "San Jose",
                }
            ],
        }
    )
    assert civic_only["ranking_eligible"] is False
    unlocked = prepare_market(
        {
            "location": "San Jose, CA",
            "radius_miles": 15,
            "dataset_path": str(SNAPSHOT),
            "consumer_feedback": _eligible_feedback(),
        }
    )
    assert unlocked["ranking_eligible"] is True
    assert unlocked["sample_size"] == 8
    assert unlocked["evidence_backed_opportunity_ranking"]["status"] == "eligible"
    assert unlocked["synthetic_records"] == 0
    auto = next(row for row in unlocked["opportunities"] if row["industry"] == "automotive_repair")
    coffee = next(row for row in unlocked["opportunities"] if row["industry"] == "coffee_shops")
    assert auto["ranking_eligible"] is True
    assert coffee["ranking_eligible"] is False
    assert unlocked["evidence_quality"]["calibration_status"] == "uncalibrated_until_validated_against_real_outcomes"
    assert unlocked["evidence_sufficiency"]["level"] in {"directional", "strong_evidence"}


def test_upload_survey_and_public_response_api(client: TestClient):
    user = register(client, "feedback@example.com", "Feedback Org")
    headers = auth_header(user["access_token"])
    csv_raw = _csv_bytes(
        [
            {
                "text": "Terrible service, call me at 408-555-0199",
                "city": "San Jose",
                "lat": 37.3382,
                "lng": -121.8863,
                "external_id": "u1",
            }
        ]
    )
    inspect = client.post(
        "/api/consumer/uploads/inspect",
        headers=headers,
        files={"file": ("feedback.csv", csv_raw, "text/csv")},
    )
    assert inspect.status_code == 200
    assert inspect.json()["suggested_mapping"]["text"] == "text"
    upload = client.post(
        "/api/consumer/uploads",
        headers=headers,
        files={"file": ("feedback.csv", csv_raw, "text/csv")},
        data={
            "rights_declaration": json.dumps(_declaration()),
            "redact_pii": "true",
            "city": "San Jose",
            "lat": "37.3382",
            "lng": "-121.8863",
            "radius_miles": "15",
        },
    )
    assert upload.status_code == 200, upload.text
    body = upload.json()
    assert body["accepted_count"] == 1
    assert body["privacy_redaction_counts"]["phones"] >= 1
    survey = client.post(
        "/api/consumer/surveys",
        headers=headers,
        json={"title": "Auto repair needs", "industry": "auto_repair", "city": "San Jose", "lat": 37.3382, "lng": -121.8863},
    )
    assert survey.status_code == 200
    survey_id = survey.json()["id"]
    public = client.get(f"/api/public/surveys/{survey_id}")
    assert public.status_code == 200
    assert public.json()["automated_outreach"] is False
    submitted = client.post(
        f"/api/public/surveys/{survey_id}/responses",
        json={
            "answers": {"unmet_need": "I could not find evening appointments"},
            "consent_to_analyze": True,
            "commercial_rights": True,
            "city": "San Jose",
            "lat": 37.3382,
            "lng": -121.8863,
        },
    )
    assert submitted.status_code == 200, submitted.text
    assert submitted.json()["commercially_eligible"] is True
    listed = client.get("/api/consumer/feedback", headers=headers)
    assert listed.json()["total"] >= 2


def _blob(value) -> str:
    return json.dumps(value)


def test_industry_isolation_and_dissatisfaction_alone_do_not_unlock_other_industries():
    coffee_only = []
    for idx in range(8):
        coffee_only.append(
            {
                "id": f"coffee-{idx}",
                "text": "I could not find evening coffee and I would pay $6 for a late latte",
                "city": "San Jose",
                "lat": 37.3382,
                "lng": -121.8863,
                "industry": "coffee_shops",
                "data_origin": "authorized_import",
                "commercial_rights": True,
                "evidence_class": "authorized_customer_review",
            }
        )
    mixed = coffee_only + [
        {
            "id": "unknown-1",
            "text": "I could not find weekend appointments",
            "city": "San Jose",
            "lat": 37.3382,
            "lng": -121.8863,
                "industry": "zzzxxyy",
            "data_origin": "authorized_import",
            "commercial_rights": True,
            "evidence_class": "authorized_customer_review",
        },
        {
            "id": "blank-1",
            "text": "Need a quote for the repair",
            "city": "San Jose",
            "lat": 37.3382,
            "lng": -121.8863,
            "data_origin": "authorized_import",
            "commercial_rights": True,
            "evidence_class": "authorized_customer_review",
        },
    ]
    market = prepare_market(
        {
            "location": "San Jose, CA",
            "radius_miles": 15,
            "dataset_path": str(SNAPSHOT),
            "consumer_feedback": mixed,
        }
    )
    coffee = next(row for row in market["opportunities"] if row["industry"] == "coffee_shops")
    auto = next(row for row in market["opportunities"] if row["industry"] == "automotive_repair")
    assert coffee["ranking_eligible"] is True
    assert auto["ranking_eligible"] is False
    assert market["consumer_demand_analysis"]["excluded_unrecognized_industry"] >= 1
    assert market["consumer_demand_analysis"]["excluded_uncategorized_industry"] >= 1
    ranked_ids = {item["industry"] for item in market["evidence_backed_opportunity_ranking"]["items"]}
    assert "coffee_shops" in ranked_ids
    assert "automotive_repair" not in ranked_ids

    unhappy = [
        {
            "id": f"sad-{idx}",
            "text": "Terrible rude service",
            "rating": 1,
            "city": "San Jose",
            "lat": 37.3382,
            "lng": -121.8863,
            "industry": "automotive_repair",
            "data_origin": "authorized_import",
            "commercial_rights": True,
            "evidence_class": "authorized_customer_review",
        }
        for idx in range(8)
    ]
    withheld = prepare_market(
        {
            "location": "San Jose, CA",
            "radius_miles": 15,
            "dataset_path": str(SNAPSHOT),
            "consumer_feedback": unhappy,
        }
    )
    auto_unhappy = next(row for row in withheld["opportunities"] if row["industry"] == "automotive_repair")
    assert auto_unhappy["evidence_quality"]["general_dissatisfaction_count"] == 8
    assert auto_unhappy["evidence_quality"]["qualifying_demand_signal_count"] == 0
    assert auto_unhappy["ranking_eligible"] is False
    assert withheld["ranking_eligible"] is False


def test_self_reported_purchases_are_never_verified():
    from app.demand.classify import classify_consumer_record
    from app.demand.transactions import trusted_transaction_record

    survey = classify_consumer_record(
        {
            "text": "I bought this twice",
            "evidence_class": "first_party_survey",
            "data_origin": "authorized_import",
            "verified_purchase": True,
            "transaction_id": "manual-1",
            "external_id": "row-1",
        }
    )
    assert survey["verified_purchase"] is False
    assert survey["self_reported_purchase"] is True
    upload = {
        "text": "Service completed",
        "evidence_class": "authorized_customer_review",
        "verified_purchase": "false",
        "external_id": "review-99",
        "transaction_id": "review-99",
    }
    assert trusted_transaction_record(upload) is None
    classified = classify_consumer_record(upload)
    assert classified["verified_purchase"] is False
    trusted = {
        "evidence_class": "authorized_customer_review",
        "external_id": "review-99",
        "verified_transaction": {
            "verified": True,
            "provenance_source": "square_pos",
            "transaction_id": "sq-100",
            "processor_reference": "sq-pay-100",
            "amount": 25,
            "currency": "USD",
            "timestamp": "2026-03-01T12:00:00+00:00",
        },
    }
    assert trusted_transaction_record(trusted) is not None
    assert classify_consumer_record({**trusted, "text": "Paid invoice"})["verified_purchase"] is True


def test_graduated_sufficiency_levels_and_quality_metrics():
    from app.demand.sufficiency import sufficiency_block

    def rows(n, text, industry="automotive_repair", source="square_feedback_csv", zip_code="95112"):
        return [
            {
                "id": f"{industry}-{source}-{idx}",
                "content_hash": f"{industry}-{source}-{idx}",
                "text": text,
                "industry": industry,
                "source": source,
                "postal_code": zip_code,
                "city": "San Jose",
                "consumer_classification": {"labels": ["explicit_unmet_needs"] if "could not find" in text else ["general_dissatisfaction"]},
            }
            for idx in range(n)
        ]

    assert sufficiency_block(rows(2, "I could not find a shop"))["level"] == "insufficient_evidence"
    assert sufficiency_block(rows(3, "I could not find a shop"))["level"] == "exploratory"
    directional = sufficiency_block(rows(8, "I could not find a shop"))
    assert directional["level"] == "directional"
    assert directional["calibration_status"] == "uncalibrated_until_validated_against_real_outcomes"
    assert directional["sample_size"] == 8
    assert directional["unique_evidence_count"] == 8
    strong_rows = rows(10, "I could not find a shop", source="square_feedback_csv", zip_code="95112") + rows(
        10, "I could not find a shop", source="toast_guest_feedback", zip_code="95113"
    )
    strong = sufficiency_block(strong_rows)
    assert strong["level"] == "strong_evidence"
    assert strong["source_diversity"]["distinct_source_count"] == 2
    assert strong["geographic_coverage"]["distinct_geo_units"] == 2


def test_recursive_redaction_removes_pii_from_duplicates_and_nested_answers(client: TestClient):
    from app.demand.privacy import redact_record

    record, _counts = redact_record(
        {
            "text": "Email owner@example.com or 408-555-1212 at 12 Main Street",
            "review_text": "Email owner@example.com or 408-555-1212 at 12 Main Street",
            "reviewer_name": "Alex Rivera",
            "answers": {"note": "Call 408-555-0199", "nested": [{"comment": "Write me at pat@example.com"}]},
            "raw": {"email": "owner@example.com", "body": "Meet at 44 Oak Avenue"},
        }
    )
    blob = _blob(record)
    for secret in ("owner@example.com", "408-555-1212", "12 Main Street", "Alex Rivera", "408-555-0199", "pat@example.com", "44 Oak Avenue"):
        assert secret not in blob
    assert record["text"] == record["review_text"]

    user = register(client, "privacy@example.com", "Privacy Org")
    headers = auth_header(user["access_token"])
    csv_raw = _csv_bytes(
        [
            {
                "text": "Terrible, email leak@example.com",
                "review_text": "Terrible, email leak@example.com",
                "city": "San Jose",
                "lat": 37.3382,
                "lng": -121.8863,
                "external_id": "p1",
                "reviewer_name": "Jamie Lee",
            }
        ]
    )
    upload = client.post(
        "/api/consumer/uploads",
        headers=headers,
        files={"file": ("feedback.csv", csv_raw, "text/csv")},
        data={"rights_declaration": json.dumps(_declaration()), "redact_pii": "true"},
    )
    assert upload.status_code == 200, upload.text
    uploaded = _blob(upload.json())
    assert "leak@example.com" not in uploaded
    assert "Jamie Lee" not in uploaded

    survey = client.post(
        "/api/consumer/surveys",
        headers=headers,
        json={"title": "Privacy survey", "industry": "automotive_repair", "city": "San Jose"},
    ).json()
    submitted = client.post(
        f"/api/public/surveys/{survey['id']}/responses",
        json={
            "answers": {"unmet_need": "Call me at 408-555-0101 or nia@example.com"},
            "text": "Call me at 408-555-0101 or nia@example.com",
            "consent_to_analyze": True,
            "commercial_rights": True,
            "city": "San Jose",
        },
    )
    assert submitted.status_code == 200
    # Stored payloads are checked through the authenticated feedback listing.
    listed = client.get("/api/consumer/feedback", headers=headers).json()
    stored_blob = _blob(listed)
    assert "leak@example.com" not in stored_blob
    assert "nia@example.com" not in stored_blob
    assert "408-555-0101" not in stored_blob
    assert "Jamie Lee" not in stored_blob

    job = client.post(
        "/api/research/jobs",
        headers=headers,
        json={"location": "San Jose, CA", "radius": 15, "industry": "any", "allow_synthetic": False},
    )
    assert job.status_code == 200, job.text
    created = job.json()
    listed_jobs = client.get("/api/research/jobs", headers=headers).json()
    detail = client.get(f"/api/research/jobs/{created['id']}", headers=headers).json()
    for payload in (created, listed_jobs, {k: detail[k] for k in detail if k != "report"}):
        blob = _blob(payload)
        assert "consumer_feedback" not in blob
        assert "leak@example.com" not in blob
        assert "nia@example.com" not in blob
        assert "408-555-0101" not in blob
    assert "consumer_feedback" not in (created.get("request") or {})
    assert set((created.get("request") or {}).keys()) <= {
        "location",
        "radius_miles",
        "radius",
        "industry",
        "budget",
        "opportunities",
        "allow_synthetic",
        "allow_unknown",
        "allow_unverified_public",
        "provider",
        "output",
    }
