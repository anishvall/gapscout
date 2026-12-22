# Algorithm specification — Market Opportunity Score

Implementation: `backend/app/intelligence/scoring.py` and `backend/app/intelligence/classifier.py`.

All scores are computed from classified review records. The engine does not invent review counts, demand, or financials.

## 1. Founder weights

| Component | Symbol | Weight |
|-----------|--------|--------|
| Consumer demand | \(D\) | 0.25 |
| Insufficient supply | \(S\) | 0.20 |
| Willingness to pay | \(W\) | 0.15 |
| Customer dissatisfaction | \(U\) | 0.15 |
| Demand growth | \(G\) | 0.10 |
| Estimated profitability | \(P\) | 0.10 |
| Ease of market entry | \(E\) | 0.05 |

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

Source of each count: `ReviewClassification` rows produced by the NLP provider.

## 3. Component formulas

All components are clamped to \([0, 100]\) by \(\mathrm{clamp}(x) = \min(100, \max(0, x))\).

### Consumer demand

\[
demand\_rate = \frac{n_{req} + n_{trav} + 0.5 \cdot n_{intent}}{\max(n, 1)}
\]
\[
D = \mathrm{clamp}(demand\_rate \cdot 140)
\]

Complaint volume is not an input to \(D\).

### Insufficient supply

\[
supply\_gap = \frac{n_{req} + n_{trav}}{\max(b, 1)}
\]
\[
S = \mathrm{clamp}\big(\min(100, supply\_gap \cdot 18 + [12 \text{ if } b \le 3 \text{ else } 0])\big)
\]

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

If fewer than 8 dated reviews: \(G = 40\) (unknown growth is not inflated).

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

These are planning estimates, not verified financials.

### Ease of market entry

`capital_intensity` comes from the industry catalog (default 0.5).

\[
E = \mathrm{clamp}(100 - 70 \cdot capital\_intensity - 2.5 \cdot \min(b, 12))
\]

## 4. Opportunity score and sample-size shrinkage

\[
raw = 0.25D + 0.20S + 0.15W + 0.15U + 0.10G + 0.10P + 0.05E
\]
\[
shrink = \min(1, n / 80)
\]
\[
opportunity = \mathrm{clamp}(50 + (raw - 50) \cdot shrink)
\]

Thin samples are pulled toward 50 rather than allowed to produce extreme ranks.

## 5. Sub-metrics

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

## 6. Data confidence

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

\[
data\_confidence = \mathrm{clamp}(raw\_conf)
\]

## 7. Missing-data handling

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

Confidence: size_factor=0.5, diversity=1, freshness=1, dup=1  
\(raw\_conf = 100\cdot(0.25+0.20+0.20+0.10) = 75.0\)

## 11. Validation methodology

See `VALIDATION.md`. Opportunity scores have not yet been compared with real business outcomes. The founder brief's validation framework remains planned.
