from datetime import date
from urllib.parse import parse_qs, urlparse

import pytest

from app.data_economics import estimate
from app.demand.geo_filter import filter_consumer_records
from app.finance_pilot import query, summarize, collect, PRODUCTS


def test_feedback_scope():
    point = dict(latitude=37, longitude=-122)
    records = [dict(postal_code="95123"), dict(city="San Jose"), point,
               dict(lat=37.01, lng=-122), dict(lat=38, lng=-122),
               dict(**point, evidence_class="first_party_survey")]
    assert filter_consumer_records(records, city="San Jose, CA")["records"] == records[1:2]
    assert filter_consumer_records(records, postal_code="95123")["records"] == records[:1]
    assert filter_consumer_records(records, lat=37, lng=-122)["records"] == [point]
    result = filter_consumer_records(records, lat=37, lng=-122, radius_miles=2)
    assert result["records"] == records[2:4]
    assert result["excluded"]["missing_coordinates"] == 2
    assert result["excluded"]["uncertain_survey_location"] == 1
    assert result["geographic_scope"]["reported_precision"]["coordinates"] == 2


@pytest.mark.parametrize("params", [
    dict(lat=1), dict(radius_miles=2), dict(lat=0, lng=0, radius_miles=-1),
    dict(lat=0, lng=0, radius_miles=float("nan")), dict(postal_code="xxx"),
])
def test_invalid_scopes(params):
    with pytest.raises(ValueError):
        filter_consumer_records([], **params)


def test_public_aggregates():
    params = parse_qs(urlparse(query("2024-12-23", "2026-12-22", ["95112", "95123"])).query)
    assert params["zip_code"] == ["95112", "95123"] and params["state"] == ["CA"]
    data = {"_meta": {"license": "CC0", "last_updated": "date"}, "_shards": {"failed": 0},
            "hits": {"total": {"value": 10, "relation": "eq"}, "hits": ["private"]},
            "aggregations": {k: {k: {"buckets": [{"key": "rare", "doc_count": 4},
                                                  {"key": "common", "doc_count": 6}]}}
                             for k in ("company", "product", "issue")}}
    result = summarize(data)
    assert result["issue"] == {"common": 6}
    assert "private" not in str(result)
    for flag in ({"timed_out": True}, {"_meta": {"license": "unknown"}}):
        with pytest.raises(ValueError):
            summarize({**data, **flag})


def test_count_mismatch_blocks_publish(tmp_path, monkeypatch):
    output = tmp_path / "report.json"
    monkeypatch.setattr("app.finance_pilot.fetch", lambda url: {"count": 8, "product": {PRODUCTS[0]: 6}})
    with pytest.raises(ValueError, match="mismatch"):
        collect(date(2026, 12, 22), output)
    assert not output.exists()


def test_economics():
    result = estimate(0, 2, 3, .75)
    assert result["break_even_customers"] == 25
    assert result["operating_result"] == -375
    assert estimate(0, 1, 2, 0)["usd_per_usable"] is None
    assert estimate(0, 1, 2, .9, price=9)["break_even_customers"] is None
    with pytest.raises(ValueError):
        estimate(0, 1, 2, 1.1)


def test_published_snapshot():
    import json
    from pathlib import Path
    from app.finance_pilot import AREAS

    snapshot = Path(__file__).resolve().parents[2] / "docs" / "cfpb.json"
    report = json.loads(snapshot.read_text())
    assert report["license"] == "CC0" and report["ranking_eligible"] is False
    assert set(report["areas"]) == set(AREAS)
    for name, area in report["areas"].items():
        assert area["zips"] == AREAS[name]
        assert area["selected_count"] == sum(v["count"] for v in area["details"].values())
        assert area["selected_count"] <= area["all_product_count"]
        for product, row in area["details"].items():
            assert set(row) == {"company", "issue", "count", "url"}
            assert row["url"] == query(report["start"], report["end"], area["zips"], product)
            for field in ("company", "issue"):
                assert len(row[field]) <= 4
                assert all(5 <= count <= row["count"] for count in row[field].values())
