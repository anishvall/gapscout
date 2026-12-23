"""Cross-branch contract checks for actual skill output."""
from app.engine.market import prepare_market
from app.skills.handlers import handle_geographic_analysis, handle_opportunity_scoring


def test_agents_use_v2_and_scope_public_supply(monkeypatch):
    row = dict(industry="coffee_shops", overture_id="test", lat=37.3382, lng=-121.8863)
    snapshot = dict(competitors=[row, row, dict(row, overture_id="far", lat=40),
                                 dict(row, overture_id="unknown", lat=None)],
                    manifest={"snapshot_id": "fixture"}, attribution_footer="fixture")
    monkeypatch.setattr("app.engine.public_supply.load_snapshot", lambda: snapshot)
    payload = dict(location="San Jose, CA", radius_miles=15, industry="coffee_shops",
                   allow_synthetic=True)
    market = prepare_market(payload)
    ranked = handle_opportunity_scoring(payload, market)["result"]["ranked"]
    assert ranked and all(r["scoring_version"] == "v2" for r in ranked)
    assert "scoring_v1" in ranked[0]
    geo = handle_geographic_analysis(payload, market)["result"]["geographic_intelligence"]
    assert geo["candidate_count"] == 1 and geo["duplicate_ids_removed"] == 1
    assert geo["catalog_rows_without_coordinates"] == 1
    assert geo["population"] is None and geo["data_origin"] == "real_public"
    assert market["data_origin"] == "synthetic_demo"


def test_cached_catalog_in_research_job():
    market = prepare_market(dict(location="San Jose, CA", radius_miles=15,
                                 industry="any", allow_synthetic=True))
    geo = market["geographic_intelligence"]
    assert geo["available"] and geo["candidate_count"] > 0
    assert geo["candidate_count"] == sum(geo["by_industry"].values())
    assert geo["scope"]["radius_miles"] == 15
    assert market["is_synthetic"] and geo["snapshot_id"]


def test_broad_categories_do_not_establish_direct_competition():
    from app.engine.public_supply import relationship
    assert relationship(dict(industry="mobile_detailing", basic_category="car_wash")) != "direct_competitor"
    assert relationship(dict(industry="ice_cream_dessert", basic_category="bakery")) != "direct_competitor"
    assert relationship(dict(industry="ice_cream_dessert", basic_category="gelato_shop")) == "direct_competitor"


def test_review_and_supply_centers_match_for_radius():
    from types import SimpleNamespace
    from app.services.analysis import _geographic_block, resolve_origin

    request = SimpleNamespace(city="San Jose", zip_code="95112", industry="coffee_shops", radius_miles=3)
    _, center = resolve_origin(request.city, request.zip_code)
    block = _geographic_block(request)
    scope = block["geographic_scope"]
    assert scope["origin"] == {"lat": center[0], "lng": center[1]}
    assert scope["radius_miles"] == 3
    assert block["population_methodology"]["exact"] is False
