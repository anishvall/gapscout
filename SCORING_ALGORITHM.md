# Scoring algorithm (summary)

The full mathematical specification is in `ALGORITHM_SPEC.md`.

- Scoring v1 (preserved): `backend/app/intelligence/scoring.py`
- Scoring v2 (default): `backend/app/intelligence/scoring_v2.py`

Market Opportunity Score is a 0–100 weighted combination of:

- Consumer demand 25%
- Insufficient supply 20%
- Willingness to pay 15%
- Customer dissatisfaction 15%
- Demand growth 10%
- Estimated profitability 10%
- Ease of market entry 5%

Scoring v2 uses per-review rates, caps overlapping labels, marks missing metrics unavailable, and excludes estimated profitability from the measured opportunity score. Scoring v1 remains available for comparison.

Sub-metrics: market saturation, competitor vulnerability, customer frustration index, unmet demand index, data confidence.

Complaint volume alone is not treated as proof of demand. Consumer interest is reported separately from validated willingness-to-pay. Synthetic datasets receive a confidence discount. Startup costs and owner earnings are labeled ESTIMATES.
