from datetime import datetime, timedelta, timezone

from app.intelligence.engine import compare_scores, score_slice_with_versions
from app.intelligence.scoring import score_slice as score_slice_v1
from app.intelligence.scoring_v2 import score_slice_v2
from tests.conftest import auth_header, register


def _clf(**kwargs):
    base = {
        "sentiment": "neutral",
        "complaints": [],
        "requests": [],
        "purchase_intent": "low",
        "willingness_to_pay": False,
        "travel_minutes": None,
    }
    base.update(kwargs)
    return base


def _review(
    idx: int,
    *,
    prefix: str = "r",
    request: bool = False,
    wtp: bool = False,
    complaint: bool = False,
    negative: bool = False,
    travel: int | None = None,
    intent: str = "low",
    reviewed_at: datetime | None = None,
    lat: float | None = 37.3382,
    lng: float | None = -121.8863,
    city: str = "San Jose",
):
    return {
        "id": f"{prefix}-{idx}",
        "text": "fixture review",
        "rating": 2 if negative else 4,
        "reviewed_at": reviewed_at,
        "city": city,
        "lat": lat,
        "lng": lng,
        "business_name": f"Biz {idx % 4}",
        "classification": _clf(
            sentiment="negative" if negative else "neutral",
            complaints=[{"category": "pricing", "label": "Pricing dissatisfaction"}] if complaint else [],
            requests=[{"kind": "unmet_search", "text": "need more options"}] if request else [],
            purchase_intent=intent,
            willingness_to_pay=wtp,
            travel_minutes=travel,
        ),
    }


def _businesses(count: int = 4):
    return [{"id": f"b{i}", "name": f"Biz {i}", "industry": "coffee_shops", "city": "San Jose"} for i in range(count)]


def _market(n: int, *, request_rate: float = 0.10, prefix: str = "m", start: datetime | None = None, span_days: int = 180):
    start = start or datetime(2025, 1, 1, tzinfo=timezone.utc)
    n_req = int(round(n * request_rate))
    reviews = []
    for i in range(n):
        day = int(i * (span_days - 1) / max(n - 1, 1))
        reviews.append(
            _review(
                i,
                prefix=prefix,
                request=i < n_req,
                reviewed_at=start + timedelta(days=day),
                lat=37.33 + (i % 7) * 0.01,
                lng=-121.88 - (i % 5) * 0.01,
            )
        )
    return reviews


def test_v1_four_x_volume_inflates_insufficient_supply():
    biz = _businesses(4)
    one = score_slice_v1(industry="coffee_shops", reviews=_market(40, prefix="a"), businesses=biz, is_synthetic=True)
    four = score_slice_v1(industry="coffee_shops", reviews=_market(160, prefix="b"), businesses=biz, is_synthetic=True)
    assert one["request_count"] == 4
    assert four["request_count"] == 16
    assert one["components"]["insufficient_supply"] == 18.0
    assert four["components"]["insufficient_supply"] == 72.0
    assert four["components"]["insufficient_supply"] - one["components"]["insufficient_supply"] == 54.0


def test_v2_four_x_volume_does_not_distort_demand_or_supply():
    biz = _businesses(4)
    one = score_slice_v2(industry="coffee_shops", reviews=_market(40, prefix="a"), businesses=biz, is_synthetic=True)
    four = score_slice_v2(industry="coffee_shops", reviews=_market(160, prefix="b"), businesses=biz, is_synthetic=True)
    assert one["request_rate"] == four["request_rate"] == 0.1
    assert one["components"]["insufficient_supply"] == four["components"]["insufficient_supply"]
    assert one["components"]["consumer_demand"] == four["components"]["consumer_demand"]
    assert one["opportunity_score"] == four["opportunity_score"]
    assert four["confidence_score"] > one["confidence_score"]
    assert one["components"]["insufficient_supply"] != 18.0 or four["components"]["insufficient_supply"] != 72.0


def test_overlapping_signals_count_once_per_review():
    start = datetime(2025, 1, 1, tzinfo=timezone.utc)
    reviews = [
        _review(
            0,
            request=True,
            wtp=True,
            complaint=True,
            negative=True,
            travel=25,
            intent="high",
            reviewed_at=start,
        )
    ]
    # Pad to avoid tiny-sample shrinkage changing the unit-count assertions.
    for i in range(1, 40):
        reviews.append(_review(i, reviewed_at=start + timedelta(days=i)))
    scored = score_slice_v2(
        industry="coffee_shops",
        reviews=reviews,
        businesses=_businesses(4),
        is_synthetic=False,
    )
    assert scored["interest_count"] == 1
    assert scored["purchasing_count"] == 1
    assert scored["overlap_review_count"] >= 1
    # v1 demand mixes request + travel + intent and can exceed one unit per review.
    v1 = score_slice_v1(
        industry="coffee_shops",
        reviews=reviews,
        businesses=_businesses(4),
        is_synthetic=False,
    )
    v1_units = v1["request_count"] + v1["travel_gap_count"]
    assert v1_units >= 2
    assert scored["interest_count"] == 1


def test_calendar_growth_uses_equal_windows_and_unavailable_without_coverage():
    anchor = datetime(2025, 12, 1, tzinfo=timezone.utc)
    reviews = []
    # Prior 90-day window: 20 reviews, 1 interest hit (5%).
    for i in range(20):
        reviews.append(
            _review(
                i,
                prefix="prior",
                request=i == 0,
                reviewed_at=anchor - timedelta(days=100 + i),
            )
        )
    # Recent 90-day window: 20 reviews, 8 interest hits (40%).
    for i in range(20):
        reviews.append(
            _review(
                i,
                prefix="recent",
                request=i < 8,
                reviewed_at=anchor - timedelta(days=i),
            )
        )
    scored = score_slice_v2(
        industry="coffee_shops",
        reviews=reviews,
        businesses=_businesses(3),
        is_synthetic=False,
    )
    assert scored["growth"]["available"] is True
    assert scored["components"]["demand_growth"] is not None
    assert scored["growth"]["recent_interest_rate"] > scored["growth"]["prior_interest_rate"]
    assert scored["components"]["demand_growth"] > 50

    undated = [_review(i, request=i < 4, reviewed_at=None, prefix="u") for i in range(40)]
    missing = score_slice_v2(
        industry="coffee_shops",
        reviews=undated,
        businesses=_businesses(3),
        is_synthetic=False,
    )
    assert missing["components"]["demand_growth"] is None
    assert "demand_growth" in missing["unavailable_metrics"]
    v1_missing = score_slice_v1(
        industry="coffee_shops",
        reviews=undated,
        businesses=_businesses(3),
        is_synthetic=False,
    )
    assert v1_missing["components"]["demand_growth"] == 40.0


def test_missing_timestamps_and_geo_reduce_v2_confidence():
    dated = _market(80, prefix="dated")
    undated = [_review(i, request=i < 8, reviewed_at=None, lat=None, lng=None, prefix="miss") for i in range(80)]
    good = score_slice_v2(industry="coffee_shops", reviews=dated, businesses=_businesses(4), is_synthetic=False)
    bad = score_slice_v2(industry="coffee_shops", reviews=undated, businesses=_businesses(4), is_synthetic=False)
    assert bad["confidence_score"] < good["confidence_score"]
    assert bad["observation"]["timestamp_coverage"] == 0
    assert any("timestamp" in item.lower() or "Timestamp" in item for item in bad["confidence"]["limitations"])
    v1_bad = score_slice_v1(industry="coffee_shops", reviews=undated, businesses=_businesses(4), is_synthetic=False)
    # v1 freshness stays 1.0 when timestamps are missing; v2 must penalize that gap.
    assert bad["confidence_score"] < v1_bad["confidence_score"]


def test_unavailable_metrics_are_explicit_and_weights_renormalize():
    reviews = [_review(i, request=i < 4, reviewed_at=None, prefix="na") for i in range(40)]
    scored = score_slice_v2(
        industry="coffee_shops",
        reviews=reviews,
        businesses=_businesses(4),
        is_synthetic=False,
        population=None,
    )
    assert scored["components"]["demand_growth"] is None
    assert scored["provider_density"]["providers_per_10k"] is None
    assert scored["provider_density"]["population_status"] == "unavailable"
    assert "demand_growth" in scored["unavailable_metrics"]
    assert "providers_per_10k" in scored["unavailable_metrics"]
    assert scored["active_weights"]["demand_growth"] == 0
    measured = [
        scored["components"][key]
        for key in scored["measured_components"]
        if scored["components"][key] is not None
    ]
    assert measured
    assert abs(sum(scored["active_weights"].values()) - 1.0) < 1e-6
    # No silent 50/100 or 40/100 fill for missing growth.
    assert scored["components"]["demand_growth"] != 40
    assert scored["components"]["demand_growth"] != 50


def test_population_density_changes_supply_when_population_is_supplied():
    reviews = _market(80, prefix="pop")
    sparse = score_slice_v2(
        industry="coffee_shops",
        reviews=reviews,
        businesses=_businesses(2),
        is_synthetic=False,
        population=100_000,
        population_source="test_fixture",
    )
    dense = score_slice_v2(
        industry="coffee_shops",
        reviews=reviews,
        businesses=_businesses(2),
        is_synthetic=False,
        population=10_000,
        population_source="test_fixture",
    )
    assert sparse["provider_density"]["providers_per_10k"] == 0.2
    assert dense["provider_density"]["providers_per_10k"] == 2.0
    assert sparse["components"]["insufficient_supply"] > dense["components"]["insufficient_supply"]
    missing = score_slice_v2(
        industry="coffee_shops",
        reviews=reviews,
        businesses=_businesses(2),
        is_synthetic=False,
    )
    assert missing["provider_density"]["status"] == "unavailable"
    assert missing["explanations"]["insufficient_supply"]["unavailable_fields"] == ["population", "providers_per_10k"]


def test_interest_and_purchasing_demand_are_separated():
    start = datetime(2025, 3, 1, tzinfo=timezone.utc)
    reviews = []
    for i in range(40):
        reviews.append(
            _review(
                i,
                request=i < 8,
                wtp=8 <= i < 12,
                reviewed_at=start + timedelta(days=i),
            )
        )
    scored = score_slice_v2(
        industry="coffee_shops",
        reviews=reviews,
        businesses=_businesses(4),
        is_synthetic=False,
    )
    assert scored["consumer_interest"]["review_count"] == 8
    assert scored["stated_willingness_to_pay"]["review_count"] == 4
    assert scored["consumer_interest"]["observed_rate"] == 0.2
    assert scored["stated_willingness_to_pay"]["observed_rate"] == 0.1
    assert scored["consumer_interest"]["kind"] != scored["stated_willingness_to_pay"]["kind"]
    assert scored["validated_purchasing_demand"]["deprecated"] is True
    assert scored["validated_purchasing_demand"]["alias_of"] == "stated_willingness_to_pay"
    explanation = scored["explanations"]["consumer_demand"]["notes"]
    assert any("willingness-to-pay is excluded" in note.lower() for note in explanation)


def test_profitability_is_estimate_and_excluded_from_measured_opportunity():
    scored = score_slice_v2(
        industry="coffee_shops",
        reviews=_market(80, prefix="p"),
        businesses=_businesses(4),
        is_synthetic=False,
    )
    assert scored["estimates"]["profitability_label"] == "ESTIMATE"
    assert scored["estimates"]["included_in_measured_opportunity"] is False
    assert "estimated_profitability" not in scored["measured_components"]
    assert scored["active_weights"].get("estimated_profitability", 0) in {0, 0.0, None}
    assert scored["explanations"]["estimated_profitability"]["notes"]
    # Measured opportunity should equal the active-weight sum of measured components.
    total = 0.0
    for key, weight in scored["active_weights"].items():
        value = scored["components"][key]
        if value is None:
            assert weight == 0
            continue
        total += value * weight
    assert abs(total - scored["opportunity_score"]) < 0.11


def test_explanations_exist_for_every_score():
    scored = score_slice_v2(
        industry="coffee_shops",
        reviews=_market(50, prefix="ex"),
        businesses=_businesses(4),
        is_synthetic=True,
    )
    for key in [
        "consumer_demand",
        "insufficient_supply",
        "willingness_to_pay",
        "customer_dissatisfaction",
        "demand_growth",
        "estimated_profitability",
        "ease_of_market_entry",
        "opportunity_score",
        "data_confidence",
    ]:
        block = scored["explanations"][key]
        assert block["formula"]
        assert "inputs" in block
        assert block["summary"]


def test_v1_preserved_and_comparison_deltas_available():
    reviews = _market(40, prefix="cmp")
    bundled = score_slice_with_versions(
        industry="coffee_shops",
        reviews=reviews,
        businesses=_businesses(4),
        is_synthetic=True,
        scoring_version="v2",
    )
    v1 = score_slice_v1(
        industry="coffee_shops",
        reviews=reviews,
        businesses=_businesses(4),
        is_synthetic=True,
    )
    assert bundled["scoring_version"] == "v2"
    assert bundled["scoring_v1"]["opportunity_score"] == v1["opportunity_score"]
    assert bundled["scoring_v1"]["components"]["insufficient_supply"] == v1["components"]["insufficient_supply"]
    assert bundled["score_comparison"]["opportunity_score"]["v1"] == v1["opportunity_score"]
    assert bundled["score_comparison"]["components"]["insufficient_supply"]["delta_v2_minus_v1"] is not None
    selected_v1 = score_slice_with_versions(
        industry="coffee_shops",
        reviews=reviews,
        businesses=_businesses(4),
        is_synthetic=True,
        scoring_version="v1",
    )
    assert selected_v1["scoring_version"] == "v1"
    assert selected_v1["opportunity_score"] == v1["opportunity_score"]
    deltas = compare_scores(v1, bundled["scoring_v2"])
    assert "notes" in deltas


def test_analysis_api_defaults_to_v2_and_returns_comparison(client):
    user = register(client, "scorev2@example.com", "Score V2 Org")
    headers = auth_header(user["access_token"])
    demo = client.post("/api/datasets/load-demo", headers=headers)
    assert demo.status_code == 200, demo.text
    res = client.post(
        "/api/analyses",
        headers=headers,
        json={"dataset_id": demo.json()["id"], "city": "San Jose", "industry": "coffee_shops", "radius_miles": 20},
    )
    assert res.status_code == 200, res.text
    results = res.json()["results"]
    assert results["scoring_version"] == "v2"
    top = results["opportunities"][0]
    assert top["scoring_version"] == "v2"
    assert top["score_comparison"]["opportunity_score"]["v1"] is not None
    assert top["score_comparison"]["opportunity_score"]["v2"] is not None
    assert top["explanations"]["opportunity_score"]["formula"]
    assert top["estimates"]["profitability_label"] == "ESTIMATE"
    assert results["market"]["population_status"] == "unavailable"

    v1_res = client.post(
        "/api/analyses",
        headers=headers,
        json={
            "dataset_id": demo.json()["id"],
            "city": "San Jose",
            "industry": "coffee_shops",
            "radius_miles": 20,
            "scoring_version": "v1",
        },
    )
    assert v1_res.status_code == 200, v1_res.text
    v1_top = v1_res.json()["results"]["opportunities"][0]
    assert v1_res.json()["results"]["scoring_version"] == "v1"
    assert v1_top["opportunity_score"] == v1_top["scoring_v1"]["opportunity_score"]


def _zero_signal_market(n: int, prefix: str = "z"):
    start = datetime(2025, 1, 1, tzinfo=timezone.utc)
    return [
        _review(
            i,
            prefix=prefix,
            reviewed_at=start + timedelta(days=i),
            lat=37.33 + (i % 7) * 0.01,
            lng=-121.88 - (i % 5) * 0.01,
        )
        for i in range(n)
    ]


SAMPLE_SIZES = [1, 5, 10, 20, 28, 29, 30, 31, 32, 50, 100, 500, 1000]


def test_zero_signal_scores_have_no_n30_discontinuity():
    scored = {
        n: score_slice_v2(
            industry="coffee_shops",
            reviews=_zero_signal_market(n, prefix=f"z{n}"),
            businesses=_businesses(4),
            is_synthetic=False,
        )
        for n in SAMPLE_SIZES
    }
    # Observed zero-signal scores stay at the floor for every n, including 29 vs 30.
    for n, row in scored.items():
        assert row["components"]["consumer_demand"] == 0.0
        assert row["components"]["insufficient_supply"] == 0.0
        assert row["components"]["willingness_to_pay"] == 0.0
        assert row["components"]["customer_dissatisfaction"] == 0.0
        assert row["rate_estimates"]["interest"]["observed_rate"] == 0.0
    assert scored[29]["opportunity_score"] == scored[30]["opportunity_score"]
    # Estimated rates shrink continuously toward 0 and never jump at 30.
    estimated = [scored[n]["rate_estimates"]["interest"]["estimated_rate"] for n in SAMPLE_SIZES]
    assert estimated == sorted(estimated, reverse=True)
    jump_29_30 = abs(scored[29]["rate_estimates"]["interest"]["estimated_rate"] - scored[30]["rate_estimates"]["interest"]["estimated_rate"])
    jump_28_29 = abs(scored[28]["rate_estimates"]["interest"]["estimated_rate"] - scored[29]["rate_estimates"]["interest"]["estimated_rate"])
    assert jump_29_30 < 0.01
    assert jump_29_30 <= jump_28_29 + 1e-9
    assert scored[1000]["rate_estimates"]["interest"]["estimated_rate"] < scored[30]["rate_estimates"]["interest"]["estimated_rate"]
    assert scored[1000]["rate_estimates"]["interest"]["estimated_rate"] < 0.002


def test_fixed_rate_observed_scores_are_volume_invariant_and_estimates_converge():
    scored = {}
    for n in SAMPLE_SIZES:
        # Keep an exact 10% request rate at every listed size.
        reviews = _market(n, request_rate=0.10, prefix=f"f{n}")
        # _market rounds; rebuild exact counts for sizes not divisible by 10.
        n_req = n // 10
        if n_req / n != 0.10:
            reviews = _zero_signal_market(n, prefix=f"f{n}")
            for i in range(n_req):
                reviews[i]["classification"]["requests"] = [{"kind": "unmet_search", "text": "need more options"}]
        scored[n] = score_slice_v2(
            industry="coffee_shops",
            reviews=reviews,
            businesses=_businesses(4),
            is_synthetic=False,
        )
        assert scored[n]["interest_count"] == n_req
        assert abs(scored[n]["consumer_interest"]["observed_rate"] - (n_req / n)) < 1e-6

    # Observed demand/supply stay rate-normalized. Sizes with identical observed rates match.
    assert scored[10]["components"]["consumer_demand"] == scored[100]["components"]["consumer_demand"]
    assert scored[10]["components"]["insufficient_supply"] == scored[1000]["components"]["insufficient_supply"]
    assert scored[50]["opportunity_score"] == scored[100]["opportunity_score"]

    estimated = [scored[n]["rate_estimates"]["interest"]["estimated_rate"] for n in SAMPLE_SIZES]
    observed = [scored[n]["rate_estimates"]["interest"]["observed_rate"] for n in SAMPLE_SIZES]
    gaps = [abs(e - o) for e, o in zip(estimated, observed)]
    # Larger samples converge toward the observed rate. Integer request counts keep
    # some listed sizes from landing on exactly 10%, so compare shrinkage gaps rather
    # than requiring identical estimated rates at n=29 vs n=30.
    assert gaps[-1] < gaps[0]
    assert gaps[-1] < 0.002
    for n in (28, 29, 30, 31, 32):
        assert abs(scored[n]["rate_estimates"]["interest"]["estimated_rate"] - scored[n]["rate_estimates"]["interest"]["observed_rate"]) < 0.03
    # Exact 10% sizes have no estimated-rate cliff around the old n=30 cutoff.
    exact = {}
    for n in (20, 30, 50):
        reviews = _zero_signal_market(n, prefix=f"exact{n}")
        for i in range(n // 10):
            reviews[i]["classification"]["requests"] = [{"kind": "unmet_search", "text": "need more options"}]
        exact[n] = score_slice_v2(
            industry="coffee_shops",
            reviews=reviews,
            businesses=_businesses(4),
            is_synthetic=False,
        )
        assert exact[n]["consumer_interest"]["observed_rate"] == 0.1
    assert abs(exact[20]["rate_estimates"]["interest"]["estimated_rate"] - exact[30]["rate_estimates"]["interest"]["estimated_rate"]) < 0.01
    assert abs(exact[30]["rate_estimates"]["interest"]["estimated_rate"] - exact[50]["rate_estimates"]["interest"]["estimated_rate"]) < 0.01
    assert scored[1000]["confidence_score"] > scored[10]["confidence_score"]


def test_evidence_tiers_and_unavailable_transaction_categories():
    start = datetime(2025, 4, 1, tzinfo=timezone.utc)
    reviews = []
    for i in range(40):
        reviews.append(
            _review(
                i,
                request=i < 8,
                wtp=8 <= i < 12,
                intent="high" if i < 8 else "low",
                reviewed_at=start + timedelta(days=i),
            )
        )
        if i < 8:
            reviews[-1]["classification"]["requests"] = [{"kind": "unmet_search", "text": "looking for a late option"}]
    scored = score_slice_v2(
        industry="coffee_shops",
        reviews=reviews,
        businesses=_businesses(4),
        is_synthetic=False,
    )
    tiers = {row["key"]: row for row in scored["evidence_tiers"]}
    assert list(tiers) == [
        "general_consumer_interest",
        "explicit_customer_requests",
        "active_purchasing_searches",
        "stated_willingness_to_pay",
        "quote_requests",
        "financial_commitments",
        "verified_transactions",
        "repeat_transactions",
    ]
    assert tiers["general_consumer_interest"]["status"] == "measured"
    assert tiers["explicit_customer_requests"]["review_count"] == 8
    assert tiers["active_purchasing_searches"]["review_count"] == 8
    assert tiers["stated_willingness_to_pay"]["review_count"] == 4
    for key in ["quote_requests", "financial_commitments", "verified_transactions", "repeat_transactions"]:
        assert tiers[key]["status"] == "unavailable"
        assert tiers[key]["review_count"] is None
        assert tiers[key]["observed_rate"] is None
    assert scored["transaction_validated_purchasing"]["validated"] is False
    assert scored["stated_willingness_to_pay"]["transaction_validated"] is False
    assert scored["provider_density"]["scarcity_threshold_status"] == "uncalibrated_planning_assumption"
    assert "uncalibrated planning assumption" in scored["provider_density"]["scarcity_threshold_note"]
    assert "uncalibrated planning assumption" in scored["explanations"]["insufficient_supply"]["inputs"]["scarcity_threshold_note"]


def _valid_transaction(**overrides):
    record = {
        "verified": True,
        "provenance_source": "pos_export",
        "transaction_id": "txn-100",
    }
    record.update(overrides)
    return record


def _valid_repeat(**overrides):
    record = _valid_transaction(transaction_id="txn-200", repeat_count=3)
    record.update(overrides)
    return record


def test_transaction_fields_can_validate_purchasing_when_present():
    start = datetime(2025, 5, 1, tzinfo=timezone.utc)
    reviews = [_review(i, reviewed_at=start + timedelta(days=i)) for i in range(20)]
    reviews[0]["verified_transaction"] = _valid_transaction()
    reviews[1]["repeat_transaction"] = _valid_repeat()
    scored = score_slice_v2(
        industry="coffee_shops",
        reviews=reviews,
        businesses=_businesses(3),
        is_synthetic=False,
    )
    tiers = {row["key"]: row for row in scored["evidence_tiers"]}
    assert tiers["verified_transactions"]["status"] == "measured"
    assert tiers["verified_transactions"]["review_count"] == 1
    assert tiers["repeat_transactions"]["review_count"] == 1
    assert scored["transaction_validated_purchasing"]["validated"] is True
    # Intent/WTP alone still cannot validate a purchase.
    wtp_only = [_review(i, wtp=True, intent="high", reviewed_at=start + timedelta(days=i)) for i in range(20)]
    stated = score_slice_v2(
        industry="coffee_shops",
        reviews=wtp_only,
        businesses=_businesses(3),
        is_synthetic=False,
    )
    assert stated["transaction_validated_purchasing"]["validated"] is False
    assert stated["stated_willingness_to_pay"]["review_count"] == 20


def test_malformed_and_string_encoded_transaction_evidence_is_rejected():
    start = datetime(2025, 6, 1, tzinfo=timezone.utc)
    rejected_values = [
        "false",
        "False",
        "0",
        "no",
        "No",
        "",
        "null",
        "none",
        "   ",
        "yes",
        "true",
        "True",
        0,
        1,
        False,
        True,
        None,
        [],
        {"verified": True},
        {"verified": "true", "provenance_source": "pos_export", "transaction_id": "txn-1"},
        {"verified": True, "provenance_source": "false", "transaction_id": "txn-1"},
        {"verified": True, "provenance_source": "pos_export", "transaction_id": ""},
        {"verified": True, "provenance_source": "   ", "transaction_id": "txn-1"},
    ]
    for value in rejected_values:
        reviews = [_review(i, reviewed_at=start + timedelta(days=i)) for i in range(12)]
        reviews[0]["verified_transaction"] = value
        reviews[1]["repeat_transaction"] = value
        reviews[2]["financial_commitment"] = value
        reviews[3]["quote_request"] = value
        reviews[4]["classification"]["verified_transaction"] = True
        reviews[4]["classification"]["repeat_transaction"] = True
        reviews[4]["text"] = "I bought this twice and paid in full."
        scored = score_slice_v2(
            industry="coffee_shops",
            reviews=reviews,
            businesses=_businesses(3),
            is_synthetic=False,
        )
        tiers = {row["key"]: row for row in scored["evidence_tiers"]}
        assert scored["transaction_validated_purchasing"]["validated"] is False
        for key in ["quote_requests", "financial_commitments", "verified_transactions", "repeat_transactions"]:
            if isinstance(value, dict):
                # A structured but incomplete record can mark the tier collected,
                # but it still must not count as validated evidence.
                assert tiers[key]["review_count"] in {0, None}
            else:
                assert tiers[key]["status"] == "unavailable"
                assert tiers[key]["review_count"] is None
            assert tiers[key]["observed_rate"] in {0, 0.0, None}

    # Repeat records also need an integer repeat_count >= 2.
    reviews = [_review(i, reviewed_at=start + timedelta(days=i)) for i in range(12)]
    reviews[0]["repeat_transaction"] = _valid_transaction(repeat_count="3")
    scored = score_slice_v2(
        industry="coffee_shops",
        reviews=reviews,
        businesses=_businesses(3),
        is_synthetic=False,
    )
    assert scored["transaction_validated_purchasing"]["validated"] is False
    assert {row["key"]: row for row in scored["evidence_tiers"]}["repeat_transactions"]["review_count"] == 0
