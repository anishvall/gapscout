# GapScout — Business Model & Pricing (BUSINESS_MODEL.md)

**Workstream:** Agent 9 — Business Model & Pricing
**Prepared:** Tuesday, Dec 22, 2026 (PT)

> **Labels.** **Verified** = checked on a cited page today. **Assumption / projection** = planning judgment, not evidence. Competitor research by Agent 2 may refine the benchmarks here.

---

## 1. Proposed pricing under review

| Offer | Price | Intended buyer (per brief) |
|---|---|---|
| Discover | $49/mo | Entrepreneurs, SMB owners |
| Grow | $149/mo | SMBs, small agencies |
| Agency | $499/mo | Digital marketing agencies |
| Enterprise | Custom | Multi-location brands, franchisors, larger agencies |
| One-time reports | $99–$2,500 | Anyone needing a single study |

**Verified anchor:** BrightLocal, a local-SEO tool agencies use, prices by active locations. Its monthly prices for 1 location are Track $41, Manage $54 and Grow $65. For 11–20 locations they are Track $104, Manage $153 and Grow $197. Annual billing is about 25% cheaper. ([BrightLocal Help](https://help.brightlocal.com/hc/en-us/articles/12623266931730-How-much-does-BrightLocal-cost))

**Implication (assumption):** $499/mo for the Agency tier is a premium price compared with per-location local-SEO tools. Agencies will pay it only if GapScout **wins them new clients or retains existing ones**, meaning prospecting reports and white-label deliverables, not just research.

---

## 2. ICP evaluation

| ICP | Job to be done | Willingness to pay (assumption) | Sales cycle (assumption) | Data fit with permitted sources | Priority |
|---|---|---|---|---|---|
| **Local digital marketing agencies** (5–50 staff) | Find prospects with visible, fixable weaknesses. Produce pitch audits and monthly client reports. Differentiate proposals. | $149–$499/mo if tied to new client revenue | 2–6 weeks | **Good, with care.** Market and category gaps come from Overture, Census and municipal data. Named-prospect observations should come from client-authorized data or factual public business attributes, and must use neutral language (see DATA_LICENSING.md). | **Primary** |
| **SMB owners / operators** | Know what customers complain about, where competitors are weak, and what to improve. | $49–$149/mo | Days to weeks, self-serve | Good when the owner connects or uploads their own and competitors' permitted data | Secondary, self-serve |
| **Entrepreneurs** | Choose a business, location and niche. | $49/mo or a one-time $99–$299 report. Often one-off use, so high churn. | Short | Good for supply gaps and demographics | Secondary. Best served by one-time reports |
| **Acquirers / searchers** | Diligence a target's reputation and improvement potential. | $299–$2,500 per target report | Deal-driven | Depends on access to the target's data | Opportunistic, high-value reports |
| **Franchisors / multi-location / CRE** | Territory selection and expansion. | Enterprise | Months | Good (supply, demographics) | Phase 2+ |

**Recommendation:**
1. **Lead with agencies** for recurring revenue and expansion through seats and client locations.
2. **Offer one-time reports** as a low-friction entry product for entrepreneurs and acquirers, and as a lead source.
3. Keep Discover at $49 as a self-serve on-ramp for SMBs, but do not spend paid acquisition on it early.

---

## 3. Recommended tiers and usage limits (proposal, assumption)

Limits are designed around permitted data and LLM cost. LLM costs are modeled in FINANCIAL_PROJECTIONS.md.

| Feature | **Discover $49/mo** | **Grow $149/mo** | **Agency $499/mo** | **Enterprise (custom, from ~$1,500/mo)** |
|---|---|---|---|---|
| Market scans (location × industry × radius) | 10 / mo | 50 / mo | 250 / mo | Custom |
| AI assistant questions | 50 / mo | 300 / mo | 1,500 / mo | Custom |
| Review/feedback records analyzed (uploads + permitted sources) | 1,000 / mo | 10,000 / mo | 50,000 / mo | Custom |
| Saved projects | 3 | 20 | Unlimited | Unlimited |
| Users / seats | 1 | 3 | 10 (+$25/seat) | Custom |
| PDF report exports | 5 / mo, GapScout-branded | 25 / mo | Unlimited, **white-label** | Unlimited, white-label, API |
| Prospect lists (neutral, factual signals) | — | 25 prospects / mo | 250 prospects / mo | Custom |
| Compare businesses | 3 at once | 10 | 25 | Custom |
| Alerts (new competitor, complaint spikes) | — | 5 alerts | 50 alerts | Custom |
| CSV/JSON import | ✓ | ✓ | ✓ | ✓ + API |
| Support | Email | Email, priority | Priority + onboarding call | Dedicated |

**One-time reports (proposal):**
- **Snapshot, $99:** one neighborhood × one industry, automated.
- **Market Report, $299:** deeper analysis, PDF, 30-minute debrief optional.
- **Acquisition Diligence, $999–$2,500:** target business plus competitors, analyst review included.

One-time buyers get a credit toward a subscription if they upgrade within 30 days.

**Annual plans:** 2 months free, about 17% off. This is in line with the roughly 25% discount at BrightLocal, and it improves cash flow and retention.

---

## 4. Pricing experiments (first 90 days, assumption)

| # | Experiment | Variants | Success metric |
|---|---|---|---|
| 1 | Agency entry price | $299 "Agency Starter" (3 seats, 100 scans, white-label) vs $499 full Agency | Paid conversion and revenue per lead |
| 2 | Founding-customer offer | 50% off for 6 months in exchange for a case study and feedback | 10 founding customers |
| 3 | Report → subscription | $299 report credited to first 2 months | Upgrade rate ≥ 20% (target assumption) |
| 4 | Value metric | Per-seat vs per-market vs per-client-location limits for agencies | Expansion revenue, support load |
| 5 | Free tier vs trial | Free: 1 scan with watermark vs 14-day trial with card | Activation → paid |
| 6 | Annual prepay | 2 months free vs 20% off | Annual share of new subscriptions |

Track willingness to pay in discovery interviews with the Van Westendorp questions listed in GO_TO_MARKET.md.

---

## 5. White-label and partner opportunities

- **White-label PDF reports and client portals** on Agency and Enterprise. Agencies resell audits under their brand. ⚖️ Counsel should confirm attribution duties survive white-labeling: required notices such as the Census statement must still appear.
- **Agency partner program:** certified GapScout partner badge, co-marketing, and a directory listing.
- **Affiliate / referral:** 20% recurring commission for 12 months (assumption) for agency consultants, local SEO freelancers, business brokers and SBDC-adjacent educators. Pay only on collected revenue.
- **Business brokers and M&A advisors:** referral fees on Acquisition Diligence reports.
- **Local chambers, SBDCs and incubators:** workshops using GapScout reports. Brand and pipeline value more than direct revenue.
- **Data licensing outbound:** not recommended until GapScout's derived datasets are clearly free of third-party restrictions. ⚖️

---

## 6. Retention levers

1. **Monthly monitoring and alerts:** complaint-trend changes, new competitors, closures from municipal data. This turns one-off research into an ongoing subscription.
2. **Recurring client reports for agencies:** automated monthly white-label reports per client location. Once these are embedded in agency workflows, switching costs rise.
3. **Saved markets and watchlists** with change summaries.
4. **Quarterly "market pulse"** emails per saved market.
5. **Benchmarks over time:** category medians across Overture releases and municipal openings and closures.
6. **Onboarding:** a done-for-you first report within 48 hours for Agency plans.
7. **Annual plans** and multi-seat expansion.
8. **Community / office hours** for agencies on prospecting workflows.

---

## 7. Decisions for the founder

1. Approve the **Agency-first** GTM with one-time reports as the entry product.
2. Approve testing a **$299 Agency Starter** tier alongside $499.
3. Approve **no earnings or profit estimates** in MVP outputs (legal risk; see DATA_LICENSING.md).
4. Approve the usage-limit table as the starting point, to be revised after the first 10 customers.
