from app.demand.connectors import ingest_authorized_export
from app.demand.geo_filter import filter_consumer_records
from tests.conftest import auth_header, register


def test_imported_survey_locations():
    result = ingest_authorized_export(
        b"text,postal_code,latitude,longitude\nEvening appointments,95123,,\nWeekend hours,95123,37,-122\n",
        "survey.csv", connector="first_party_survey",
    )
    rows = result["accepted_records"]
    assert len(rows) == 2
    assert filter_consumer_records(rows, postal_code="95123")["matched_count"] == 2
    assert filter_consumer_records(rows, lat=37, lng=-122, radius_miles=1)["matched_count"] == 1
    assert not any(r["commercially_eligible"] for r in rows)


def test_survey_target_is_not_response_location(client):
    user = register(client, "location@example.com", "Location Org")
    headers = auth_header(user["access_token"])
    survey = client.post("/api/consumer/surveys", headers=headers, json={
        "title": "Service area", "industry": "automotive_repair",
        "city": "San Jose", "lat": 37, "lng": -122,
    }).json()
    endpoint = f"/api/public/surveys/{survey['id']}/responses"
    body = {"text": "Weekend availability", "consent_to_analyze": True, "postal_code": "95123"}
    assert client.post(endpoint, json={**body, "lat": 37}).status_code == 422
    assert client.post(endpoint, json=body).status_code == 200
    url = "/api/consumer/feedback"
    result = client.get(url, headers=headers, params={"postal_code": "95123"}).json()
    assert result["geographic_scope"]["reported_precision"]["zip"] == 1
    assert result["records"][0].get("city") is None
    assert client.get(url, headers=headers, params={"radius_miles": 1}).status_code == 422
    within = client.get(url, headers=headers, params={"radius_miles": 1, "lat": 37, "lng": -122})
    assert within.json()["records"] == []
