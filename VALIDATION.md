# Validation

## Rule

Metrics below were produced by running:

```bash
cd backend
PYTHONPATH=. python scripts/evaluate_classifier.py
```

They are **measured**, not estimated. They apply only to the synthetic holdout described here.

Scoring-method regression results below were produced by `pytest` in `backend/tests/test_scoring_v2.py`. They test mathematical properties of the engines. They are not real-world outcome validation.

## Test dataset methodology

- File: `backend/data/holdout_labeled.json`
- 40 hand-labeled review snippets
- Labels: complaint, request, willingness to pay, travel gap (`travel_minutes >= 20`), negative sentiment
- Written independently of the seed generator
- Synthetic benchmark, not real consumer reviews
- Provider under test: `deterministic-lexicon-v1`

This holdout is small. It is a development check, not a claim of real-world accuracy.

## Measured classifier results (40 examples)

Command output metrics:

| Label | TP | FP | FN | TN | Precision | Recall | FPR | Accuracy | F1 |
|-------|----|----|----|----|-----------|--------|-----|----------|----|
| complaint | 15 | 0 | 2 | 23 | 1.0000 | 0.8824 | 0.0000 | 0.9500 | 0.9375 |
| request | 9 | 1 | 0 | 30 | 0.9000 | 1.0000 | 0.0323 | 0.9750 | 0.9474 |
| wtp | 5 | 0 | 0 | 35 | 1.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |
| travel_gap | 3 | 0 | 0 | 37 | 1.0000 | 1.0000 | 0.0000 | 1.0000 | 1.0000 |
| negative | 19 | 3 | 0 | 18 | 0.8636 | 1.0000 | 0.1429 | 0.9250 | 0.9268 |

## Known classifier failure cases (observed on this holdout)

| ID | Text | Error |
|----|------|-------|
| h01 | "I have to drive 30 minutes every weekend just to find a decent late-night dessert place." | Request false positive: `late-night` matches the hours-request pattern. |
| h03 | "I wish they stayed open late. I would pay extra for evening hours." | Negative false positive: rating 3 plus request language scored as negative. |
| h08 | "Please stay open later. Families here need a late-night dessert option." | Negative false positive. |
| h10 | "It was fine. Nothing special but nothing terrible either." | Negative false positive: token `terrible` fires even in a negated phrase. |
| h17 | "Happy to pay a bit more if they actually call back." | Complaint false negative: `call back` is not the same pattern as `never called` / `didn't call back`. |
| h34 | "Hard to find anyone nearby who does HVAC repair." | Complaint false negative: availability patterns match `couldn't find` / `have to drive` / `no … nearby`, but not the phrase `hard to find`. |

## Scoring v1 methodological flaw (reproduced)

Independent review reported that two simulated markets with identical provider counts and identical 10% request rates received insufficient-supply scores of 18/100 and 72/100 because one dataset contained four times as many reviews.

`backend/tests/test_scoring_v2.py::test_v1_four_x_volume_inflates_insufficient_supply` reproduces that result on a controlled fixture:

| Fixture | n | requests | providers | request rate | v1 insufficient supply |
|---------|---|----------|-----------|--------------|------------------------|
| 1× | 40 | 4 | 4 | 10% | 18.0 |
| 4× | 160 | 16 | 4 | 10% | 72.0 |

v1 demand is already rate-based on this fixture (14.0 both sides). The distortion is concentrated in insufficient supply, which uses raw request counts.

## Scoring v2 regression verification

The same fixture under Scoring v2:

| Metric | 1× n=40 | 4× n=160 |
|--------|---------|----------|
| Consumer demand | 14.0 | 14.0 |
| Insufficient supply | 19.7 | 19.7 |
| Measured opportunity | 12.2 | 12.2 |
| Confidence | 48.1 | 62.0 |

v2 keeps demand, insufficient supply, and opportunity invariant when rates and provider counts are identical. Confidence rises with sample size.

Additional automated checks in `test_scoring_v2.py`:
- overlapping multi-label reviews count as one interest unit
- growth uses equal 90-day calendar windows and is unavailable without coverage
- missing timestamps or coordinates reduce v2 confidence
- missing growth/population stay `null` / unavailable; weights renormalize
- supplied population changes providers-per-10k and insufficient supply
- consumer interest is separated from stated willingness-to-pay
- continuous shrinkage has no n=30 cliff; estimated rates converge toward observed rates
- eight evidence tiers are present; quote, commitment, and transaction tiers stay unavailable unless those fields exist
- malformed, string-encoded, bare-boolean, missing, and classification-only transaction values cannot validate purchasing
- only structured provenance-backed transaction records qualify as transaction-validated
- the 8/10k scarcity threshold is flagged as an uncalibrated planning assumption
- profitability is labeled ESTIMATE and excluded from the measured opportunity score
- every score returns a structured explanation
- v1 remains callable and comparison deltas are returned
- analysis API defaults to v2 and can still select v1

These tests verify internal consistency. They do not prove that a high opportunity score predicts a successful opening.

## Statistical limitations

- Classifier holdout n=40 is too small for tight confidence intervals.
- Labels were created by the development agent, not by independent annotators.
- Holdout language overlaps the lexicon domain, so scores are optimistic relative to messy real reviews.
- No inter-annotator agreement was measured.
- Opportunity scores have not been validated against business openings, revenue, or survival.
- WTP and travel-gap perfect scores reflect a tiny positive class (5 and 3 examples).
- Scoring v2 continuous shrinkage uses documented priors and strength 12; those priors are planning choices, not fitted posteriors from real markets.
- Measured scores use observed rates. Estimated rates are reported separately and converge to observed rates as \(n\) grows.
- The old `n < 30` switch created a score cliff at 30. That cutoff is removed.
- Providers-per-10k requires a real population. Until live geographic data is integrated, density is usually unavailable and the flagged provider-count fallback is used.
- The scarcity reference of 8 providers per 10,000 residents is an uncalibrated planning assumption pending industry-specific validation. Coffee shops, auto repair, and specialty wellness need different benchmarks.
- Review text can support interest, requests, searches, and stated WTP. It cannot validate quotes, financial commitments, or completed transactions.
- Transaction validation requires a structured record with boolean `verified is True`, a real provenance source, and a transaction ID. Truthy strings and bare booleans are rejected.
- Calendar growth needs two populated 90-day windows. Sparse or undated imports correctly return unavailable growth rather than a guessed trend.
- Review samples are not probability samples of residents. A 10% request rate in reviews is not a 10% population incidence rate.
- Synthetic demonstration data cannot support real-world certainty; v2 retains a synthetic confidence discount.

## Plans for real-world validation

1. Obtain a licensed or first-party review sample with founder authorization.
2. Have two humans label a 200+ review holdout.
3. Re-run `scripts/evaluate_classifier.py` without changing labels after seeing predictions.
4. Compare opportunity ranks with a pre-registered set of local outcomes.
5. Benchmark deterministic vs OpenAI/xAI providers only after credentials and evaluation budget are authorized.
6. Track calibration of confidence scores against later human review.
7. Recompute v2 insufficient supply with licensed population denominators once live geographic intelligence is reviewed and authorized.

Until those steps happen, treat classifier metrics as development measurements on synthetic text.

## Phase 2B real-demand verification (2026-12-23)

Commands:

```bash
cd backend
PYTHONPATH=. python scripts/fetch_real_demand_sj.py
pytest -q
python -m app.cli research --location "San Jose, CA" --radius 15 --industry any --budget 100000 --opportunities 5 --output pdf
```

Measured live extracts:

| Source | Count |
|--------|-------|
| San Jose 2026 311 rows | 327,895 |
| San Jose active building permits | 17,168 |
| ACS San Jose households | 328,550 |
| Overture San Jose places with websites | 8,042 of 12,109 |
| Public homepages audited | 50 |
| robots.txt disallows honored | 3 |
| Booking/ordering signal published after stricter matching | 24 |

Commercial CLI result: `data_origin=real_public`, `synthetic_records=0`, `cost_usd=0.0`, 12 report sections. Review sample size is 0 because no authorized customer reviews were supplied. Scoring v2 therefore leaves review-derived demand, willingness-to-pay, dissatisfaction, and growth unavailable. Commercial opportunity ranking is withheld (`ranking_eligibility=ineligible_missing_consumer_demand`). Supply and ease-of-entry observations are published only as preliminary hypotheses.

Radius population uses the Phase 2A ZCTA-centroid methodology and is not the citywide San Jose ACS count. Website audits emit observation states and do not treat undetected booking or hours as confirmed missing capabilities. Snapshot and research coverage counts use the same aggregate-statistics definition.

## Live geographic verification (2026-12-22)

Command:

```bash
cd backend
PYTHONPATH=. python scripts/fetch_live_geo.py
pytest -q tests/test_live_geo.py
```

The fetch wrote `backend/data/live_geo/` from live public endpoints. Measured snapshot counts:

| Artifact | Count |
|----------|-------|
| Catalog cities | 8 |
| Industry-city stats | 80 |
| Overture mapped competitors | 20,256 |
| City boundaries | 8 |
| Catalog ZIP boundaries | 25 |
| Overture places scanned in the Bay Area bbox | 120,740 |

San Jose ACS 2020-2024 checks from the cached snapshot:

- population 990,138
- median household income $146,427
- median age 38.2
- land area 177.943 sq mi
- population density 5,564.35 residents / sq mi
- mapped Overture businesses 12,109
- San Jose mobile detailing: broad mapped providers and a smaller qualified direct-competitor count after car washes are excluded from the direct class
- San Jose ice cream and dessert: bakeries remain in the broad mapped count and are classified as close substitutes

Review refinements added competitor relationship labels, scoped geography, and data-quality metrics. Regression coverage lives in `backend/tests/test_live_geo.py`.

### Phase 2C evidence sufficiency

Industry-specific ranking, transaction verification, recursive PII redaction, and graduated sufficiency levels are covered by `backend/tests/test_consumer_demand.py`. The sufficiency thresholds in `backend/app/demand/sufficiency.py` are **uncalibrated until validated against real outcomes**. They are development gates, not measured predictive accuracy.

These geographic figures are measured public-data extracts. They are not review-derived demand scores.

### Geographic limitations

- ACS 5-year vintages overlap, so population growth is a vintage comparison, not a one-year growth rate.
- ACS income for Saratoga is top-coded at $250,001.
- CBP/ZBP 2023 count employer establishments only; 2024 CBP was not published as of this run.
- Catalog ZIP lists are incomplete for some cities; city supply counts use TIGER polygons and Overture points.
- Overture Places can include duplicates or miscategorized records. The snapshot keeps confidence >= 0.5 and open or unknown operating status.
- Cupertino and Saratoga had zero Overture `pet_groomer` matches after polygon assignment.
- Geographic metrics do not validate opportunity scores against real business outcomes.
Until those steps happen, treat classifier metrics as development measurements on synthetic text, and treat opportunity scores as structured summaries of the available review slice.
- Radius population uses catalog ZCTA centroid aggregation and is labeled estimated.
- ZIP population uses 2020 Census ZCTA counts, not ACS city estimates.
- Duplicate detection is a name-plus-proximity heuristic and does not delete records.
