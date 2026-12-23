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
        "verified_purchases": {"text": "Service completed", "verified_purchase": True, "transaction_id": "txn-1"},
        "repeat_purchasing_behavior": {"text": "Came back again", "repeat_customer": True, "repeat_count": 3},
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
