# GapScout — Competitive Intelligence & Competitor Matrix (COMPETITORS.md)

**Workstream:** Agent 2 — Market Research & Competitive Intelligence
**Prepared:** Tuesday, Dec 22, 2026 (PT)
**Method:** Public web pages, vendor docs, pricing pages, review sites (G2), and dated third-party pricing trackers, all read on Dec 22, 2026. Every factual claim links to its source.

**Evidence labels**
- **[V]** Verified on the linked page today.
- **[3P]** Reported by a third party (review site, pricing tracker, agency blog). Not confirmed on the vendor's own page.
- **[U]** Unavailable or unverifiable today. The reason is given.
- **[A]** Analyst judgment or inference, not a sourced fact.

> Pricing changes often. Birdeye, for example, changed its packaging between Dec 14 and Dec 21, 2026 [V]. Re-check prices before quoting them externally.

---

## 1. Executive summary

1. **The market splits into three camps, and none of them fully covers GapScout's pitch:**
   - **(a) Location and feasibility analytics:** Neur, MapQuery.ai, Placer.ai. These use demographics, establishment counts, and foot traffic. They do little or no review-text mining of *unmet demand*.
   - **(b) Reputation and local-SEO suites:** Birdeye, BrightLocal, UpBlick, Local Falcon, Yext, SOCi, Chatmeter. These manage reviews, listings, and rankings for businesses that already exist. Competitor benchmarking is a secondary feature.
   - **(c) Cheap AI "idea and gap" tools for founders:** GetIdeaScout, ScanTheGap, PainPointMap, RivalBrief, and products literally named **GapScout** (see BRAND_AND_CRITIC.md). These mine Reddit, forums, or app-store reviews, are priced at $7–$49, and mostly have no geographic depth.
2. **Closest direct overlap:**
   - **MapQuery.ai** ($49/mo Pro) already sells cited AI location research, including "customer review research: what customers praise and complain about" and "opportunity scores" [V].
   - **Neur** ($59.99 per report) sells feasibility reports with a 0–100 score to people deciding what business to open and where [V].
   - **OppEdge** sells local competitive scans with SWOT and gap analysis over Google, Yelp, and TripAdvisor [V].
   - **The discontinued gapscout.com** did review-based market-gap analysis [V].
3. **Pricing anchors for self-serve local tools are low:**
   - MapQuery Pro: $49/mo
   - BrightLocal: $41–$65/mo for one location
   - Local Falcon: $24.99–$199.99/mo
   - GetIdeaScout: $19–$149/mo
   - PainPointMap: $7 per scan
   - UpBlick: $19–$299/mo

   Enterprise location intelligence (Placer.ai) and reputation suites for multi-location brands (Birdeye, SOCi, Chatmeter, Yext enterprise) are quote-based [V/3P].
4. **Data access is the main structural risk, not features.**
   - Google's Places policies prohibit storing or scraping Places content, including "business names, addresses, or user reviews", beyond permitted exceptions. They also prohibit creating derived content from it [V].
   - Yelp's Places API returns at most 3–7 short review excerpts [V].
   - The founder of the original GapScout says he ended the product after G2 and Capterra sent cease-and-desist letters demanding licensing fees of "somewhere around $15K per year" [V, founder's account].
5. **What customers pay for today [A, based on the verified offerings above]:**
   - Leads and booked jobs (Nextdoor Opportunity Alerts)
   - Review generation and reputation management (Birdeye, UpBlick)
   - Rank tracking and reporting for agency clients (BrightLocal, Local Falcon)
   - Foot-traffic and site-selection evidence (Placer.ai)
   - Client-ready, cited reports and PDFs (MapQuery, Neur, GetIdeaScout Agency)

   Nobody visibly charges much for "opportunity scores" alone. Score-centric founder tools sell at single-digit to low-double-digit dollars.

---

## 2. Competitor profiles

### 2.1 MapQuery.ai — AI location research
- **Capabilities [V]:** Map-based location research. Cited AI answers. Competitor analysis (who is nearby, density, saturation). Census-based demographics. **Customer review research: "What customers praise and complain about, pulled from public reviews."** Site scorecards with "opportunity scores", drive-time trade areas, saved projects, and branded or white-label PDFs. Sources: https://mapquery.ai/ , https://mapquery.ai/pricing
- **Pricing [V]:** Free ($0, 10 credits/day, 3 sources per question). **Pro $49/mo** (1,000 credits/mo, 10 sources per question, branded PDFs). Enterprise custom (pooled credits, white-label). https://mapquery.ai/pricing
- **Segments [V]:** "brokers, analysts, and operators"; the page mentions franchise, retail, and CRE teams, and site vetting "before the LOI". It markets itself as "Placer-grade insight, founder-friendly price".
- **Complaints [U]:** No independent customer reviews found. It launched on Product Hunt about 7 months ago, per https://www.producthunt.com/p/mapquery-ai/mapquery-ai
- **Data sources [V]:** "live data, reviews, and local market insights from across the web", Census demographics. The specific review platforms are not disclosed.
- **Business model [V]:** Freemium plus credit-metered subscription, plus enterprise.
- **Weaknesses [A]:** Built around evaluating a *site* the user already has in mind, not open-ended discovery of underserved markets. Early stage. Undisclosed review provenance.
- **Positioning [V]:** Site selection and market briefs for CRE, franchise, and retail.
- **Threat level [A]:** **High.** It is the nearest functional overlap on geography plus review sentiment plus opportunity scores, at $49/mo.

### 2.2 Neur (neur.co) — business feasibility reports
- **Capabilities [V]:** Feasibility reports for people "deciding what business to open and where to open it in the United States". Coverage: all 50 states, 241 modeled business types. Output: interactive dashboard plus PDF. The **Neur Score™** is a 0–100 rating across 5 weighted pillars. https://www.neur.co/docs
- **Pricing [V]:** **$59.99 for one report credit, $149.99 for three.** Credits never expire. The free preview shows market band, competitor count, and three competitors. https://www.neur.co/docs
- **Segments [V]:** Aspiring and new small-business owners. It compares itself with IBISWorld, SizeUp, and consultants ("$59.99 against $800 to $2,850 a report").
- **Complaints [U]:** None found.
- **Data sources [V]:** Census ACS, BLS QCEW and CES, Census CBP and LODES, Google Places (competitors, ratings, review counts), commercial rent (Cushman & Wakefield, CommercialCafe), and SBA lending rules. It states: "No private credit data, no scraped social media". https://www.neur.co/docs/data-sources.md
- **Business model [V]:** Pay-per-report credits.
- **Weaknesses [A]:** Uses ratings and review counts but not review *text*, so it cannot surface what customers ask for or complain about. It analyzes a business type the user chooses rather than discovering gaps. Pay-per-report means no recurring revenue per customer.
- **Threat level [A]:** **High for the entrepreneur segment.** It sets the price anchor: about $60 per feasibility report.

### 2.3 Birdeye — reputation and CX platform for multi-location brands
- **Capabilities [V]:** Review requests, listings, messaging, surveys. **Competitors AI** benchmarks up to five competitors. The "Birdeye Grid" plots market presence (review count) against satisfaction (average rating). Insights AI gives AI-generated competitor summaries and recommendations, plus a 0–100 Birdeye Score. https://support.birdeye.com/en/articles/12654860-how-do-i-use-competitors-ai-in-the-reviews-ai-tab , https://support.birdeye.com/en/articles/12654861-how-do-i-use-competitors-ai-in-the-insights-ai-tab
- **Pricing:** **Custom/quote-based [V].** Between Dec 14 and Dec 21, 2026, the Starter, Growth, and Dominate tiers were replaced by "AI Coworkers" Jay (Marketing), Myna (Front Desk), and Robin (Customer Experience), all still quote-based [3P: https://pricingsaas.com/companies/birdeye/diffs/2026W52]. Third parties put one location at about $299–$349/mo on a 12-month contract [3P: https://skillmammoth.com/blog/birdeye-pricing].
- **Segments [V/3P]:** Multi-location brands. Its about page says "We help multi-location brands win." https://skillmammoth.com/blog/birdeye-reviews
- **Complaints [3P]:** Trustpilot rating 2.9/5 (692 reviews), with 29 five-star and 29 one-star among 62 recent reviews. Complaints counted: cancellation hard or ignored (20), contract, auto-renewal, and 90-day notice (18), slow support (15), charged after cancelling (14), no results or oversold (13). https://skillmammoth.com/blog/birdeye-reviews. The terms auto-renew and add an 8% renewal fee. G2 shows 4.7 vs Trustpilot 3.1. https://www.saasswitcher.com/blog/birdeye-reviews
- **Data sources [A]:** Reviews aggregated from Google, Yelp, and other sites, plus first-party surveys. Not independently verified here.
- **Business model [3P]:** Annual contracts per location, with add-ons.
- **Weaknesses [A]:** Contract friction and cancellation complaints. Built for managing existing locations, not discovering new markets. Expensive for small agencies.
- **Threat level [A]:** **Medium.** It has a large installed base and competitor benchmarking, but serves operators, not market entrants.

### 2.4 RivalBrief (rivalbrief.ai) and Rival Briefs (rivalbriefs.com)
Two different products share nearly the same name. The brief's "RivalBrief" most likely means rivalbrief.ai.
- **RivalBrief (rivalbrief.ai) [V]:** "Paste a competitor URL. Get a founder-ready brief." It reads up to two public pages (home, pricing, features) and outputs positioning, an ICP hypothesis, pricing signals, strengths and gaps, and 3–5 opportunity moves, with sources and confidence notes. Target: "indie hackers & solo SaaS". **Pricing:** Free (1 trial credit), $9 single brief, Starter $29/mo, Builder $49/mo (40 credits). https://rivalbrief.ai . AlternativeTo lists it as subscription, $29–$49/mo, added Oct 19, 2026. https://alternativeto.net/software/rivalbrief/about/
- **Rival Briefs (rivalbriefs.com) [V]:** AI competitive-intelligence agent that monitors competitors' pricing, digital presence, hiring, and "local market shifts", and delivers briefs. The first brief is free. **Pricing [U]:** the pricing page did not render readable prices. https://rivalbriefs.com/ , https://rivalbriefs.com/pricing
- **Complaints [U]:** None found for either.
- **Weaknesses [A]:** Neither analyzes local consumer reviews or geography. RivalBrief says it is "Not for: enterprise CI teams, due diligence".
- **Threat level [A]:** **Low.** Different job to be done, but a naming and SEO collision risk for "competitor brief" searches.

### 2.5 UpBlick — Google Business Profile and review management (WhatsApp-centric)
- **Capabilities [V, archived homepage Oct 4, 2026]:** GBP audits and optimization. Review generation through WhatsApp campaigns. AI review responses. Private feedback. Reputation recovery. "Competitor Tracking: Benchmark your reputation against competitors." Multi-location and agency white-label. http://web.archive.org/web/20261004014631/https://www.upblick.com/
- **Pricing [V, archived pricing page]:** Starter **$19/mo** (1 location), Growth **$49/mo** (2 locations), Pro **$129/mo** (5 locations), Agency **$299/mo** (20 locations). INR prices are lower (₹199–₹9,999). http://web.archive.org/web/2026/https://www.upblick.com/pricing . The live site did not respond to our fetches today [U].
- **Segments [V]:** Local businesses (clinics, dentists, salons, restaurants, gyms) and agencies, with an India-oriented price tier.
- **Complaints [U]:** No readable independent reviews. Third-party review pages returned HTTP 403.
- **Business model [V]:** Tiered subscription by locations and message volume.
- **Weaknesses [A]:** Reputation operations, not market-gap discovery.
- **Threat level [A]:** **Low–Medium.** It could add gap insights, and it competes for agency budget.

### 2.6 Nextdoor Opportunity Alerts
- **Capabilities [V]:** A paid subscription. When neighbors post asking for recommendations for a pro, the business is notified in real time. The business picks service categories and a service area. https://business.nextdoor.com/en-us/small-business/product/opportunity-alerts-faq
- **Pricing [U/3P]:** Monthly subscription, cancellable anytime [V, FAQ]. **Nextdoor does not publish the price; it is shown at checkout.** One Trustpilot review mentioned $199/mo without naming the product [3P: https://www.baadigi.com/blog/nextdoor-cost-for-contractors]. The subscription covers posts within a 20-mile radius and up to 3 service categories [3P, same source].
- **Segments [V]:** Local service pros (contractors, home services, pet services, and similar).
- **Complaints [U]:** Not verified.
- **Data sources [V]:** Nextdoor neighbor posts (first-party, proprietary).
- **Business model:** Subscription lead alerts.
- **Weaknesses [A]:** Lead delivery, not analysis. It does not aggregate demand into market-level insight.
- **Strategic note [A]:** Nextdoor holds proprietary, geo-tagged "I need a…" posts, which is exactly the explicit-demand signal GapScout wants. It is a potential data partner or an incumbent that could build this itself.
- **Threat level [A]:** **Medium as a moat, low as a direct product.**

### 2.7 Placer.ai — foot-traffic location intelligence
- **Capabilities [V]:** Visitation analytics, trade areas, site selection, competitive benchmarking. API and data feeds. https://www.placer.ai/pricing
- **Pricing [V]:** **Custom.** "Placer.ai subscriptions are customized to each organization's needs." No free trial; demo only. https://www.placer.ai/pricing
- **Segments [V, G2 listing]:** Civic and tourism, commercial real estate, retail, restaurants, entertainment, media, financial services, CPG. https://www.g2.com/products/placer-ai/reviews
- **Complaints [V, G2 summary]:** 4.6/5 from 50 reviews. "Some find the depth of data creates a learning curve, especially for occasional users."
- **Data sources [V]:** A panel of "tens of millions of mobile devices", de-identified and aggregated. https://www.placer.ai/resources/our-data
- **Business model:** Enterprise subscription.
- **Weaknesses [A]:** Enterprise price and complexity. Measures *where people go*, not *what they say is missing*.
- **Threat level [A]:** **Low directly, high as a moat.** It owns behavioral demand data that review mining cannot replicate.

### 2.8 BrightLocal — local SEO platform for agencies and SMBs
- **Capabilities [V/3P]:** Rank tracking including Local Search Grid, citation management, reputation monitoring, reporting. https://www.brightlocal.com/local-seo-tools/rankings/local-search-grid/
- **Pricing [V]:** Priced by active locations. For 1 location: **Track $41/mo, Manage $54/mo, Grow $65/mo**. For 11–20 locations: $104, $153, $197 per month. Annual billing is about 25% cheaper. Citation Builder is a one-off fee. https://help.brightlocal.com/hc/en-us/articles/12623266931730-How-much-does-BrightLocal-cost
- **Segments [V]:** Agencies and small businesses. G2 reviewers include marketing and advertising users.
- **Complaints [V, G2]:** 4.6/5 from 230 reviews. Top cons include "Difficult First-Time Navigation" (clunky interface). An agency reviewer wanted more white-label options. One Aug 2026 review cites "Lack of Customer Support". https://www.g2.com/products/brightlocal/reviews?qs=pros-and-cons
- **Business model:** Subscription by location count, plus one-off services.
- **Weaknesses [A]:** SEO and visibility metrics, not consumer-demand mining.
- **Threat level [A]:** **Medium.** It owns agency workflows and trust. It is also the **distribution benchmark**: agencies already pay it $41–$197/mo.

### 2.9 Yelp Insights (Yelp Data Licensing) and Yelp for Business analytics
- **Yelp Insights API [V]:** "gives you access to Yelp data for B2B purposes and internal analysis", priced per unique location on a rolling 12-month basis.
  - Base: from **$0.04/location** (POI, firmographics, hours)
  - Enhanced: from **$0.06/location** (historical star ratings, business summaries, popular items and pricing)
  - **Premium: from $0.08/location**, including "Business viability score, Consumer intent signals, Photos, **Full review text**, Location popularity score", plus volume discounts
  - Social Analytics: enterprise pricing

  https://business.yelp.com/data/resources/pricing/
- **Yelp Places API [V]:** For consumer-facing display. **Base $229/mo** (no review excerpts), **Enhanced $299/mo** (up to 3 excerpts), **Premium $643/mo** (up to 7 excerpts plus Review Highlights). https://business.yelp.com/data/resources/pricing/
- **Yelp for Business [V]:** Free owner analytics: page visits, audience, customer leads. https://business.yelp.com/resources/articles/understanding-your-business-metrics-on-yelp/?domain=local-business
- **Content policy [V]:** Yelp says it fights bulk scraping by "bad actors… often to train AI models or build competing products". https://www.yelp-support.com/article/Yelp-s-Content-Use-Policy?l=en_US
- **Relevance [A]:** Yelp is mainly a **data supplier or gatekeeper**, not a SaaS competitor. Its Insights Premium tier is a licensed route to full review text and intent signals, with costs that scale per location. Whether AI analysis is permitted depends on the licensing contract, so counsel should review it.

### 2.10 Emerging competitors

**OppEdge — competitive intelligence for local businesses [V]**
- Scans Google, Yelp, and TripAdvisor. SWOT and gap analysis. Sentiment themes. Competitor alerts. First scan free. https://oppedge.com/
- Pricing [U]: the pricing page says "Live billing details are temporarily unavailable… checkout is paused". https://oppedge.com/pricing
- Claims "150+ Businesses Scanned" [V]. Early stage.
- Threat [A]: **Medium.** Same buyer (local operators), same review sources.

**GetIdeaScout — business idea finder and validator [V]**
- "Tell us your skills and location. Get 3-5 profitable business ideas", with confidence scores, plus market discovery and validation.
- Pricing: Free, **Builder $19/mo, Pro $49/mo** (adds Reddit/X insights and competitor gap analysis), **Agency $149/mo** (white-label PDF, 5 seats). https://getideascout.com/ , https://getideascout.com/pricing
- Threat [A]: **Medium for entrepreneurs.** It sets a low price anchor.

**ScanTheGap — AI market gap finder [V]**
- Mines Reddit, App Store reviews, and forums, and scores opportunities on 7 validation factors. Pay-as-you-go: "5 scans · €1.00 per scan". https://scanthegap.com/
- Threat [A]: Low–Medium. Product and SaaS ideas, not geography.

**PainPointMap — Reddit pain-point scanner [V]**
- $7 per scan, or $19/mo subscription. Its methodology page says its scores "are not demand measurements". https://www.painpointmap.com/ , https://www.painpointmap.com/blog/how-painpointmap-scores-pain-points
- Threat [A]: Low. But it shows how cheap complaint mining has become.

**Local Falcon — geo-grid rank and AI visibility tracking [V]**
- Credit-based. Annual-billing equivalents: Starter $24.99, Basic $49.99, Pro $99.99, Premium $199.99 per month. It tracks Google Maps, Apple Maps, ChatGPT, AI Overviews, and Gemini. White-label reports. https://www.localfalcon.com/pricing
- Threat [A]: Low–Medium. Agency reporting staple.

**Yext [V]**
- Listings plans shown at $199, $449, $499, and $999 per year. https://www.yext.com/pl/localpages-listing/plans.html
- Threat [A]: Low directly. Listings infrastructure.

**SOCi [3P]**
- Custom quotes. An AWS Marketplace listing shows $30 per location per month for Listings, with a minimum of 100 locations. https://promorepublic.com/en/blog/soci-pricing/
- Enterprise multi-location.
- Threat [A]: Low.

**Chatmeter [V]**
- Custom proposals. "We don't use one-size-fits-all pricing." Markets to former Yext and Birdeye clients. https://www.chatmeter.com/pricing/
- Threat [A]: Low.

**DataHawk [V]**
- An Amazon and Walmart eCommerce analytics platform, **not a local-market tool**. https://datahawk.co/faqs/
- Not a competitor.

**Other products named "GapScout" [V]** (detailed in BRAND_AND_CRITIC.md)
- gapscout.com: a discontinued review-based market-gap tool.
- gapscout.app: "Discover popular apps with frustrated users", with an opportunity score.
- A Chrome extension named GapScout: opportunity reports.
- gapscout.co: AI visibility.
- gapscout.ai: ad automation.

---

## 3. Competitor matrix

| Competitor | Capabilities | Pricing | Segments | Known complaints | Data sources | Business model | Competitive weaknesses | Positioning | Barriers to entry it holds |
|---|---|---|---|---|---|---|---|---|---|
| **MapQuery.ai** | Cited AI location research; competitor density; demographics; review praise/complaints; opportunity scorecards; trade areas; PDFs [V] | Free; Pro $49/mo; Enterprise custom [V] | Brokers, analysts, operators, franchise, retail, CRE [V] | None found [U] | Web data and reviews, Census [V] | Freemium plus credits | Site-evaluation focus; early stage [A] | "Placer-grade insight, founder-friendly price" [V] | Low (young product) [A] |
| **Neur** | Feasibility reports; 0–100 Neur Score; dashboard plus PDF; 241 business types [V] | $59.99/report; $149.99 for 3 [V] | Aspiring business owners [V] | None found [U] | Census, BLS, CBP, LODES, Google Places, rent, SBA [V] | Pay-per-report | No review-text analysis [V/A] | Data instead of a consultant [V] | Low–Medium; open data [A] |
| **Birdeye** | Reviews, listings, messaging; Competitors AI benchmarking (≤5); Birdeye Score [V] | Custom/quote [V]; ~$299–$349/mo per location [3P] | Multi-location brands [3P] | Cancellation, auto-renewal, 90-day notice, 8% renewal fee, billing after cancel [3P] | Review platforms, surveys [A] | Annual per-location contracts | Contract friction [3P] | Multi-location reputation/CX [3P] | High: installed base, integrations [A] |
| **RivalBrief** | URL-based competitor briefs for SaaS founders [V] | Free; $9/brief; $29 or $49/mo [V] | Indie hackers, solo SaaS [V] | None found [U] | Public competitor web pages [V] | Credits subscription | No local or review analysis [V] | Self-serve founder CI [V] | Very low [A] |
| **Rival Briefs** | AI CI agent; monitoring incl. "local market shifts" [V] | Undisclosed [U] | Businesses [V] | None found [U] | Not disclosed [U] | Subscription [A] | Not review or geo demand analysis [A] | "Personal strategist" CI [V] | Low [A] |
| **UpBlick** | GBP management; WhatsApp review generation; AI replies; competitor tracking [V] | $19 / $49 / $129 / $299 per mo [V, archived] | Local SMBs, agencies [V] | None found [U] | Google reviews, customer feedback [V] | Tiered subscription | Reputation ops, not discovery [A] | AI agent for GBP [V] | Low–Medium [A] |
| **Nextdoor Opportunity Alerts** | Real-time alerts on neighbor requests for pros [V] | Paid monthly; price not published [V/3P] | Local service pros [V] | Not verified [U] | Proprietary neighbor posts [V] | Subscription leads | Not analytics [A] | Real-time local leads [V] | High: proprietary demand posts [A] |
| **Placer.ai** | Foot traffic, trade areas, site selection [V] | Custom [V] | CRE, retail, restaurants, civic, finance [V] | Learning curve for occasional users [V, G2] | Mobile-device panel, aggregated [V] | Enterprise subscription | No sentiment or unmet-need text [A] | Location analytics [V] | Very high: proprietary panel [A] |
| **BrightLocal** | Local rank tracking, grid, citations, reputation, reporting [V] | $41–$65/mo (1 loc.); scales by locations [V] | Agencies, SMBs [V] | Clunky navigation; support; white-label limits [V, G2] | Search engines, directories, reviews [A] | Subscription by locations | Not demand mining [A] | Local SEO toolkit [A] | Medium–High: agency adoption [A] |
| **Yelp Insights** | Licensed B2B Yelp data incl. full review text, intent signals (Premium) [V] | From $0.04–$0.08/location [V] | B2B analysts, platforms [V] | n/a | Yelp first-party [V] | Per-location licensing | License terms govern use [A] | Data licensing [V] | Very high: owns review corpus [A] |
| **OppEdge** | Local competitor scans; SWOT and gap; sentiment; alerts [V] | Unavailable (checkout paused) [U] | Local operators [V] | None found [U] | Google, Yelp, TripAdvisor, Google Trends [V] | Subscription [A] | Early (150+ scans) [V] | Competitive intelligence for local businesses [V] | Low [A] |
| **GetIdeaScout** | Idea generation by location, skills, budget; validation [V] | Free; $19 / $49 / $149 per mo [V] | Aspiring founders, agencies [V] | None found [U] | "Market signals", Reddit/X on Pro [V] | Subscription | Shallow local evidence [A] | Find and validate ideas [V] | Very low [A] |
| **ScanTheGap / PainPointMap** | Complaint mining to scored opportunities [V] | €1/scan; $7/scan or $19/mo [V] | Founders, builders [V] | None found [U] | Reddit, app stores, forums [V] | Pay-per-scan / subscription | Not geographic or local [A] | Validated problems [V] | Very low [A] |
| **Local Falcon** | Geo-grid rank and AI visibility; white-label [V] | $24.99–$199.99/mo (annual basis) [V] | Agencies, local SEO [V] | Not reviewed [U] | Maps and AI search platforms [V] | Credit subscription | Visibility only [A] | Rank tracking [V] | Medium [A] |

---

## 4. Underserved segments and differentiation opportunities

**Underserved segments [A, inferred from the positioning above]**
1. **Small local marketing agencies (roughly 2–20 staff) prospecting SMBs.** Enterprise suites (Birdeye, SOCi, Chatmeter) target multi-location brands on annual contracts. BrightLocal and Local Falcon give agencies visibility metrics, not "which prospects have fixable, evidenced weaknesses".
2. **Business buyers and acquirers doing small-business due diligence.** None of the reviewed products markets an acquisition-target analysis built on customer-sentiment trends. RivalBrief explicitly excludes due diligence [V].
3. **Entrepreneurs who want evidence, not ideas.** Neur gives feasibility without voice-of-customer. Idea generators give ideas without local review evidence. A cited, neighborhood-level "what residents ask for" report sits between them.
4. **Economic development offices, chambers, and commercial landlords.** They need neighborhood supply-gap views. Placer serves civic users at enterprise prices.

**Differentiation opportunities [A]**
- **Evidence-first reports:** every claim linked to a permitted source, with explicit vs inferred labels and a data-confidence score. MapQuery already cites sources [V], so citation alone is not unique. The edge would be *auditability* plus a confidence score.
- **Complaint-to-action mapping for agencies:** turn recurring, evidenced weaknesses into prospect lists and pitch-ready, white-label reports. Position it as revenue generation, not research.
- **Supply-gap analysis on open data:** Census, County Business Patterns, BLS QCEW, and Overture/municipal business registries. Neur shows these support feasibility scoring without review licensing [V]. Pair them with first-party surveys or licensed review data for the voice-of-customer layer.
- **Transparent, low-commitment pricing:** month-to-month with no auto-renew traps. This directly answers the contract complaints seen for Birdeye [3P].
- **Bay Area depth:** neighborhood-level coverage of the 8 launch cities, which national tools do not tailor.

**What customers realistically pay for today [A, grounded in verified offers]**
- **Leads and revenue outcomes:** Nextdoor sells alerts on neighbor requests [V].
- **Reputation operations:** review generation and responses. UpBlick from $19/mo [V]; Birdeye about $299+/mo [3P].
- **Client reporting and rank tracking for agencies:** BrightLocal $41+/mo [V]; Local Falcon $24.99+/mo [V].
- **Site-selection and feasibility decisions with money at stake:** Placer custom [V]; Neur $59.99/report [V]; MapQuery $49/mo [V].
- **White-label, branded deliverables:** MapQuery Enterprise [V]; GetIdeaScout Agency $149/mo [V]; Local Falcon [V].
- **Weak willingness to pay:** generic AI "opportunity scores" and idea lists. Founder-tool prices cluster at $7–$49 [V].

---

## 5. Gaps and caveats
- **USPTO:** not part of this document. See BRAND_AND_CRITIC.md.
- **Customer complaints** for MapQuery, Neur, UpBlick, RivalBrief, OppEdge, and GetIdeaScout: no independent reviews were found or readable. Treat "none found" as absence of evidence.
- **Rival Briefs pricing, OppEdge pricing, and Nextdoor Opportunity Alerts pricing** are not publicly visible.
- UpBlick's live site did not respond today. Its details come from Internet Archive snapshots (Oct 2026 and 2026 pricing capture).
