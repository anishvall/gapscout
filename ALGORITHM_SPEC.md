# Algorithm specification — Market Opportunity Score

Implementations:

- Scoring v1 (preserved): `backend/app/intelligence/scoring.py`
- Scoring v2 (default): `backend/app/intelligence/scoring_v2.py`
- Side-by-side runner: `backend/app/intelligence/engine.py`
- Classifier: `backend/app/intelligence/classifier.py`

All scores are computed from classified review records. The engine does not invent review counts, demand, population, or financials.

Scoring v2 is the default engine. Scoring v1 remains runnable for comparison and is not modified.

## 1. Founder weights

| Component | Symbol | Weight | v2 role |
|-----------|--------|--------|---------|
| Consumer demand | \(D\) | 0.25 | Measured consumer interest |
| Insufficient supply | \(S\) | 0.20 | Measured, rate-normalized |
| Willingness to pay | \(W\) | 0.15 | Validated purchasing demand |
| Customer dissatisfaction | \(U\) | 0.15 | Measured, one unit per review |
| Demand growth | \(G\) | 0.10 | Measured only on comparable calendar windows |
| Estimated profitability | \(P\) | 0.10 | **ESTIMATE**; excluded from v2 measured opportunity |
| Ease of market entry | \(E\) | 0.05 | Catalog planning factor |

Weights sum to 1.00. They are the founder's initial weights and have not yet been empirically re-fit.

## 2. Slice definition

A scoring slice is the set of reviews \(R\) and businesses \(B\) that match the analysis filters (organization, dataset, city/ZIP/radius, industry).

Let:
- \(n = |R|\) sample size
- \(b = |B|\) competitor/business count
- \(n_{req}\) = reviews with at least one extracted request
- \(n_{trav}\) = reviews with `travel_minutes >= 20`
- \(n_{intent}\) = reviews with `purchase_intent == "high"`
- \(n_{wtp}\) = reviews with willingness-to-pay language
- \(n_{neg}\) = reviews with sentiment `negative`
- \(n_{comp}\) = reviews with at least one complaint
- \(n_{price}\) = reviews with a pricing complaint
- \(pop\) = supplied population, or unavailable

Source of each count: `ReviewClassification` rows produced by the NLP provider.

---

# Scoring v1 (preserved)

v1 remains the original engine so reviewers can reproduce historical scores.

## 3. v1 component formulas

All components are clamped to \([0, 100]\) by \(\mathrm{clamp}(x) = \min(100, \max(0, x))\).

### Consumer demand

\[
demand\_rate = \frac{n_{req} + n_{trav} + 0.5 \cdot n_{intent}}{\max(n, 1)}
\]
\[
D = \mathrm{clamp}(demand\_rate \cdot 140)
\]

Complaint volume is not an input to \(D\). A single review can contribute more than one demand unit when request, travel, and intent overlap.

### Insufficient supply

\[
supply\_gap = \frac{n_{req} + n_{trav}}{\max(b, 1)}
\]
\[
S = \mathrm{clamp}\big(\min(100, supply\_gap \cdot 18 + [12 \text{ if } b \le 3 \text{ else } 0])\big)
\]

This formula uses **raw request counts**. Holding the request rate and provider count fixed, multiplying review volume multiplies \(S\). Independent review reproduced this flaw: two markets with 4 providers and a 10% request rate scored \(S=18\) at \(n=40\) and \(S=72\) at \(n=160\).

### Willingness to pay

\[
W = \mathrm{clamp}\left(\frac{n_{wtp}}{\max(n, 1)} \cdot 220\right)
\]

### Customer dissatisfaction

\[
U = \mathrm{clamp}\left(\frac{n_{neg} + n_{comp}}{\max(2n, 1)} \cdot 160\right)
\]

### Demand growth

Reviews with timestamps are sorted and split into older and newer halves.

\[
r(X) = \frac{|\{reviews in X with a request or any travel\_minutes\}|}{|X|}
\]

If fewer than 8 dated reviews: \(G = 40\) (unknown growth is filled with a midpoint default).

If \(r(older) = 0\): \(G = 55\) if \(r(newer) > 0\), else \(40\).

Otherwise:

\[
change = \frac{r(newer) - r(older)}{\max(r(older), 0.05)}, \quad G = \mathrm{clamp}(50 + 40 \cdot change)
\]

### Estimated profitability (simulated functionality)

Industry catalog supplies `owner_earnings_high`. If missing, base = 55.

\[
base = \min(80, 35 + owner\_earnings\_high / 5000)
\]
\[
P = \mathrm{clamp}\left(base + 30 \cdot \frac{n_{wtp}}{\max(n,1)} - 10 \cdot \frac{n_{price}}{\max(n,1)}\right)
\]

v1 includes \(P\) in the opportunity score.

### Ease of market entry

`capital_intensity` comes from the industry catalog (default 0.5).

\[
E = \mathrm{clamp}(100 - 70 \cdot capital\_intensity - 2.5 \cdot \min(b, 12))
\]

## 4. v1 opportunity score and sample-size shrinkage

\[
raw = 0.25D + 0.20S + 0.15W + 0.15U + 0.10G + 0.10P + 0.05E
\]
\[
shrink = \min(1, n / 80)
\]
\[
opportunity = \mathrm{clamp}(50 + (raw - 50) \cdot shrink)
\]

## 5. v1 sub-metrics

\[
market\_saturation = \mathrm{clamp}(\min(100, 12b + 0.4 \cdot n / \max(b,1)))
\]
\[
competitor\_vulnerability = \mathrm{clamp}(130 \cdot n_{comp} / \max(n,1))
\]
\[
customer\_frustration\_index = \mathrm{clamp}(140 \cdot n_{neg} / \max(n,1))
\]
\[
unmet\_demand\_index = \mathrm{clamp}(180 \cdot (n_{req} + n_{trav}) / \max(n,1))
\]

## 6. v1 data confidence

\[
size\_factor = \min(1, n / 200)
\]
\[
diversity = \min(1, b / 4)
\]

Freshness from newest review age:
- \(\le 180\) days: 1.0
- \(> 180\): 0.9
- \(> 365\): 0.75
- \(> 730\): 0.55
- missing timestamp: 1.0

\[
dup\_penalty = \max(0, 1 - duplicate\_rate)
\]
\[
raw\_conf = 100 \cdot (0.5 \cdot size\_factor + 0.2 \cdot diversity + 0.2 \cdot freshness + 0.1 \cdot dup\_penalty)
\]

If the dataset is synthetic: \(raw\_conf \leftarrow 0.72 \cdot raw\_conf\).

## 7. v1 missing-data handling

- Missing rating: sentiment uses lexicon only.
- Missing timestamp: review is excluded from growth halves; freshness stays 1.0 if no dated review exists.
- Missing lat/lng: city/ZIP centroid is assigned during ingest when the city is in the Bay Area catalog.
- Missing industry: ingest defaults to `restaurants` after normalization failure.
- Empty slice: analysis still completes; limitations state that no reviews matched.
- Unknown growth: \(G = 40\).

## 8. Bias mitigation

- Deduplication by content hash before scoring.
- Sample-size shrinkage toward 50.
- Confidence rises with sample size and business diversity.
- Synthetic data confidence discount of 0.72.
- Complaint volume is excluded from the demand component.
- Duplicate-rate penalty in confidence.
- Limitations always state that complaints are not proof of demand.

Not yet implemented in the scoring formulas: fake-review detection, census population normalization, income adjustment, seasonality models.

## 8a. Real geographic inputs now available

Phase 2A adds real public geographic intelligence without changing the original scoring formulas. Analysis results now include a separate `geographic_intelligence` object with:

- ACS population, median household income, median age, and age brackets
- population growth from the 2019-2023 ACS 5-year vintage to the 2020-2024 vintage
- TIGER/Gazetteer area, population density, and city/ZIP boundaries
- Overture competitor counts, business density, and businesses per 10,000 residents
- CBP county and ZBP catalog-ZIP establishment counts by NAICS

These inputs are labeled `data_origin: "real_public"`. Opportunity scores on this branch still come from the selected review dataset. The scoring engine is preserved so a later scoring revision can consume the real density inputs without mixing synthetic reviews into Census or Overture records.

## 9. Filters

An opportunity is kept after ranking filters when:
- `startup_cost_low <= budget` (if budget provided)
- `owner_earnings_high >= min_earnings` (if provided)
- `typical_employees <= max_employees` (if provided)

If filters eliminate every industry, the unfiltered ranked list is returned and `matched_after_filters` records the miss.

## 10. Worked numeric example
## 8. v1 worked numeric example

Illustrative slice (not a live measurement): \(n=100\), \(b=4\), \(n_{req}=20\), \(n_{trav}=10\), \(n_{intent}=30\), \(n_{wtp}=8\), \(n_{neg}=25\), \(n_{comp}=22\), \(n_{price}=5\), coffee shop (`owner_earnings_high=140000`, `capital_intensity=0.55`), duplicate_rate=0, synthetic=false, newest review fresh, growth unknown so \(G=40\).

- \(demand\_rate = (20+10+15)/100 = 0.45\), \(D = 63.0\)
- \(supply\_gap = 30/4 = 7.5\), \(S = \min(100, 135) = 100\)
- \(W = 17.6\)
- \(U = (25+22)/200 \cdot 160 = 37.6\)
- \(G = 40\)
- \(base = \min(80, 35+28) = 63\), \(P = 63 + 2.4 - 0.5 = 64.9\)
- \(E = 100 - 38.5 - 10 = 51.5\)
- \(raw = 0.25\cdot63 + 0.20\cdot100 + 0.15\cdot17.6 + 0.15\cdot37.6 + 0.10\cdot40 + 0.10\cdot64.9 + 0.05\cdot51.5 = 61.145\)
- \(n=100 > 80\), so shrink = 1, opportunity \(\approx 61.1\)

---

# Scoring v2 (default)

v2 corrects the volume, overlap, missing-data, growth, confidence, and profitability issues identified in independent review.

## 9. Per-review signal units

Each review contributes **at most one unit** to each construct:

| Construct | Review counts as 1 when |
|-----------|-------------------------|
| Consumer interest | request **or** travel \(\ge 20\) **or** stated high intent |
| Validated purchasing demand | explicit willingness-to-pay language |
| Dissatisfaction | negative sentiment **or** at least one complaint |

A review tagged complaint + request + negative + WTP contributes:
- 1 interest unit
- 1 purchasing unit
- 1 dissatisfaction unit

It does **not** contribute 3–4 independent demand units.

Classifier `purchase_intent == "high"` is correlated with requests, so v2 reports high intent with consumer interest. Explicit WTP is **stated willingness to pay**, not transaction-validated purchasing demand.

## 10. Observed rates and continuous shrinkage

Independent review found a discontinuity at the old `n < 30` cutoff. Two otherwise identical zero-signal slices scored opportunity 7.4 at \(n=29\) and 3.2 at \(n=30\).

v2 now separates two rates for every \(n \ge 1\):

\[
observed\_rate = k / n
\]
\[
estimated\_rate = \frac{k + p \cdot 12}{n + 12}
\]

Priors: interest \(p=0.08\), stated WTP \(p=0.04\), dissatisfaction \(p=0.20\).

Measured component scores use **observed** rates. That keeps pure volume scaling from changing demand or insufficient supply, and it removes the \(n=30\) cliff.

Estimated rates are continuous posterior means. There is no sample-size switch. As \(n\) grows, the shrinkage weight \(12/(n+12)\) falls and `estimated_rate` converges to `observed_rate`.

Tradeoff: small samples still publish a shrunk estimate for uncertainty review, but the measured opportunity score follows the observed slice rate. Confidence, not a discontinuous score jump, carries sample-size uncertainty.

If \(n=0\), rates and measured scores are unavailable.

## 10a. Eight-tier demand and purchasing evidence

| Tier | Key | Current review pipeline |
|------|-----|-------------------------|
| 1 | `general_consumer_interest` | Measured from request, travel gap, or high stated intent |
| 2 | `explicit_customer_requests` | Measured from extracted requests |
| 3 | `active_purchasing_searches` | Measured from `unmet_search` requests |
| 4 | `stated_willingness_to_pay` | Measured from explicit WTP language |
| 5 | `quote_requests` | Unavailable unless a structured, provenance-backed quote record is supplied |
| 6 | `financial_commitments` | Unavailable unless a structured, provenance-backed commitment record is supplied |
| 7 | `verified_transactions` | Unavailable unless a structured, provenance-backed transaction record is supplied |
| 8 | `repeat_transactions` | Unavailable unless a structured repeat-transaction record with `repeat_count >= 2` is supplied |

Unavailable tiers are `null` / `unavailable`, never `0` pretending to be a measured absence. Purchasing is transaction-validated only when a structured verified or repeat transaction record is present.

Phase 2B commercial San Jose research currently has no authorized customer reviews. In that slice, Scoring v2 leaves review-derived tiers unavailable. Civic 311 requests, ACS household indicators, permits, business-formation statistics, and public website service-availability observations are reported as separate evidence classes. They are never mapped onto customer-review tiers or verified-transaction tiers.

Commercial opportunity ranking is eligible only when consumer-demand evidence is measured. Ease-of-entry or supply-only components cannot produce a commercially actionable opportunity score. When ranking is withheld, outputs set `ranking_eligibility` to `ineligible_missing_consumer_demand`, leave `commercial_opportunity_score` null, and publish preliminary hypotheses separately from the evidence-backed ranking block.

A qualifying transaction record must contain:
- `verified is True` (the actual boolean, not a string or integer)
- a non-empty `provenance_source` that is not a rejected token such as `"false"`, `"0"`, `"no"`, `"null"`, or whitespace
- a non-empty `transaction_id`

Bare booleans, string-encoded flags (`"false"`, `"False"`, `"0"`, `"no"`, `"yes"`, `"true"`), missing values, and NLP classification fields cannot establish a verified purchase. Ordinary review text is never treated as transaction evidence. Repeat transactions additionally require an integer `repeat_count >= 2`.

`validated_purchasing_demand` remains as a deprecated alias of `stated_willingness_to_pay`.

## 11. v2 component formulas

### Consumer demand / interest

\[
interest\_rate = n_{interest} / n
\]
\[
D = \mathrm{clamp}(interest\_rate \cdot 140)
\]

WTP is excluded from \(D\). The corresponding estimated interest rate is reported separately.

### Stated willingness to pay

\[
stated\_wtp\_rate = n_{wtp} / n
\]
\[
W = \mathrm{clamp}(stated\_wtp\_rate \cdot 220)
\]

This is tier 4 evidence. It is not a verified transaction.

### Customer dissatisfaction

\[
dissatisfaction\_rate = n_{dissat} / n
\]
\[
U = \mathrm{clamp}(dissatisfaction\_rate \cdot 140)
\]

### Population-adjusted provider density

If population \(pop > 0\) is supplied:

\[
providers\_per\_10k = 10000 \cdot b / pop
\]
\[
scarcity = \mathrm{clamp}(100 \cdot \max(0, 1 - providers\_per\_10k / 8))
\]

The constant 8 providers per 10,000 residents is an **uncalibrated planning assumption pending industry-specific validation**. It maps scarcity to 0 when density reaches that reference. It is not a census statistic. Coffee shops, automotive repair, and specialty wellness require different provider-density benchmarks. Score metadata and explanations carry `scarcity_threshold_status = uncalibrated_planning_assumption`.

If population is missing:
- `providers_per_10k` = unavailable
- `population_status` = `unavailable`
- no fabricated census default is substituted

### Insufficient supply

When population is supplied:

\[
S = \mathrm{clamp}(0.65 \cdot \mathrm{clamp}(interest\_rate \cdot 200) + 0.35 \cdot scarcity)
\]

When population is unavailable, v2 uses a flagged fallback that still depends on **rates**, not raw request counts:

\[
provider\_relief = \min(1, b / 12)
\]
\[
S = \mathrm{clamp}(interest\_rate \cdot 200 \cdot (1.15 - 0.50 \cdot provider\_relief))
\]

Holding interest rate and provider count fixed, \(S\) is invariant to multiplying review volume.

### Demand growth on comparable calendar windows

v2 does not split dated reviews into count halves.

1. Require timestamp coverage \(\ge 50\%\).
2. Anchor on the newest dated review.
3. Compare the most recent 90-day window with the immediately preceding 90-day window.
4. Require at least 8 dated reviews in **each** window.

If any gate fails, \(G\) is `null` / unavailable. v2 does not substitute 40 or 50.

Otherwise:

\[
G = \mathrm{clamp}(50 + 200 \cdot (recent\_interest\_rate - prior\_interest\_rate))
\]

### Estimated profitability

Same planning formula as v1, labeled `ESTIMATE`. v2 reports \(P\) and **excludes it from the measured opportunity score**.

### Ease of market entry

Same catalog formula as v1. Labeled as a planning factor, not measured consumer demand.

## 12. Unavailable metrics and weight renormalization

Measured v2 components are \(D, S, W, U, G, E\).

If a measured component is unavailable, it is omitted. Remaining founder weights are renormalized to sum to 1:

\[
w'_k = \frac{w_k}{\sum_{j \in available} w_j}
\]
\[
opportunity_{measured} = \mathrm{clamp}\left(\sum_{k \in available} w'_k \cdot component_k\right)
\]

v2 does **not** shrink the opportunity score toward 50 by sample size. Sample size changes confidence.

No silent numeric default is used for a missing dimension.

## 13. v2 data confidence

v2 confidence penalizes missing timestamps, missing or coarse geography, short observation spans, small samples, unavailable metrics, duplicates, and synthetic data.

\[
size\_factor = \min(1, n/200),\quad
diversity = \min(1, b/4)
\]
\[
ts\_factor = timestamp\_coverage
\]
\[
geo\_factor = geo\_coverage \cdot (0.65 \text{ if coarse/imputed else } 1)
\]
\[
span\_factor = \min(1, span\_days / 90) \text{ or } 0 \text{ if unknown}
\]

Freshness matches v1 when a newest timestamp exists. If no timestamp exists, freshness = 0.55.

\[
raw = 100 \cdot (0.34\cdot size + 0.12\cdot diversity + 0.16\cdot ts + 0.12\cdot geo + 0.10\cdot span + 0.10\cdot freshness + 0.06\cdot dup)
\]

Then apply an unavailable-metric penalty of \(0.05\) per unavailable item, capped at \(0.25\). Synthetic data multiplies confidence by \(0.72\).

Larger samples with the same rates raise confidence and leave demand/supply scores unchanged.

## 14. Explanations

Every v2 sub-score and the composite return a structured explanation containing:
- formula
- inputs
- normalized rates
- active weights
- penalties
- unavailable fields
- supporting review IDs
- a human-readable summary

## 15. v1 vs v2 comparison contract

`score_slice_with_versions` always computes both engines. Analysis results include:
- displayed engine (`scoring_version`, default `v2`)
- `scoring_v1` and `scoring_v2` compact payloads
- `score_comparison` deltas (`v2 - v1`)

API: `POST /api/analyses` accepts `scoring_version` (`v1` or `v2`) and optional `population`.
UI: analysis detail can switch Scoring v2, Scoring v1, or v1 vs v2.

## 16. Worked v1 vs v2 comparison — 4× volume invariance

Fixture, not a live market:
- 4 providers
- 10% request rate
- no travel, WTP, complaints, or population
- timestamps spanning 180 days
- synthetic = true
- Market A: \(n=40\), 4 requests
- Market B: \(n=160\), 16 requests

Measured results from the engines:

| Metric | v1 \(n=40\) | v1 \(n=160\) | v2 \(n=40\) | v2 \(n=160\) |
|--------|-------------|--------------|-------------|--------------|
| Consumer demand | 14.0 | 14.0 | 14.0 | 14.0 |
| Insufficient supply | **18.0** | **72.0** | **19.7** | **19.7** |
| Opportunity | 33.5 | 27.8 | 12.2 | 12.2 |
| Confidence | 39.6 | 61.2 | 48.1 | 62.0 |

v1 insufficient supply moves by 54 points solely because request **counts** quadrupled. v2 holds demand, insufficient supply, and opportunity fixed because the **rates** and provider counts are identical. v2 confidence still rises with sample size.

v2 arithmetic for this fixture, population unavailable:

\[
interest\_rate = 0.10
\]
\[
provider\_relief = 4/12 = 0.3333
\]
\[
S = \mathrm{clamp}(0.10 \cdot 200 \cdot (1.15 - 0.50 \cdot 0.3333)) = 19.7
\]
\[
D = \mathrm{clamp}(0.10 \cdot 140) = 14.0
\]

## 17. Filters

An opportunity is kept after ranking filters when:
- `startup_cost_low <= budget` (if budget provided)
- `owner_earnings_high >= min_earnings` (if provided)
- `typical_employees <= max_employees` (if provided)

If filters eliminate every industry, the unfiltered ranked list is returned and `matched_after_filters` records the miss.

## 18. Consumer evidence sufficiency and ranking unlock

These thresholds are **uncalibrated until validated against real outcomes**.

Industry ranking is evaluated separately for each known industry. Uncategorized and unrecognized industry records are excluded from industry-specific scoring and counted in the report.

Qualifying commercial demand signals are `explicit_unmet_needs`, `active_recommendation_requests`, `purchasing_intent`, `stated_willingness_to_pay`, `quote_requests`, `verified_purchases`, and `repeat_purchasing_behavior`. `general_dissatisfaction` alone does not satisfy the qualifying-signal requirement.

| Level | Uncalibrated rule |
|-------|-------------------|
| `insufficient_evidence` | Fewer than 3 industry-matched records, or no qualifying commercial demand signal |
| `exploratory` | At least 3 industry-matched records and 1 qualifying signal |
| `directional` | At least 8 industry-matched records, 8 unique evidence items, and 3 qualifying signals |
| `strong_evidence` | At least 20 industry-matched records, 8 qualifying signals, 2 sources, and 2 geographic units |

Commercial opportunity ranking unlocks for an industry only at `directional` or `strong_evidence`.

Verified purchases require a trusted transaction record: boolean `verified=true`, trusted provenance (`square_pos`, `shopify_orders`, `toast_pos`, `stripe`, `commerce_platform_export`, or `payment_processor_export`), a processor reference that is not an ordinary review/row/`external_id`, a positive amount, a 3-letter currency, and a timestamp. Self-reported purchases, survey answers, and manually entered IDs remain self-reported.

Each industry and the overall slice expose `sample_size`, `unique_evidence_count`, `source_diversity`, and `geographic_coverage`.

## 19. Validation methodology

See `VALIDATION.md`. Opportunity scores have not yet been compared with real business outcomes. The 4× volume case is a methodological regression test, not evidence of real-world predictive accuracy.
