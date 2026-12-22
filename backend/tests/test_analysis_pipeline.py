from tests.conftest import auth_header, register


def _ready(client, email, org):
    user = register(client, email, org)
    headers = auth_header(user["access_token"])
    demo = client.post("/api/datasets/load-demo", headers=headers)
    assert demo.status_code == 200, demo.text
    return headers, demo.json()["id"]


def test_analyze_1000_records_and_score(client):
    headers, ds_id = _ready(client, "an@example.com", "Analysis Org")
    res = client.post(
        "/api/analyses",
        headers=headers,
        json={
            "dataset_id": ds_id,
            "city": "San Jose",
            "industry": "any",
            "radius_miles": 20,
            "budget": 100000,
            "min_earnings": 50000,
            "max_employees": 10,
        },
    )
    assert res.status_code == 200, res.text
    results = res.json()["results"]
    assert results["sample_size"] >= 100  # San Jose slice; full dataset tested below
    assert results["is_synthetic"] is True
    assert results["opportunities"]
    top = results["opportunities"][0]
    assert 0 <= top["opportunity_score"] <= 100
    assert "consumer_demand" in top["components"]
    assert top["weights"]["consumer_demand"] == 0.25
    assert results["scoring_version"] == "v2"
    assert top["score_comparison"]["opportunity_score"]["v1"] is not None
    assert "market_saturation" in top["submetrics"]
    assert top["estimates"]["estimate_label"].startswith("ESTIMATE")
    assert results["complaints"]
    assert results["requests"]
    assert results["confidence"]["sample_size"] == results["sample_size"]
    assert any("SYNTHETIC" in x for x in results["limitations"])


def test_full_dataset_analysis_at_least_1000(client):
    headers, ds_id = _ready(client, "full@example.com", "Full Org")
    res = client.post(
        "/api/analyses",
        headers=headers,
        json={"dataset_id": ds_id, "industry": "any", "radius_miles": 80},
    )
    assert res.status_code == 200, res.text
    assert res.json()["results"]["sample_size"] >= 1000


def test_complaints_requests_and_evidence(client):
    headers, ds_id = _ready(client, "ev@example.com", "Evidence Org")
    res = client.post(
        "/api/analyses",
        headers=headers,
        json={"dataset_id": ds_id, "city": "Campbell", "industry": "ice_cream_dessert", "radius_miles": 8},
    )
    assert res.status_code == 200, res.text
    analysis_id = res.json()["id"]
    results = res.json()["results"]
    assert results["complaints"] or results["requests"]
    finding = results["findings"][0]
    ev = client.get(
        f"/api/analyses/{analysis_id}/evidence",
        headers=headers,
        params={"finding_id": finding["id"]},
    )
    assert ev.status_code == 200, ev.text
    body = ev.json()
    assert body["count"] >= 1
    rec = body["evidence"][0]
    assert rec["text"]
    assert rec["provenance"]["is_synthetic"] is True
    assert "explicit_statements" in rec
    assert "inferred_conclusions" in rec


def test_competitor_comparison(client):
    headers, ds_id = _ready(client, "cmp@example.com", "Compare Org")
    biz = client.get(
        f"/api/datasets/{ds_id}/businesses",
        headers=headers,
        params={"city": "San Jose", "industry": "gyms_fitness"},
    )
    assert biz.status_code == 200
    ids = [b["id"] for b in biz.json()[:3]]
    assert len(ids) >= 2
    res = client.post("/api/analyses/compare", headers=headers, json={"business_ids": ids, "dataset_id": ds_id})
    assert res.status_code == 200, res.text
    body = res.json()
    assert len(body["businesses"]) >= 2
    assert body["is_synthetic"] is True
    assert body["businesses"][0]["review_count"] >= 1


def test_demand_query(client):
    headers, ds_id = _ready(client, "dq@example.com", "Demand Org")
    res = client.post(
        "/api/demand/query",
        headers=headers,
        json={
            "query": "What are the most common complaints about gyms in San Jose?",
            "dataset_id": ds_id,
        },
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["parsed"]["city"] == "San Jose"
    assert body["sample_size"] >= 1
    assert body["is_synthetic"] is True
    assert "SYNTHETIC" in body["disclaimer"]
    assert body["evidence"]


def test_save_and_reopen_analysis(client):
    headers, ds_id = _ready(client, "sv@example.com", "Saved Org")
    created = client.post(
        "/api/analyses",
        headers=headers,
        json={"dataset_id": ds_id, "city": "Los Gatos", "industry": "home_services", "radius_miles": 10},
    )
    aid = created.json()["id"]
    saved = client.post(f"/api/analyses/{aid}/save", headers=headers, json={"name": "Los Gatos home services"})
    assert saved.status_code == 200
    listed = client.get("/api/analyses/saved", headers=headers)
    assert listed.status_code == 200
    assert any(row["analysis_id"] == aid for row in listed.json())
    reopened = client.get(f"/api/analyses/{aid}", headers=headers)
    assert reopened.status_code == 200
    assert reopened.json()["results"]["sample_size"] >= 1
    assert reopened.json()["name"] == "Los Gatos home services"


def test_report_export_formats(client):
    headers, ds_id = _ready(client, "rp@example.com", "Report Org")
    created = client.post(
        "/api/analyses",
        headers=headers,
        json={"dataset_id": ds_id, "city": "Sunnyvale", "industry": "automotive_repair", "radius_miles": 10},
    )
    aid = created.json()["id"]
    js = client.get(f"/api/reports/{aid}.json", headers=headers)
    assert js.status_code == 200
    assert js.json()["is_synthetic"] is True
    assert "SYNTHETIC" in js.json()["disclaimer"]
    md = client.get(f"/api/reports/{aid}.md", headers=headers)
    assert md.status_code == 200
    assert "GapScout" in md.text
    html = client.get(f"/api/reports/{aid}.html", headers=headers)
    assert html.status_code == 200
    assert "SYNTHETIC" in html.text
    pdf = client.get(f"/api/reports/{aid}.pdf", headers=headers)
    assert pdf.status_code == 200
    assert pdf.content[:4] == b"%PDF"


def test_zip_and_radius_selection(client):
    headers, ds_id = _ready(client, "zip@example.com", "Zip Org")
    res = client.post(
        "/api/analyses",
        headers=headers,
        json={"dataset_id": ds_id, "zip_code": "95008", "industry": "any", "radius_miles": 6},
    )
    assert res.status_code == 200, res.text
    assert res.json()["results"]["sample_size"] >= 1
