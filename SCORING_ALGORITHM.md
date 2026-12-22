# Scoring algorithm (summary)

The full mathematical specification is in `ALGORITHM_SPEC.md`. Implementation: `backend/app/intelligence/scoring.py`.

Market Opportunity Score is a 0–100 weighted sum of:

- Consumer demand 25%
- Insufficient supply 20%
- Willingness to pay 15%
- Customer dissatisfaction 15%
- Demand growth 10%
- Estimated profitability 10%
- Ease of market entry 5%

Sub-metrics: market saturation, competitor vulnerability, customer frustration index, unmet demand index, data confidence.

Complaint volume alone is not treated as proof of demand. Synthetic datasets receive a confidence discount. Startup costs and owner earnings are labeled ESTIMATES.
