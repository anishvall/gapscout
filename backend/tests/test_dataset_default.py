from io import BytesIO

from tests.conftest import auth_header, register


def test_analysis_defaults_to_largest_dataset(client):
    user = register(client, "default-ds@example.com", "Default DS Org")
    headers = auth_header(user["access_token"])
    demo = client.post("/api/datasets/load-demo", headers=headers)
    assert demo.status_code == 200
    csv_body = (
        "business_name,industry,city,zip,rating,review_text,reviewed_at,source\n"
        "Demo Import Cafe,coffee shops,San Jose,95112,2,I wish they stayed open late.,2025-01-02,authorized_csv\n"
    )
    imported = client.post(
        "/api/datasets/import",
        headers=headers,
        files={"file": ("reviews.csv", BytesIO(csv_body.encode()), "text/csv")},
    )
    assert imported.status_code == 200
    # No dataset_id: backend should pick the 1,000+ record seed, not the 1-row CSV.
    res = client.post(
        "/api/analyses",
        headers=headers,
        json={"city": "San Jose", "industry": "any", "radius_miles": 15},
    )
    assert res.status_code == 200, res.text
    assert res.json()["results"]["sample_size"] >= 1000
    demand = client.post(
        "/api/demand/query",
        headers=headers,
        json={"query": "What are the most common complaints about gyms in San Jose?"},
    )
    assert demand.status_code == 200
    assert demand.json()["sample_size"] >= 20
