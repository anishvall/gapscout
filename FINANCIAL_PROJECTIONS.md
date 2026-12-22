# GapScout — Unit Economics & Financial Projections (FINANCIAL_PROJECTIONS.md)

**Workstream:** Agent 9 — Unit Economics & Forecasts
**Prepared:** Tuesday, Dec 22, 2026 (PT)

> ⚠️ **Every revenue, customer, CAC, churn, margin-outcome and timeline figure in this document is a PROJECTION or ASSUMPTION unless marked "Verified".** Verified items are vendor list prices checked on Dec 22, 2026 and cited. Projections are not forecasts you can rely on. Replace them with actuals as customers arrive.

---

## 1. Verified input prices

| Input | Verified price | Source |
|---|---|---|
| OpenAI **gpt-6-luna** (Standard) | $0.10 / 1M input tokens, $0.50 / 1M output tokens | [OpenAI API pricing](https://platform.openai.com/docs/pricing) |
| OpenAI **gpt-6.1-terra** (Standard) | $1.00 / 1M input, $5.00 / 1M output | same |
| Google **Gemini 3.8 Flash** | $0.75 / $3.75 per 1M through Dec 31, 2026; **$1.50 / $7.50 from Jan 1, 2027** | [Gemini API pricing](https://ai.google.dev/gemini-api/docs/pricing) |
| Google **Places Aggregate API** | $10.00 per 1,000 requests after 5,000 free per month | [GMP pricing](https://developers.google.com/maps/billing-and-pricing/pricing) |
| Google Places Text Search (IDs only) | Free, unlimited | same |
| X API post read | $0.005 per post (not in MVP stack) | [X pricing](https://docs.x.com/x-api/getting-started/pricing) |
| Yelp Places API | Third-party report: $229–$643/mo (not in MVP stack) | [lobstr.io](https://www.lobstr.io/blog/yelp-api-pricing) |
| Stripe card processing (US) | 2.9% + $0.30 per successful transaction | [Stripe pricing](https://stripe.com/pricing) |
| Census, BLS, Overture Places | Free | [Census ToS](https://www.census.gov/data/developers/about/terms-of-service.html), [BLS ToS](https://www.bls.gov/developers/termsOfService.htm), [Overture](https://docs.overturemaps.org/guides/places/) |
| CA data broker registration (only if applicable) | $6,000/yr plus processing fee | [CalPrivacy](https://privacy.ca.gov/drop-for-data-brokers/) |

---

## 2. MVP operating budget (monthly, target under $150 excluding heavy AI and commercial data)

| Item | Assumption / estimate | Notes |
|---|---|---|
| App hosting (small VPS or PaaS, e.g. web + worker) | $20–$40 | Assumption |
| Managed Postgres (small) or Postgres on the same VPS | $0–$25 | Assumption |
| Object storage for PDFs and uploads | $1–$5 | Assumption |
| Domain | ~$1–$2 (about $15–$25/yr) | Assumption |
| Transactional email | $0–$15 | Assumption, free tiers likely at MVP volume |
| Monitoring / error tracking | $0 | Assumption, free tiers |
| Geocoding | $0–$5 | Census Geocoder is free (assumption; confirm). Google Geocoding has 10,000 free per month (Verified free cap). |
| Baseline LLM usage (dev + demos) | $10–$30 | Assumption |
| **Total** | **≈ $35–$120 / mo** | **Meets the < $150 target** under these assumptions |

**Excluded:** founder labor, legal review (⚖️ budget separately; quotes not obtained), commercial data licenses, and paid ads.

---

## 3. Variable cost per unit (model)

**Assumptions about usage:**
- Classifying one review or feedback record takes about 500 input tokens and 150 output tokens, using a small model (gpt-6-luna).
- One market scan synthesis takes about 4,000 input and 1,500 output tokens, using a mid model (gpt-6.1-terra).
- One scan makes about 5 Places Aggregate calls, used only if Aggregate is enabled.

| Unit | Calculation | Cost |
|---|---|---|
| Classify 1 record (luna) | (500×$0.10 + 150×$0.50)/1M | **$0.000125** (~$0.13 per 1,000 records) |
| Classify 1 record (Gemini 3.8 Flash, 2027 price) | (500×$1.50 + 150×$7.50)/1M | $0.001875 |
| Scan synthesis (terra) | (4,000×$1.00 + 1,500×$5.00)/1M | **$0.0115** |
| Scan synthesis (luna) | (4,000×$0.10 + 1,500×$0.50)/1M | $0.0011 |
| Places Aggregate, 5 calls | 5 × $0.010 | $0.05 |

**Takeaway:** LLM cost is small compared with payment fees and price, **as long as** cheap models handle classification and caching or batch processing avoids re-analysis. Larger models should be reserved for final narratives.

---

## 4. Gross margin by tier (projection)

Payment fees use the verified Stripe rate of 2.9% + $0.30.

**At full monthly limits** (worst case):

| Tier | Price | Classification | Synthesis | Aggregate | Stripe | Total variable | **Gross margin** |
|---|---|---|---|---|---|---|---|
| Discover | $49 | $0.12 (1,000 records) | $0.12 (10 scans) | $0.50 | $1.72 | $2.46 | **95.0%** |
| Grow | $149 | $1.25 (10,000) | $0.57 (50) | $2.50 | $4.62 | $8.95 | **94.0%** |
| Agency | $499 | $6.25 (50,000) | $2.88 (250) | $12.50 | $14.77 | $36.40 | **92.7%** |

**At typical usage** (assumption: 30% of limits): Discover 96.0%, Grow 96.0%, Agency 95.7%.

**One-time $299 report** (assumption: 5,000 records, 10 syntheses, 50 Aggregate calls): variable cost ≈ $10.21, for a gross margin of about 96.6% before any analyst labor. Diligence reports with human review carry analyst time, which is not modeled.

**Planning gross margins** used below are deliberately conservative, allowing for hosting growth, retries, support tooling and larger-model use: **Discover 90%, Grow 87%, Agency 80%** (assumption).

---

## 5. Customer mix, ARPA and LTV (projection)

**Assumed steady-state customer mix:** 40% Discover, 30% Grow, 30% Agency.
**Blended ARPA** = 0.4×$49 + 0.3×$149 + 0.3×$499 = **$214 / month**.
**Blended gross margin** ≈ **82.4%**.

| Churn scenario (monthly logo churn, assumption) | Avg lifetime | **LTV** (ARPA × GM ÷ churn) |
|---|---|---|
| Low: 3% | 33 months | **≈ $5,880** |
| Base: 6% | 17 months | **≈ $2,940** |
| High: 10% | 10 months | **≈ $1,760** |

SMB SaaS churn is often higher than enterprise churn. Treat 6–10% as realistic until measured (assumption).

---

## 6. CAC assumptions by channel (all assumptions)

| Channel | Assumed blended CAC per paying customer | Rationale / notes |
|---|---|---|
| Founder-led outreach + LinkedIn to Bay Area agencies | $150–$400 | Mostly founder time. Low cash cost, limited scale. |
| Customer discovery → pilot conversions | $100–$300 | Warm relationships. |
| One-time report buyers upgrading | $50–$200 | Report revenue offsets acquisition. |
| Content / SEO (local market reports published as lead magnets) | $200–$600 | Content production time. Slow to compound. |
| Partnerships (agency communities, SBDCs, brokers) | $100–$400 | Revenue share or referral fees. |
| Paid search / social ads | $600–$1,500 | Unproven. Test only after messaging converts organically. |
| Affiliate program (20% of revenue for 12 months) | ≈ 20% of first-year revenue | Variable, performance-based. |

**Target (assumption):** blended CAC ≤ **$700**, which keeps LTV/CAC ≥ 3 in the base churn case.

| Churn | LTV | LTV/CAC at $300 CAC | at $700 CAC | at $1,200 CAC |
|---|---|---|---|---|
| 3% | $5,880 | 19.6 | 8.4 | 4.9 |
| 6% | $2,940 | 9.8 | 4.2 | 2.4 |
| 10% | $1,760 | 5.9 | 2.5 | 1.5 |

*These ratios exclude CAC payback timing. Payback (assumption) = CAC ÷ (ARPA × GM). At $700 CAC that is about 4.0 months.*

---

## 7. Break-even (projection)

Contribution per average customer ≈ $214 × 82.4% ≈ **$176 / month**.

| Monthly fixed operating cost | Customers to break even |
|---|---|
| $150 (MVP infra target) | **1** |
| $1,000 (tools, email, light marketing) | 6 |
| $5,000 (adds contractors, counsel amortization) | 29 |
| $15,000 (small team / founder salary partial) | 86 |

Break-even on infrastructure alone is trivial. **The real break-even is founder time and any legal or data-licensing costs.**

---

## 8. Milestone paths to MRR targets (projection)

Customers needed at $214 ARPA:

| MRR target | Paying customers (blended) | Approx. mix (D / G / A) |
|---|---|---|
| $1,000 | ~5 | 2 / 1 / 1, or 2 Agency alone |
| $10,000 | ~47 | 19 / 14 / 14 |
| $50,000 | ~234 | 94 / 70 / 70 |
| $100,000 | ~467 | 187 / 140 / 140 |

One-time reports add cash but not MRR.

### Cohort simulation (assumption)
Net customers(month) = previous × (1 − churn) + new customers added that month. New paying customers per month, **base acquisition ramp**: 1 (M1–2), 2 (M3–4), 4 (M5–9), 6 (M10–18), 9 (M19–30), 12 (M31–48), 18 (M49+). **Scale ramp:** 1, 3, 6, 10, 15, 22, 30 over the same periods.

| Scenario | $1k MRR | $10k MRR | $50k MRR | $100k MRR | MRR at M36 |
|---|---|---|---|---|---|
| Low churn 3%, base ramp | Month 4 | Month 14 | Month 45 | Month 80 | ~$38.8k |
| **Base churn 6%, base ramp** | Month 4 | Month 16 | Month 60 | Not reached (ceiling ≈ $64k at 18 adds/mo) | ~$28.8k |
| High churn 10%, base ramp | Month 4 | Month 19 | Not reached (ceiling ≈ $38.5k) | Not reached | ~$20.8k |
| Base churn 6%, scale ramp | Month 3 | Month 11 | Month 37 | Month 77 | ~$50.0k |
| Low churn 3%, scale ramp | Month 3 | Month 11 | Month 31 | Month 50 | ~$66.7k |

**Interpretation (projection):**
- **$1k and $10k MRR** are reachable within about 3–19 months in all scenarios, driven by founder-led agency sales.
- **$50k MRR** needs both acquisition of roughly 9–15+ new customers per month **and** churn control.
- **$100k MRR** requires scaling beyond founder-led sales: partnerships, content, affiliates, expansion into more metros, and enterprise deals. With 6% churn, the steady state is roughly *adds ÷ churn*. Reaching 467 customers at 6% churn requires about **28 net new customers per month** sustained.

---

## 9. Key sensitivities

1. **Churn** is the dominant driver after $10k MRR. Retention levers are in BUSINESS_MODEL.md §6.
2. **Agency share of mix.** Each Agency customer equals about 10 Discover customers in revenue.
3. **Data licensing costs.** A Yelp or other licensed feed could add hundreds to thousands of dollars per month (unquoted) and would reduce margins. It would be justified only if it clearly raises conversion or price.
4. **LLM price changes.** Gemini Flash prices double on Jan 1, 2027 (Verified). Keep the model layer provider-agnostic.
5. **Legal costs** before launch are unknown and excluded.

## 10. Metrics to track from day one

MRR, ARPA, logo churn, net revenue retention, trial-to-paid conversion, report-to-subscription conversion, CAC by channel, payback months, LLM cost per scan, gross margin per tier, activation (first saved report within 7 days).
