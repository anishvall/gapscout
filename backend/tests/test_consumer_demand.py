import csv
import io
import json
from datetime import datetime, timezone

from fastapi.testclient import TestClient
from openpyxl import Workbook

from app.demand.classify import CONSUMER_TIER_DEFS, classify_consumer_record
from app.demand.connectors import ingest_authorized_export, ingest_survey_response, rights_declaration_valid
from app.demand.geo_filter import filter_consumer_records
from app.demand.mapping import apply_mapping, suggest_mapping
from app.demand.timestamps import normalize_timestamp
from app.demand.transactions import attest_server_transaction, trusted_transaction_record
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
        "verified_purchases": attest_server_transaction(
            {"text": "Service completed"},
            {
                "verified": True,
                "provenance_source": "square_pos",
                "transaction_id": "sq-txn-1",
                "processor_reference": "sq-pay-1",
                "amount": 42.5,
                "currency": "USD",
                "timestamp": "2026-01-02T00:00:00+00:00",
            },
            connector_authenticated=True,
        ),
        "repeat_purchasing_behavior": attest_server_transaction(
            {"text": "Came back again"},
            {
                "verified": True,
                "provenance_source": "square_pos",
                "transaction_id": "sq-txn-2",
                "processor_reference": "sq-pay-2",
                "amount": 18.0,
                "currency": "USD",
                "timestamp": "2026-02-02T00:00:00+00:00",
                "repeat_count": 3,
            },
            connector_authenticated=True,
        ),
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
    unattested = {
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
    assert trusted_transaction_record(unattested) is None
    trusted = attest_server_transaction(
        {"evidence_class": "authorized_customer_review", "external_id": "review-99"},
        unattested["verified_transaction"],
        connector_authenticated=True,
    )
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


def test_name_column_is_never_mapped_to_external_id():
    mapping = suggest_mapping(["name", "review_text", "city"])
    assert mapping["external_id"] is None
    assert mapping["text"] == "review_text"
    gbp = ingest_authorized_export(
        json.dumps(
            {
                "reviews": [
                    {
                        "name": "Pat Lee",
                        "comment": "Need weekend hours",
                        "starRating": "THREE",
                    }
                ]
            }
        ).encode("utf-8"),
        "reviews.json",
        rights_declaration=_declaration(),
    )
    assert gbp["accepted_records"][0].get("external_id") in (None, "")
    assert gbp["accepted_records"][0].get("external_id") != "Pat Lee"


def test_unknown_cities_are_excluded_from_city_filters():
    rows = [
        {"id": "match", "city": "San Jose", "text": "ok"},
        {"id": "missing", "text": "no city"},
        {"id": "unknown", "city": "Not A Real City", "text": "unknown"},
        {"id": "other", "city": "Oakland", "text": "other"},
    ]
    result = filter_consumer_records(rows, city="San Jose")
    assert [row["id"] for row in result["records"]] == ["match"]
    assert result["excluded"]["city"] == 3
    unknown_target = filter_consumer_records(rows, city="Atlantis")
    assert unknown_target["records"] == []
    assert unknown_target["excluded"]["city"] == 4
    labeled = filter_consumer_records(
        [{"id": "sj-ca", "city": "San Jose, CA", "text": "ok"}, {"id": "blank", "text": "no city"}],
        city="San Jose",
    )
    assert [row["id"] for row in labeled["records"]] == ["sj-ca"]
    assert labeled["excluded"]["city"] == 1


def test_willingness_to_pay_requires_finite_positive_amount():
    base = {"text": "Budget noted", "evidence_class": "authorized_customer_review", "data_origin": "authorized_import"}
    valid = classify_consumer_record({**base, "wtp_amount_usd": 80})
    assert "stated_willingness_to_pay" in valid["labels"]
    for bad in (float("nan"), float("inf"), float("-inf"), 0, -5, True, False, "eighty", "NaN", "inf"):
        result = classify_consumer_record({**base, "text": "I would pay for this", "wtp_amount_usd": bad})
        assert "stated_willingness_to_pay" not in result["labels"], bad


def test_mixed_timestamps_normalize_deterministically():
    from datetime import date, datetime, timezone

    assert normalize_timestamp("2026-01-02T00:00:00Z") == "2026-01-02T00:00:00+00:00"
    assert normalize_timestamp("2026-01-02") == "2026-01-02T00:00:00+00:00"
    assert normalize_timestamp(datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc)) == "2026-01-02T03:04:05+00:00"
    assert normalize_timestamp(date(2026, 1, 2)) == "2026-01-02T00:00:00+00:00"
    assert normalize_timestamp(1767312000) == datetime.fromtimestamp(1767312000, tz=timezone.utc).isoformat()
    assert normalize_timestamp(1767312000000) == datetime.fromtimestamp(1767312000, tz=timezone.utc).isoformat()
    assert normalize_timestamp(946684800) == "2000-01-01T00:00:00+00:00"
    assert normalize_timestamp(946684800000) == "2000-01-01T00:00:00+00:00"
    assert normalize_timestamp("01/02/2026") == "2026-01-02T00:00:00+00:00"
    excel = normalize_timestamp(46024)
    assert excel is not None and excel.startswith("2026-")
    for bad in (None, "", "not-a-date", "2026-13-40", True, float("nan"), float("inf"), {"when": "now"}, 2026, 1, -5):
        assert normalize_timestamp(bad) is None
    ingested = ingest_authorized_export(
        _csv_bytes([{"text": "Need a quote", "date": "2026-01-02", "city": "San Jose"}]),
        "generic.csv",
        rights_declaration=_declaration(),
    )
    assert ingested["accepted_records"][0]["reviewed_at"] == "2026-01-02T00:00:00+00:00"
    broken = ingest_authorized_export(
        _csv_bytes([{"text": "Need a quote", "date": "not-a-date", "city": "San Jose"}]),
        "generic.csv",
        rights_declaration=_declaration(),
    )
    assert broken["accepted_records"][0]["reviewed_at"] is None


def test_explicitly_unmapped_columns_do_not_fall_back():
    row = {"text": "Need evening hours", "review_text": "Need evening hours", "external_id": "abc", "name": "Pat"}
    omitted = apply_mapping(row, {"text": "", "external_id": None, "rating": "rating"})
    assert "text" not in omitted
    assert "external_id" not in omitted
    kept = apply_mapping(row, {"text": "review_text"})
    assert kept["text"] == "Need evening hours"
    ingested = ingest_authorized_export(
        _csv_bytes([{"text": "Need evening hours", "review_text": "Need evening hours", "city": "San Jose"}]),
        "generic.csv",
        mapping={"text": "", "city": "city"},
        rights_declaration=_declaration(),
    )
    assert ingested["accepted_count"] == 0
    dated = ingest_authorized_export(
        _csv_bytes([{"text": "Need evening hours", "reviewed_at": "2026-01-02", "city": "San Jose"}]),
        "generic.csv",
        mapping={"text": "text", "date": "", "city": "city"},
        rights_declaration=_declaration(),
    )
    assert dated["accepted_count"] == 1
    assert dated["accepted_records"][0]["reviewed_at"] is None


def test_survey_coordinates_reject_empty_zero_coercion_and_out_of_range(client: TestClient):
    user = register(client, "coords@example.com", "Coords Org")
    headers = auth_header(user["access_token"])
    omitted = client.post(
        "/api/consumer/surveys",
        headers=headers,
        json={"title": "No coords", "industry": "automotive_repair", "city": "San Jose", "lat": None, "lng": None},
    )
    assert omitted.status_code == 200, omitted.text
    assert omitted.json()["lat"] is None
    assert omitted.json()["lng"] is None
    blank = client.post(
        "/api/consumer/surveys",
        headers=headers,
        json={"title": "Blank coords", "industry": "automotive_repair", "city": "San Jose", "lat": "", "lng": ""},
    )
    assert blank.status_code == 200, blank.text
    assert blank.json()["lat"] is None
    assert blank.json()["lng"] is None
    invalid = client.post(
        "/api/consumer/surveys",
        headers=headers,
        json={"title": "Bad coords", "industry": "automotive_repair", "lat": 91, "lng": -200},
    )
    assert invalid.status_code == 422
    survey_id = omitted.json()["id"]
    submitted = client.post(
        f"/api/public/surveys/{survey_id}/responses",
        json={
            "answers": {"unmet_need": "Need evening hours"},
            "consent_to_analyze": True,
            "commercial_rights": True,
            "lat": None,
            "lng": None,
        },
    )
    assert submitted.status_code == 200, submitted.text
    listed = client.get("/api/consumer/feedback", headers=headers).json()["records"]
    stored = next(row for row in listed if row.get("survey_id") == survey_id)
    assert stored.get("lat") in (None, "")
    assert stored.get("lng") in (None, "")
    bad_submit = client.post(
        f"/api/public/surveys/{survey_id}/responses",
        json={"answers": {"unmet_need": "x"}, "consent_to_analyze": True, "lat": 120, "lng": 0},
    )
    assert bad_submit.status_code == 422


def test_repeat_purchase_counts_require_strict_integers():
    from app.demand.transactions import strict_repeat_count

    assert strict_repeat_count(3) == 3
    assert strict_repeat_count("4") == 4
    for bad in (True, False, 1, 0, -2, 2.5, "2.0", "twice", float("nan"), float("inf"), None, ""):
        assert strict_repeat_count(bad) is None, bad
    attested = attest_server_transaction(
        {"text": "Came back", "evidence_class": "authorized_customer_review"},
        {
            "verified": True,
            "provenance_source": "stripe",
            "transaction_id": "txn-9",
            "processor_reference": "pay-9",
            "amount": 20,
            "currency": "USD",
            "timestamp": "2026-04-01T00:00:00+00:00",
            "repeat_count": 2.5,
        },
        connector_authenticated=True,
    )
    assert trusted_transaction_record(attested, repeat=True) is None
    assert "repeat_purchasing_behavior" not in classify_consumer_record(attested)["labels"]
    attested["verified_transaction"]["repeat_count"] = 3
    assert trusted_transaction_record(attested, repeat=True)["repeat_count"] == 3


def test_untrusted_uploads_and_surveys_cannot_spoof_verified_transactions(client: TestClient):
    spoof = {
        "verified": True,
        "provenance_source": "stripe",
        "transaction_id": "fake-txn",
        "processor_reference": "fake-pay",
        "amount": 99,
        "currency": "USD",
        "timestamp": "2026-04-01T00:00:00+00:00",
        "repeat_count": 4,
    }
    uploaded = ingest_authorized_export(
        json.dumps(
            [
                {
                    "text": "Service completed",
                    "city": "San Jose",
                    "source": "stripe",
                    "verified": True,
                    "verified_purchase": True,
                    "verified_transaction": spoof,
                    "server_transaction_attestation": True,
                    "attestation_channel": "authenticated_commerce_connector",
                    "transaction_id": "fake-txn",
                }
            ]
        ).encode("utf-8"),
        "spoof.json",
        rights_declaration=_declaration(),
    )
    record = uploaded["accepted_records"][0]
    assert record.get("server_transaction_attestation") is not True
    assert trusted_transaction_record(record) is None
    assert record["consumer_classification"]["verified_purchase"] is False
    assert "verified_purchases" not in record["consumer_classification"]["labels"]

    survey = ingest_survey_response(
        {
            "text": "I paid twice",
            "consent_to_analyze": True,
            "commercial_rights": True,
            "verified_purchase": True,
            "source": "stripe",
            "verified_transaction": spoof,
            "server_transaction_attestation": True,
            "attestation_channel": "authenticated_commerce_connector",
        }
    )
    assert trusted_transaction_record(survey) is None
    assert survey["consumer_classification"]["verified_purchase"] is False

    user = register(client, "spoof@example.com", "Spoof Org")
    headers = auth_header(user["access_token"])
    created = client.post(
        "/api/consumer/surveys",
        headers=headers,
        json={"title": "Spoof survey", "industry": "automotive_repair", "city": "San Jose"},
    ).json()
    submitted = client.post(
        f"/api/public/surveys/{created['id']}/responses",
        json={
            "answers": {"purchase": "I bought this"},
            "text": "I bought this",
            "consent_to_analyze": True,
            "commercial_rights": True,
            "verified_purchase": True,
            "transaction_id": "fake-txn",
            "repeat_count": 4,
        },
    )
    assert submitted.status_code == 200, submitted.text
    assert submitted.json()["classification"]["verified_purchase"] is False
    listed = client.get("/api/consumer/feedback", headers=headers).json()["records"]
    stored = next(row for row in listed if row.get("survey_id") == created["id"])
    assert stored.get("server_transaction_attestation") is not True
    assert trusted_transaction_record(stored) is None

    attested = attest_server_transaction(
        {"text": "Paid", "evidence_class": "authorized_customer_review", "connector": "square_pos"},
        spoof,
        connector_authenticated=True,
    )
    assert trusted_transaction_record(attested) is not None
    with_error = False
    try:
        attest_server_transaction({"text": "Paid"}, spoof, connector_authenticated=False)
    except ValueError:
        with_error = True
    assert with_error is True


def test_identifier_fields_still_redact_contact_details():
    record, counts = redact_record(
        {
            "text": "Service completed",
            "external_id": "owner@example.com",
            "transaction_id": "408-555-0199",
            "processor_reference": "sq-pay-100",
        }
    )
    assert record["external_id"].startswith("[redacted-identifier:")
    assert record["transaction_id"].startswith("[redacted-identifier:")
    assert record["external_id"] != record["transaction_id"]
    assert "owner@example.com" not in record["external_id"]
    assert "408-555-0199" not in record["transaction_id"]
    assert record["processor_reference"] == "sq-pay-100"
    assert counts["emails"] == 1
    assert counts["phones"] == 1


def test_legacy_date_hashes_still_dedupe_reuploads():
    declaration = _declaration()
    first = ingest_authorized_export(
        _csv_bytes([{"text": "Need weekend hours", "date": "2026-01-02", "external_id": "r-legacy", "city": "San Jose"}]),
        "generic.csv",
        rights_declaration=declaration,
    )
    assert first["accepted_count"] == 1
    legacy = first["accepted_records"][0]["content_hash"]
    # Simulate a previously stored hash computed from the original date string.
    from app.demand.connectors import dedupe_key

    original = dedupe_key(
        {"external_id": "r-legacy", "text": "Need weekend hours"},
        stamp="2026-01-02",
    )
    second = ingest_authorized_export(
        _csv_bytes([{"text": "Need weekend hours", "date": "2026-01-02", "external_id": "r-legacy", "city": "San Jose"}]),
        "generic.csv",
        rights_declaration=declaration,
        existing_hashes={original, legacy},
    )
    assert second["accepted_count"] == 0
    assert second["duplicate_count"] == 1


def test_pre_2001_reuploads_match_previously_discarded_stamps():
    from app.demand.connectors import dedupe_key

    declaration = _declaration()
    for raw_date in ("946684800", "946684800000"):
        discarded = dedupe_key(
            {"external_id": "r-epoch", "text": "Need weekend hours"},
            stamp="",
        )
        replay = ingest_authorized_export(
            _csv_bytes(
                [{"text": "Need weekend hours", "date": raw_date, "external_id": "r-epoch", "city": "San Jose"}]
            ),
            "generic.csv",
            rights_declaration=declaration,
            existing_hashes={discarded},
        )
        assert replay["accepted_count"] == 0, raw_date
        assert replay["duplicate_count"] == 1, raw_date
        fresh = ingest_authorized_export(
            _csv_bytes(
                [{"text": "Need weekend hours", "date": raw_date, "external_id": "r-epoch", "city": "San Jose"}]
            ),
            "generic.csv",
            rights_declaration=declaration,
        )
        assert fresh["accepted_records"][0]["reviewed_at"] == "2000-01-01T00:00:00+00:00"
    distinct = ingest_authorized_export(
        _csv_bytes(
            [
                {"text": "Need weekend hours", "date": "946684800", "external_id": "r-epoch", "city": "San Jose"},
                {"text": "Need weekend hours", "date": "946771200", "external_id": "r-epoch", "city": "San Jose"},
            ]
        ),
        "generic.csv",
        rights_declaration=declaration,
    )
    assert distinct["accepted_count"] == 2
    dated_existing = ingest_authorized_export(
        _csv_bytes([{"text": "Need weekend hours", "date": "2026-01-02", "external_id": "r-epoch", "city": "San Jose"}]),
        "generic.csv",
        rights_declaration=declaration,
    )
    later = ingest_authorized_export(
        _csv_bytes([{"text": "Need weekend hours", "date": "946684800", "external_id": "r-epoch", "city": "San Jose"}]),
        "generic.csv",
        rights_declaration=declaration,
        existing_hashes={dated_existing["accepted_records"][0]["content_hash"]},
    )
    assert later["accepted_count"] == 1


def test_upload_ids_are_not_global_primary_keys(client: TestClient):
    csv_raw = _csv_bytes(
        [{"id": "1", "text": "Need weekend hours", "city": "San Jose", "lat": 37.3382, "lng": -121.8863}]
    )
    for email, org in (("tenant-a@example.com", "Tenant A"), ("tenant-b@example.com", "Tenant B")):
        user = register(client, email, org)
        headers = auth_header(user["access_token"])
        upload = client.post(
            "/api/consumer/uploads",
            headers=headers,
            files={"file": ("feedback.csv", csv_raw, "text/csv")},
            data={"rights_declaration": json.dumps(_declaration())},
        )
        assert upload.status_code == 200, upload.text
        assert upload.json()["accepted_count"] == 1
        stored = upload.json()["records"][0]
        assert stored["id"] != "1"
        assert stored.get("external_id") == "1"


def test_generic_reviews_json_keeps_mapped_fields():
    raw = json.dumps(
        {
            "reviews": [
                {
                    "text": "I could not find weekend appointments",
                    "city": "San Jose",
                    "category": "automotive_repair",
                    "postal_code": "95112",
                    "latitude": 37.3382,
                    "longitude": -121.8863,
                }
            ]
        }
    ).encode("utf-8")
    result = ingest_authorized_export(raw, "merchant-reviews.json", rights_declaration=_declaration())
    record = result["accepted_records"][0]
    assert record["city"] == "San Jose"
    assert record["category"] == "automotive_repair"
    assert record["postal_code"] == "95112"
    assert float(record["latitude"]) == 37.3382
    reviewed = ingest_authorized_export(
        json.dumps(
            {
                "reviews": [
                    {
                        "text": "Need weekend hours",
                        "reviewer": {"displayName": "Pat"},
                        "city": "San Jose",
                        "category": "automotive_repair",
                        "postal_code": "95112",
                        "latitude": 37.33,
                        "longitude": -121.89,
                    }
                ]
            }
        ).encode("utf-8"),
        "merchant-reviews.json",
        rights_declaration=_declaration(),
    )
    kept = reviewed["accepted_records"][0]
    assert kept["category"] == "automotive_repair"
    assert kept["postal_code"] == "95112"
    assert float(kept["latitude"]) == 37.33


def test_bare_price_mentions_are_not_willingness_to_pay():
    result = classify_consumer_record(
        {
            "text": "The repair cost $80 and the wait was terrible",
            "evidence_class": "authorized_customer_review",
            "data_origin": "authorized_import",
        }
    )
    assert "stated_willingness_to_pay" not in result["labels"]
    explicit = classify_consumer_record(
        {
            "text": "I would pay $80 for same-day repair",
            "evidence_class": "authorized_customer_review",
            "data_origin": "authorized_import",
        }
    )
    assert "stated_willingness_to_pay" in explicit["labels"]


def test_survey_requires_recognized_industry(client: TestClient):
    user = register(client, "industry-survey@example.com", "Industry Survey Org")
    headers = auth_header(user["access_token"])
    rejected = client.post(
        "/api/consumer/surveys",
        headers=headers,
        json={"title": "No industry", "industry": "any", "city": "San Jose"},
    )
    assert rejected.status_code == 400
    created = client.post(
        "/api/consumer/surveys",
        headers=headers,
        json={"title": "Auto survey", "industry": "auto_repair", "city": "San Jose"},
    )
    assert created.status_code == 200, created.text
    assert created.json()["industry"] == "automotive_repair"
    substring = client.post(
        "/api/consumer/surveys",
        headers=headers,
        json={"title": "Bad industry", "industry": "or", "city": "San Jose"},
    )
    assert substring.status_code == 400


def test_zip_filter_excludes_missing_postal_codes():
    rows = [
        {"id": "match", "postal_code": "95112", "text": "ok"},
        {"id": "missing", "text": "no zip"},
        {"id": "other", "postal_code": "95113", "text": "other"},
    ]
    result = filter_consumer_records(rows, postal_code="95112")
    assert [row["id"] for row in result["records"]] == ["match"]
    assert result["excluded"]["postal_code"] == 2


def test_industry_query_sample_size_ignores_other_industries():
    feedback = _eligible_feedback()
    for row in feedback:
        row["industry"] = "coffee_shops"
    market = prepare_market(
        {
            "location": "San Jose, CA",
            "radius_miles": 15,
            "industry": "automotive_repair",
            "dataset_path": str(SNAPSHOT),
            "consumer_feedback": feedback,
        }
    )
    assert market["sample_size"] == 0
    assert market["review_sample_size"] == 0
    assert market["ranking_eligible"] is False
    assert market["evidence_quality"]["sample_size"] == 0
    assert market["evidence_sufficiency"]["level"] == "insufficient_evidence"


def test_product_handle_is_not_auto_mapped_to_industry():
    mapping = suggest_mapping(["product_handle", "item", "review_text"])
    assert mapping["category"] is None
    assert mapping["text"] == "review_text"


def test_partial_mapping_keeps_dates_and_collected_at():
    kept = ingest_authorized_export(
        _csv_bytes([{"text": "Need a quote", "reviewed_at": "2026-01-02", "city": "San Jose"}]),
        "generic.csv",
        mapping={"text": "text", "city": "city"},
        rights_declaration=_declaration(),
    )
    assert kept["accepted_records"][0]["reviewed_at"] == "2026-01-02T00:00:00+00:00"
    collected = ingest_authorized_export(
        _csv_bytes([{"text": "Need a quote", "collected_at": "2026-01-03", "city": "San Jose"}]),
        "generic.csv",
        rights_declaration=_declaration(),
    )
    assert collected["accepted_records"][0]["reviewed_at"] == "2026-01-03T00:00:00+00:00"
    assert suggest_mapping(["collected_at", "text"])["date"] == "collected_at"


def test_redacted_contact_ids_do_not_collapse_distinct_rows():
    result = ingest_authorized_export(
        _csv_bytes(
            [
                {"text": "Need weekend hours", "external_id": "ann@example.com", "city": "San Jose"},
                {"text": "Need weekend hours", "external_id": "bob@example.com", "city": "San Jose"},
            ]
        ),
        "generic.csv",
        rights_declaration=_declaration(),
    )
    assert result["accepted_count"] == 2
    ids = {row["external_id"] for row in result["accepted_records"]}
    assert len(ids) == 2
    assert all(item.startswith("[redacted-identifier:") for item in ids)


def test_equivalent_coordinates_and_same_city_zip_are_one_geo_unit():
    from app.demand.sufficiency import evidence_quality_metrics

    coords = evidence_quality_metrics(
        [
            {"id": "a", "lat": "37.33820", "lng": "-121.88630"},
            {"id": "b", "lat": 37.3382, "lng": -121.8863},
        ]
    )
    assert coords["geographic_coverage"]["distinct_geo_units"] == 1
    same_place = evidence_quality_metrics(
        [
            {"id": "c", "postal_code": "95112", "city": "San Jose"},
            {"id": "d", "city": "San Jose"},
        ]
    )
    assert same_place["geographic_coverage"]["distinct_geo_units"] == 1


def test_survey_accepts_ampersand_catalog_labels(client: TestClient):
    user = register(client, "ampersand-survey@example.com", "Ampersand Survey Org")
    headers = auth_header(user["access_token"])
    for label, slug in (
        ("Ice cream & dessert shops", "ice_cream_dessert"),
        ("Gyms & fitness centers", "gyms_fitness"),
        ("Beauty & wellness services", "beauty_wellness"),
    ):
        created = client.post(
            "/api/consumer/surveys",
            headers=headers,
            json={"title": f"{label} survey", "industry": label, "city": "San Jose"},
        )
        assert created.status_code == 200, created.text
        assert created.json()["industry"] == slug


def test_identifier_digests_are_keyed_and_not_plain_sha256():
    import hashlib

    phone = "408-555-0199"
    record, _counts = redact_record({"text": "Service completed", "external_id": phone, "transaction_id": phone})
    plain = hashlib.sha256(phone.encode("utf-8")).hexdigest()[:16]
    assert record["external_id"].startswith("[redacted-identifier:")
    assert plain not in record["external_id"]
    assert phone not in record["external_id"]
    recovered = None
    for candidate in ("408-555-0199", "4085550199", "14085550199"):
        digest = hashlib.sha256(candidate.encode("utf-8")).hexdigest()[:16]
        if record["external_id"] == f"[redacted-identifier:{digest}]":
            recovered = candidate
    assert recovered is None


def test_stored_content_hash_does_not_commit_raw_contact_ids():
    from app.demand.connectors import dedupe_key, stored_content_hash

    result = ingest_authorized_export(
        _csv_bytes(
            [{"text": "Need weekend hours", "date": "2026-01-02", "external_id": "408-555-0199", "city": "San Jose"}]
        ),
        "generic.csv",
        rights_declaration=_declaration(),
    )
    record = result["accepted_records"][0]
    raw_hash = dedupe_key(
        {"external_id": "408-555-0199", "text": "Need weekend hours", "date": "2026-01-02T00:00:00+00:00"}
    )
    assert record["content_hash"] != raw_hash
    assert record["content_hash"] == stored_content_hash(
        {"external_id": "408-555-0199", "text": "Need weekend hours", "date": "2026-01-02T00:00:00+00:00"}
    )
    replay = ingest_authorized_export(
        _csv_bytes(
            [{"text": "Need weekend hours", "date": "2026-01-02", "external_id": "408-555-0199", "city": "San Jose"}]
        ),
        "generic.csv",
        rights_declaration=_declaration(),
        existing_hashes={record["content_hash"], raw_hash},
    )
    assert replay["accepted_count"] == 0
    assert replay["duplicate_count"] == 1


def test_reupload_matches_legacy_redacted_contact_id_hashes():
    from app.demand.connectors import dedupe_key
    from app.demand.privacy import legacy_redact_contact_identifiers

    raw = {
        "external_id": "owner@example.com",
        "text": "Need weekend hours",
        "date": "2026-01-02",
        "reviewed_at": "2026-01-02",
    }
    legacy = legacy_redact_contact_identifiers(raw)
    assert legacy["external_id"] == "[redacted-email]"
    legacy_hash = dedupe_key(legacy, stamp="2026-01-02")
    replay = ingest_authorized_export(
        _csv_bytes([{"text": "Need weekend hours", "date": "2026-01-02", "external_id": "owner@example.com", "city": "San Jose"}]),
        "generic.csv",
        rights_declaration=_declaration(),
        existing_hashes={legacy_hash},
    )
    assert replay["accepted_count"] == 0
    assert replay["duplicate_count"] == 1


def test_mixed_batches_keep_coordinate_only_places():
    from app.demand.sufficiency import evidence_quality_metrics

    mixed = evidence_quality_metrics(
        [
            {"id": "zip", "postal_code": "95112", "city": "San Jose"},
            {"id": "coord", "lat": 37.7749, "lng": -122.4194},
        ]
    )
    assert mixed["geographic_coverage"]["distinct_geo_units"] == 2
    assert "zip:95112" in mixed["geographic_coverage"]["geo_units"]
    assert any(unit.startswith("coord:") for unit in mixed["geographic_coverage"]["geo_units"])
    catalog_gap = evidence_quality_metrics(
        [
            {"id": "zip-gap", "postal_code": "95123", "city": "San Jose"},
            {"id": "city-only", "city": "San Jose"},
        ]
    )
    assert catalog_gap["geographic_coverage"]["distinct_geo_units"] == 1
    assert catalog_gap["geographic_coverage"]["geo_units"] == ["zip:95123"]

