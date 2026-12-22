from app.geo_live.licenses import DATA_ORIGIN_REAL_PUBLIC, SOURCE_LICENSES, attribution_footer
from app.geo_live.mapping import map_overture_industry
from app.geo_live.metrics import (
    business_density,
    businesses_per_10k,
    population_density,
    population_growth_pct,
)
from app.geo_live.snapshot import load_snapshot
from app.models import GeoCompetitor, GeoMarket, GeoSnapshot
from app.services.geo_intel import persist_snapshot
from tests.conftest import auth_header, register


def _auth(client, email, org):
    user = register(client, email, org)
    return auth_header(user["access_token"])


def test_density_and_per_capita_formulas():
    assert population_density(10000, 2) == 5000
    assert business_density(50, 2) == 25
    assert businesses_per_10k(25, 10000) == 25
    assert population_growth_pct(110, 100) == 10
    assert population_density(10000, 0) is None
    assert businesses_per_10k(10, None) is None


def test_overture_category_mapping_keeps_detailing_separate_from_repair():
    assert map_overture_industry(
        basic_category="automotive_service",
        taxonomy_primary="car_wash",
        hierarchy=["automotive_service", "car_wash"],
    ) == "mobile_detailing"
    assert map_overture_industry(
        basic_category="automotive_service",
        taxonomy_primary="automotive_repair",
        hierarchy=["automotive_service", "automotive_repair"],
    ) == "automotive_repair"
    assert map_overture_industry(
        basic_category="coffee_shop",
        taxonomy_primary="coffee_shop",
        hierarchy=["casual_eatery", "coffee_shop"],
    ) == "coffee_shops"


def test_snapshot_licensing_and_origin_tags():
    snap = load_snapshot()
    manifest = snap["manifest"]
    assert manifest["data_origin"] == DATA_ORIGIN_REAL_PUBLIC
    assert manifest["retrieved_at"]
    source_ids = {s["source_id"] for s in manifest["sources"]}
    assert source_ids == set(SOURCE_LICENSES)
    for source in manifest["sources"]:
        assert source["license"]
        assert source["attribution_text"]
        assert source["retrieved_at"]
        assert source["data_origin"] == DATA_ORIGIN_REAL_PUBLIC
        assert source["commercial_use"] == "allowed_with_attribution"
    footer = " ".join(attribution_footer())
    assert "not endorsed or certified by the Census Bureau" in footer
    assert "Overture Maps Foundation" in footer
    assert "Foursquare" in footer
    assert all(m["data_origin"] == DATA_ORIGIN_REAL_PUBLIC for m in snap["markets"])
    assert all(c["data_origin"] == DATA_ORIGIN_REAL_PUBLIC and c["is_synthetic"] is False for c in snap["competitors"][:50])
    assert "consumer reviews" in manifest["separation_rule"].lower() or "synthetic_demo" in manifest["separation_rule"]


def test_snapshot_metrics_are_internally_consistent():
    snap = load_snapshot()
    assert len(snap["markets"]) == 8
    assert len(snap["industry_stats"]) == 80
    assert len(snap["boundaries"]["features"]) == 8
    assert len(snap["zip_boundaries"]["features"]) >= 8
    san_jose = next(m for m in snap["markets"] if m["city"] == "San Jose")
    assert san_jose["population"] > 500000
    assert san_jose["median_household_income"] > 50000
    assert san_jose["population_density_per_sq_mi"] == population_density(san_jose["population"], san_jose["area_sq_mi"])
    assert san_jose["businesses_per_10k_residents"] == businesses_per_10k(
        san_jose["overture_business_count"], san_jose["population"]
    )
    assert san_jose["population_growth_vintages"]["latest"].startswith("2020-2024")
    assert san_jose["population_growth_vintages"]["prior"].startswith("2019-2023")
    sj_detail = next(s for s in snap["industry_stats"] if s["city"] == "San Jose" and s["industry"] == "mobile_detailing")
    assert sj_detail["overture_count"] > 0
    assert sj_detail["zbp_catalog_zip_count"] >= 0
    assert san_jose["overture_business_count"] == sum(1 for c in snap["competitors"] if c["city"] == "San Jose")


def test_geo_api_requires_auth_and_returns_real_public(client):
    denied = client.get("/api/geo/markets")
    assert denied.status_code == 401
    headers = _auth(client, "geo@example.com", "Geo Org")
    status = client.get("/api/geo/status", headers=headers)
    assert status.status_code == 200
    body = status.json()
    assert body["available"] is True
    assert body["data_origin"] == "real_public"
    markets = client.get("/api/geo/markets", headers=headers)
    assert markets.status_code == 200
    payload = markets.json()
    assert payload["data_origin"] == "real_public"
    assert len(payload["markets"]) == 8
    sj = client.get("/api/geo/markets/San Jose", headers=headers)
    assert sj.status_code == 200
    market = sj.json()
    assert market["market"]["data_origin"] == "real_public"
    assert market["boundary"]["geometry"]["type"] in {"Polygon", "MultiPolygon"}
    comps = client.get("/api/geo/competitors", headers=headers, params={"city": "Campbell", "industry": "coffee_shops", "limit": 20})
    assert comps.status_code == 200
    data = comps.json()
    assert data["data_origin"] == "real_public"
    assert data["total"] >= 1
    assert all(row["is_synthetic"] is False for row in data["competitors"])
    assert all(row["data_origin"] == "real_public" for row in data["competitors"])
    sj_preview = client.get("/api/geo/competitors", headers=headers, params={"city": "San Jose", "limit": 40})
    assert sj_preview.status_code == 200
    preview = sj_preview.json()
    assert preview["truncated"] is True
    lats = [row["lat"] for row in preview["competitors"]]
    assert max(lats) - min(lats) > 0.05
    bounds = client.get("/api/geo/boundaries", headers=headers)
    assert bounds.status_code == 200
    assert bounds.json()["cities"]["features"]


def test_real_geo_stays_separate_from_synthetic_reviews(client):
    headers = _auth(client, "sep@example.com", "Sep Org")
    demo = client.post("/api/datasets/load-demo", headers=headers)
    assert demo.status_code == 200
    assert demo.json()["is_synthetic"] is True
    assert demo.json()["data_origin"] == "synthetic_demo"
    ds_id = demo.json()["id"]
    businesses = client.get(f"/api/datasets/{ds_id}/businesses", headers=headers, params={"city": "San Jose"})
    assert businesses.status_code == 200
    assert businesses.json()
    assert all(b["is_synthetic"] is True for b in businesses.json())
    assert all(b["data_origin"] == "synthetic_demo" for b in businesses.json())

    analysis = client.post(
        "/api/analyses",
        headers=headers,
        json={"dataset_id": ds_id, "city": "San Jose", "industry": "coffee_shops", "radius_miles": 15},
    )
    assert analysis.status_code == 200, analysis.text
    results = analysis.json()["results"]
    assert results["is_synthetic"] is True
    assert results["review_data_origin"] == "synthetic_demo"
    geo = results["geographic_intelligence"]
    assert geo["available"] is True
    assert geo["data_origin"] == "real_public"
    assert geo["attached_without_blending_reviews"] is True
    assert geo["market"]["population"] > 500000
    # Scoring still uses the review slice competitor count, not the Overture total.
    coffee = next(o for o in results["all_opportunities"] if o["industry"] == "coffee_shops")
    assert coffee["competitor_count"] < geo["market"]["overture_business_count"]
    report = client.get(f"/api/reports/{analysis.json()['id']}.json", headers=headers)
    assert report.status_code == 200
    exported = report.json()
    assert exported["is_synthetic"] is True
    assert exported["geographic_intelligence"]["data_origin"] == "real_public"
    assert "real public" in exported["geographic_disclaimer"].lower()
    md = client.get(f"/api/reports/{analysis.json()['id']}.md", headers=headers)
    assert "Geographic intelligence (real public data)" in md.text
    assert "SYNTHETIC" in md.text


def test_persist_snapshot_writes_real_public_tables(client, db_session):
    headers = _auth(client, "persist@example.com", "Persist Org")
    res = client.post("/api/geo/refresh", headers=headers)
    assert res.status_code == 200, res.text
    assert res.json()["data_origin"] == "real_public"
    assert db_session.query(GeoSnapshot).count() == 1
    assert db_session.query(GeoMarket).count() == 8
    competitors = db_session.query(GeoCompetitor).all()
    assert len(competitors) >= 1000
    assert all(c.data_origin == "real_public" and c.is_synthetic is False for c in competitors[:20])
    # Direct helper remains idempotent for the same snapshot id.
    again = persist_snapshot(db_session)
    assert again is not None
    assert db_session.query(GeoSnapshot).count() == 1
