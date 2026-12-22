from pathlib import Path

from app.engine.dataset import load_classified_dataset
from app.engine.market import parse_location, prepare_market
from app.engine.stats import wilson_interval
from app.skills.registry import SKILL_NAMES, execute_skill, list_skills

SEED = Path(__file__).resolve().parents[1] / "data" / "synthetic_bay_area_reviews.json"


def test_parse_location_accepts_city_and_state():
    parsed = parse_location("San Jose, CA")
    assert parsed["city"] == "San Jose"
    assert parsed["origin"]["lat"]
    assert parsed["geo_provider"] == "catalog_haversine"


def test_wilson_interval_flags_small_samples():
    small = wilson_interval(2, 10)
    assert small["statistically_justified"] is False
    large = wilson_interval(40, 100)
    assert large["statistically_justified"] is True
    assert 0 <= large["low"] <= large["rate"] <= large["high"] <= 1


def test_prepare_market_san_jose_slice():
    market = prepare_market(
        {
            "location": "San Jose, CA",
            "radius_miles": 15,
            "industry": "any",
            "budget": 100000,
            "dataset_path": str(SEED),
            "allow_synthetic": True,
        }
    )
    assert market["sample_size"] >= 100
    assert market["is_synthetic"] is True
    assert market["data_origin"] == "synthetic_demo"
    assert market["opportunities"]
    assert market["opportunities"][0]["estimates"]["estimate_label"].startswith("ESTIMATE")


def test_all_skills_listed_and_executable_on_seed_subset():
    assert len(SKILL_NAMES) == 10
    assert len(list_skills()) == 10
    dataset = load_classified_dataset(SEED)
    reviews = [
        {
            "external_id": r["id"],
            "business_name": r["business_name"],
            "industry": r["industry"],
            "city": r["city"],
            "zip": r["zip_code"],
            "lat": r["lat"],
            "lng": r["lng"],
            "rating": r["rating"],
            "review_text": r["text"],
            "reviewed_at": r["reviewed_at"].isoformat() if r["reviewed_at"] else None,
            "is_synthetic": True,
        }
        for r in dataset.reviews[:40]
    ]
    payload = {
        "location": "San Jose, CA",
        "radius_miles": 25,
        "industry": "any",
        "budget": 100000,
        "reviews": reviews,
        "allow_synthetic": True,
    }
    for name in SKILL_NAMES:
        result = execute_skill(name, payload)
        assert result["status"] == "ok", (name, result)
        assert result["data_origin"] == "synthetic_demo"
        assert result["licensing"]["data_origin"] == "synthetic_demo"
