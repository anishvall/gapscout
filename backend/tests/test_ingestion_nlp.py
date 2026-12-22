import json
from io import BytesIO

from tests.conftest import SEED_PATH, auth_header, register
from app.intelligence.classifier import classify_review


def test_classifier_example_travel_dessert():
    text = "I have to drive 30 minutes every weekend just to find a decent late-night dessert place."
    result = classify_review(text, rating=2)
    assert result["travel_minutes"] == 30
    assert result["purchase_intent"] in {"high", "medium"}
    assert any(c["category"] in {"availability", "hours"} for c in result["complaints"]) or result["travel_minutes"]
    assert result["explicit_statements"]
    assert all(item.get("evidence_type") == "inferred" for item in result["inferred_conclusions"])
    assert any(s["type"] == "travel" for s in result["explicit_statements"])


def test_classifier_wtp_and_request():
    text = "I wish they stayed open late. I would pay extra for evening hours."
    result = classify_review(text, rating=3)
    assert result["willingness_to_pay"] is True
    assert result["requests"]
    assert result["unmet_needs"]


def test_seed_has_at_least_1200_reviews():
    payload = json.loads(SEED_PATH.read_text())
    assert payload["dataset"]["is_synthetic"] is True
    unique = {r["external_id"] for r in payload["reviews"]}
    assert len(unique) >= 1200
    cities = {r["city"] for r in payload["reviews"]}
    assert cities == {
        "San Jose",
        "Campbell",
        "Los Gatos",
        "Cupertino",
        "Santa Clara",
        "Saratoga",
        "Sunnyvale",
        "Santa Cruz",
    }


def test_load_demo_ingests_1000_plus_and_dedups(client):
    user = register(client, "ingest@example.com", "Ingest Org")
    headers = auth_header(user["access_token"])
    res = client.post("/api/datasets/load-demo", headers=headers)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["is_synthetic"] is True
    assert body["record_count"] >= 1000
    assert body["duplicate_count"] >= 1
    assert "SYNTHETIC" in body["provenance_note"]


def test_csv_and_json_import(client):
    user = register(client, "import@example.com", "Import Org")
    headers = auth_header(user["access_token"])
    csv_body = (
        "business_name,industry,city,zip,rating,review_text,reviewed_at,source\n"
        "Demo Import Cafe,coffee shops,San Jose,95112,2,I wish they stayed open late. Would pay extra.,2025-01-02,authorized_csv\n"
        "Demo Import Cafe,coffee shops,San Jose,95112,2,I wish they stayed open late. Would pay extra.,2025-01-02,authorized_csv\n"
        "Demo Import Cafe,coffee shops,San Jose,95112,5,Friendly staff and great coffee.,2025-01-03,authorized_csv\n"
    )
    res = client.post(
        "/api/datasets/import",
        headers=headers,
        files={"file": ("reviews.csv", BytesIO(csv_body.encode()), "text/csv")},
        data={"name": "CSV sample"},
    )
    assert res.status_code == 200, res.text
    assert res.json()["record_count"] == 2
    assert res.json()["duplicate_count"] == 1
    assert res.json()["is_synthetic"] is False

    payload = {
        "reviews": [
            {
                "business_name": "Demo JSON Gym",
                "industry": "gyms",
                "city": "San Jose",
                "zip": "95112",
                "rating": 2,
                "review_text": "The gym is overcrowded after work.",
                "reviewed_at": "2025-02-01",
                "source": "authorized_json",
            }
        ]
    }
    res = client.post(
        "/api/datasets/import",
        headers=headers,
        files={"file": ("reviews.json", BytesIO(json.dumps(payload).encode()), "application/json")},
    )
    assert res.status_code == 200, res.text
    assert res.json()["record_count"] == 1
    assert res.json()["source_type"] == "json"
