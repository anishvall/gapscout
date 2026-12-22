from tests.conftest import auth_header, register


def test_register_and_login(client):
    data = register(client, "a@example.com", "Org A")
    assert data["access_token"]
    assert data["user"]["email"] == "a@example.com"
    me = client.get("/api/auth/me", headers=auth_header(data["access_token"]))
    assert me.status_code == 200
    assert me.json()["org_id"] == data["user"]["org_id"]

    login = client.post("/api/auth/login", json={"email": "a@example.com", "password": "password123"})
    assert login.status_code == 200
    assert login.json()["access_token"]


def test_login_rejects_bad_password(client):
    register(client, "b@example.com", "Org B")
    res = client.post("/api/auth/login", json={"email": "b@example.com", "password": "wrong-password"})
    assert res.status_code == 401


def test_tenant_isolation_datasets(client):
    a = register(client, "iso-a@example.com", "Iso A")
    b = register(client, "iso-b@example.com", "Iso B")
    demo_a = client.post("/api/datasets/load-demo", headers=auth_header(a["access_token"]))
    assert demo_a.status_code == 200, demo_a.text
    ds_id = demo_a.json()["id"]

    listed_b = client.get("/api/datasets", headers=auth_header(b["access_token"]))
    assert listed_b.status_code == 200
    assert listed_b.json() == []

    stolen = client.get(f"/api/datasets/{ds_id}", headers=auth_header(b["access_token"]))
    assert stolen.status_code == 404

    analysis = client.post(
        "/api/analyses",
        headers=auth_header(a["access_token"]),
        json={"city": "San Jose", "industry": "any", "radius_miles": 15, "dataset_id": ds_id},
    )
    assert analysis.status_code == 200, analysis.text
    aid = analysis.json()["id"]
    stolen_analysis = client.get(f"/api/analyses/{aid}", headers=auth_header(b["access_token"]))
    assert stolen_analysis.status_code == 404
