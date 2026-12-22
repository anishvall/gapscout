from pathlib import Path

import pytest

from app.cli import main
from app.engine.dataset import load_classified_dataset
from app.engine.errors import DatasetError, GuardrailError, LocationError
from app.engine.guardrails import parse_number, resolve_guardrails
from app.engine.market import filter_slice, parse_location, prepare_market
from app.engine.reports import render_research_report
from app.geo import city_centroid, haversine_miles
from app.orchestration.orchestrator import ResearchOrchestrator
from app.orchestration.roles import RESEARCH_ROLES, capability_matrix
from app.orchestration.store import ResearchStore

SEED = Path(__file__).resolve().parents[1] / "data" / "synthetic_bay_area_reviews.json"


def _record(i: int, *, synthetic: bool | None = None, origin: str | None = None, source: str | None = None, **overrides):
    row = {
        "external_id": f"rec-{i}",
        "business_name": f"Auth Cafe {i % 7}",
        "industry": "coffee_shops",
        "city": "San Jose",
        "zip": "95112",
        "lat": 37.3382,
        "lng": -121.8863,
        "rating": 3,
        "review_text": f"Looking for a closer coffee shop with later hours {i}.",
        "reviewed_at": "2025-04-01T00:00:00+00:00",
    }
    if synthetic is not None:
        row["is_synthetic"] = synthetic
    if origin is not None:
        row["data_origin"] = origin
    if source is not None:
        row["source"] = source
    elif synthetic is False:
        row["source"] = "authorized_import"
        row["commercial_rights"] = True
    elif synthetic is True:
        row["source"] = "gapscout_synthetic_seed"
    row.update(overrides)
    return row


def test_provenance_all_synthetic():
    dataset = load_classified_dataset(records=[_record(i, synthetic=True) for i in range(12)])
    assert dataset.data_origin == "synthetic_demo"
    assert dataset.origin_counts == {"synthetic_demo": 12}
    assert all(r["data_origin"] == "synthetic_demo" for r in dataset.reviews)


def test_provenance_all_authorized_real():
    dataset = load_classified_dataset(records=[_record(i, synthetic=False) for i in range(12)])
    assert dataset.data_origin == "authorized_import"
    assert dataset.is_synthetic is False
    assert all(r["data_origin"] == "authorized_import" for r in dataset.reviews)


def test_provenance_999_synthetic_plus_one_real_is_mixed():
    records = [_record(i, synthetic=True) for i in range(999)]
    records.append(_record(999, synthetic=False))
    dataset = load_classified_dataset(records=records)
    assert dataset.data_origin == "mixed"
    assert dataset.origin_counts["synthetic_demo"] == 999
    assert dataset.origin_counts["authorized_import"] == 1
    assert dataset.is_synthetic is False


def test_provenance_one_synthetic_plus_999_real_is_mixed():
    records = [_record(i, synthetic=False) for i in range(999)]
    records.append(_record(999, synthetic=True))
    dataset = load_classified_dataset(records=records)
    assert dataset.data_origin == "mixed"
    assert dataset.origin_counts["authorized_import"] == 999
    assert dataset.origin_counts["synthetic_demo"] == 1


def test_provenance_missing_origin_metadata_is_unknown():
    records = []
    for i in range(8):
        row = _record(i)
        row.pop("is_synthetic", None)
        row.pop("source", None)
        records.append(row)
    dataset = load_classified_dataset(records=records)
    assert dataset.data_origin == "unknown"
    assert all(r["data_origin"] == "unknown" for r in dataset.reviews)
    with pytest.raises(DatasetError) as exc:
        prepare_market(
            {
                "location": "San Jose, CA",
                "radius_miles": 15,
                "industry": "any",
                "reviews": records,
                "allow_synthetic": False,
            }
        )
    assert exc.value.code == "no_commercial_records"
    assert exc.value.details["excluded_unknown_commercial"] == 8
    market = prepare_market(
        {
            "location": "San Jose, CA",
            "radius_miles": 15,
            "industry": "any",
            "reviews": records,
            "allow_unknown": True,
        }
    )
    assert market["data_origin"] == "unknown"
    assert market["confidence"]["score"] <= 50
    assert any("unknown" in item.lower() or "missing" in item.lower() for item in market["warnings"])


def test_commercial_mode_excludes_synthetic_and_demo_mode_includes_them():
    records = [_record(i, synthetic=True) for i in range(5)] + [_record(10 + i, synthetic=False) for i in range(5)]
    commercial = prepare_market(
        {
            "location": "San Jose, CA",
            "radius_miles": 15,
            "industry": "coffee_shops",
            "reviews": records,
        }
    )
    assert commercial["excluded_synthetic"] == 5
    assert commercial["excluded_synthetic_commercial"] == 5
    assert commercial["sample_size"] == 5
    assert commercial["pre_filter_data_origin"] == "mixed"
    assert commercial["data_origin"] == "mixed"
    assert commercial["retained_data_origin"] == "authorized_import"
    assert all(r["data_origin"] == "authorized_import" for r in commercial["reviews"])

    demo = prepare_market(
        {
            "location": "San Jose, CA",
            "radius_miles": 15,
            "industry": "coffee_shops",
            "reviews": records,
            "allow_synthetic": True,
        }
    )
    assert demo["sample_size"] == 10
    assert demo["data_origin"] == "mixed"
    assert demo["confidence"]["score"] <= 70


def test_commercial_mode_rejects_all_synthetic_dataset():
    with pytest.raises(DatasetError) as exc:
        prepare_market(
            {
                "location": "San Jose, CA",
                "radius_miles": 15,
                "dataset_path": str(SEED),
            }
        )
    assert exc.value.code == "no_commercial_records"


def test_unsupported_zip_is_rejected():
    with pytest.raises(LocationError) as exc:
        parse_location("99999")
    assert exc.value.code == "unsupported_zip"


def test_unknown_city_is_rejected():
    with pytest.raises(LocationError) as exc:
        parse_location("Oakland, CA")
    assert exc.value.code == "unknown_location"


def test_missing_coordinates_are_excluded_and_counted():
    dataset = load_classified_dataset(
        records=[
            _record(1, synthetic=False),
            _record(2, synthetic=False, city="Oakland", zip=None, lat=None, lng=None),
        ]
    )
    sliced = filter_slice(
        dataset,
        location="San Jose, CA",
        zip_code=None,
        radius_miles=15,
        industry="any",
        allow_synthetic=False,
    )
    assert len(sliced["reviews"]) == 1
    assert sliced["geo_exclusions"]["missing_coordinates"] == 1
    market = prepare_market(
        {
            "location": "San Jose, CA",
            "radius_miles": 15,
            "reviews": [
                _record(1, synthetic=False),
                _record(2, synthetic=False, city="Oakland", zip=None, lat=None, lng=None),
            ],
        }
    )
    assert market["geo_exclusions"]["missing_coordinates"] == 1
    assert any("missing coordinates" in w.lower() for w in market["warnings"])


def test_radius_boundary_inside_on_and_outside():
    origin = city_centroid("San Jose")
    inside = _record(1, synthetic=False, lat=origin[0], lng=origin[1])
    # Point about 0.7 miles north stays inside a 1-mile radius and outside a tiny radius.
    near = _record(2, synthetic=False, lat=origin[0] + 0.01, lng=origin[1], business_name="Near Cafe")
    far = _record(3, synthetic=False, lat=origin[0] + 0.4, lng=origin[1], business_name="Far Cafe")
    dataset = load_classified_dataset(records=[inside, near, far])
    distance = haversine_miles(origin[0], origin[1], origin[0] + 0.01, origin[1])
    on_boundary = filter_slice(
        dataset,
        location="San Jose, CA",
        zip_code=None,
        radius_miles=distance,
        industry="any",
    )
    ids = {r["id"] for r in on_boundary["reviews"]}
    assert "rec-1" in ids
    assert "rec-2" in ids  # distance == radius is inside
    assert "rec-3" not in ids
    outside = filter_slice(
        dataset,
        location="San Jose, CA",
        zip_code=None,
        radius_miles=max(distance - 0.05, 0.1),
        industry="any",
    )
    outside_ids = {r["id"] for r in outside["reviews"]}
    assert "rec-1" in outside_ids
    assert "rec-2" not in outside_ids


def test_max_retries_zero_means_single_attempt(tmp_path, monkeypatch):
    calls = {"n": 0}

    def boom(skill_name, payload):
        calls["n"] += 1
        return {"status": "error", "errors": [{"code": "forced", "message": "fail"}], "skill": skill_name}

    monkeypatch.setattr("app.orchestration.orchestrator.execute_skill", boom)
    store = ResearchStore(tmp_path / "jobs.sqlite")
    job = ResearchOrchestrator(store).submit(
        {
            "location": "San Jose, CA",
            "dataset_path": str(SEED),
            "allow_synthetic": True,
            "max_retries": 0,
            "provider": "deterministic",
            "max_cost_usd": 0,
        }
    )
    assert job["status"] == "failed"
    assert calls["n"] == 1


def test_invalid_and_boundary_guardrails():
    assert resolve_guardrails({"max_retries": 0})["max_retries"] == 0
    assert resolve_guardrails({"max_cost_usd": 0})["max_cost_usd"] == 0
    assert resolve_guardrails({"retry_limit": 0})["max_retries"] == 0
    with pytest.raises(GuardrailError):
        parse_number(-1, name="max_retries", default=2, as_int=True)
    with pytest.raises(GuardrailError):
        parse_number(0, name="radius_miles", default=15)
    with pytest.raises(GuardrailError):
        parse_number(21, name="opportunities", default=5, as_int=True)
    with pytest.raises(GuardrailError):
        resolve_guardrails({"max_iterations": 0})
    with pytest.raises(GuardrailError):
        resolve_guardrails({"budget": -5})


def test_cli_commercial_mode_and_demo_mode(tmp_path):
    commercial = main(
        [
            "research",
            "--location",
            "San Jose, CA",
            "--radius",
            "15",
            "--dataset",
            str(SEED),
            "--output",
            "json",
            "--out-dir",
            str(tmp_path / "commercial"),
            "--job-db",
            str(tmp_path / "commercial.sqlite"),
            "--no-cache",
        ]
    )
    assert commercial == 1

    demo = main(
        [
            "research",
            "--location",
            "San Jose, CA",
            "--radius",
            "15",
            "--industry",
            "any",
            "--budget",
            "100000",
            "--opportunities",
            "5",
            "--dataset",
            str(SEED),
            "--allow-synthetic",
            "--output",
            "pdf",
            "--out-dir",
            str(tmp_path / "demo"),
            "--out-stem",
            "demo",
            "--job-db",
            str(tmp_path / "demo.sqlite"),
            "--no-cache",
        ]
    )
    assert demo == 0
    md = (tmp_path / "demo" / "demo.md").read_text(encoding="utf-8")
    assert "Capability transparency" in md
    assert "SYNTHETIC" in md
    pdf = (tmp_path / "demo" / "demo.pdf").read_bytes()
    assert pdf[:4] == b"%PDF"


def test_commercial_mode_excludes_unknown_origin_and_counts_them():
    records = [_record(i, synthetic=False) for i in range(4)]
    unknown = _record(99)
    unknown.pop("is_synthetic", None)
    unknown.pop("source", None)
    records.append(unknown)
    market = prepare_market(
        {
            "location": "San Jose, CA",
            "radius_miles": 15,
            "industry": "coffee_shops",
            "reviews": records,
        }
    )
    assert market["excluded_unknown_commercial"] == 1
    assert market["sample_size"] == 4
    assert all(r["data_origin"] == "authorized_import" for r in market["reviews"])
    assert market["pre_filter_data_origin"] == "mixed"
    assert market["data_origin"] == "mixed"


def test_commercial_mode_excludes_public_records_without_commercial_rights():
    authorized = [_record(i, synthetic=False) for i in range(3)]
    public_ok = _record(20, origin="real_public", source="census", commercial_rights=True)
    public_blocked = _record(21, origin="real_public", source="census")
    market = prepare_market(
        {
            "location": "San Jose, CA",
            "radius_miles": 15,
            "industry": "coffee_shops",
            "reviews": authorized + [public_ok, public_blocked],
        }
    )
    assert market["excluded_missing_commercial_rights"] == 1
    assert market["sample_size"] == 4
    retained_ids = {r["id"] for r in market["reviews"]}
    assert "rec-20" in retained_ids
    assert "rec-21" not in retained_ids


def test_demo_opt_ins_disclose_unknown_and_unverified_public():
    unknown = _record(1)
    unknown.pop("is_synthetic", None)
    unknown.pop("source", None)
    public_blocked = _record(2, origin="real_public", source="overture")
    market = prepare_market(
        {
            "location": "San Jose, CA",
            "radius_miles": 15,
            "reviews": [unknown, public_blocked],
            "allow_unknown": True,
            "allow_unverified_public": True,
        }
    )
    assert market["sample_size"] == 2
    assert market["data_origin"] == "mixed"
    joined = " ".join(market["warnings"]).lower()
    assert "allow_unknown" in joined
    assert "allow_unverified_public" in joined


def test_mixed_origin_dataset_reports_retained_and_excluded_counts():
    records = (
        [_record(i, synthetic=True) for i in range(3)]
        + [_record(10 + i, synthetic=False) for i in range(3)]
        + [_record(20, origin="real_public", source="census", commercial_rights=True)]
    )
    unknown = _record(30)
    unknown.pop("is_synthetic", None)
    unknown.pop("source", None)
    records.append(unknown)
    dataset = load_classified_dataset(records=records)
    assert dataset.data_origin == "mixed"
    market = prepare_market(
        {
            "location": "San Jose, CA",
            "radius_miles": 15,
            "industry": "coffee_shops",
            "reviews": records,
        }
    )
    assert market["pre_filter_data_origin"] == "mixed"
    assert market["data_origin"] == "mixed"
    assert market["excluded_synthetic_commercial"] == 3
    assert market["excluded_unknown_commercial"] == 1
    assert market["sample_size"] == 4
    assert market["retained_origin_counts"]["authorized_import"] == 3
    assert market["retained_origin_counts"]["real_public"] == 1


def test_capability_matrix_covers_all_roles():
    matrix = capability_matrix()
    assert len(matrix) == 10
    assert set(RESEARCH_ROLES) == {row["role_id"] for row in matrix}
    for row in matrix:
        caps = row["capabilities"]
        for key in [
            "deterministic_calculations",
            "rule_based_nlp",
            "external_data_retrieval",
            "llm_reasoning",
            "simulated_or_placeholder",
        ]:
            assert key in caps
        assert caps["external_data_retrieval"] is False
        assert caps["llm_reasoning"] is False
        assert caps["deterministic_calculations"] is True


def test_import_label_alone_does_not_establish_commercial_rights():
    records = [_record(i, synthetic=False) for i in range(4)]
    records[0].pop("commercial_rights")
    records[1]["commercial_rights"] = False
    records[2]["commercial_rights"] = "false"
    market = prepare_market({"location": "San Jose, CA", "reviews": records})
    assert market["excluded_missing_commercial_rights"] == 3
    assert market["sample_size"] == 1
