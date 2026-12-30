# Phase 2C consumer demand sources

Research date: 2026-12-23. Prices and terms below were checked against the cited public pages on that date. No purchases, paid API enablement, scraping, survey sends, or outreach were performed.

GapScout commercial mode still requires actual consumer language. Government statistics, website metadata, keyword volumes, and synthetic reviews are not substitutes.

Each source is scored on the eight required criteria: commercial processing rights, AI analysis rights, geographic precision, available volume, historical coverage, cost per 1,000 records, access requirements, and long-term sustainability.

## 1. Authorized customer review exports

### Google Business Profile API / merchant Takeout

- Commercial processing rights: Only for listings the merchant owns or is authorized to manage. [Business Profile API policies](https://developers.google.com/my-business/content/policies) (updated 2026-12-09) prohibit using the APIs outside listing management/reporting for those locations.
- AI analysis rights: Not granted as a general analytics license. The same policies say Business Profile API content may not be pre-fetched, cached, indexed, or stored except limited performance caching for no more than 30 calendar days, and stored content cannot be manipulated or aggregated.
- Geographic precision: Location-level for the merchant's own verified locations.
- Available volume: All reviews on managed locations after API approval; Takeout is a snapshot of owned listings.
- Historical coverage: Full available history for those locations, subject to Google retention and export completeness. Owners have reported incomplete Takeout files on Google's support forum.
- Cost per 1,000 records: $0 usage fee for approved Business Profile API access and for [Google Takeout](https://takeout.google.com/). Approval is required for the API.
- Access requirements: Verified Business Profile, Google Cloud project, API access request (FAQ: reviewed within 14 days), OAuth `business.manage`. Takeout requires an owner/manager Google account. Export is JSON (`reviews.json`).
- Long-term sustainability: Official, but storage/aggregation limits make the live API a poor warehouse. Takeout plus a merchant rights declaration is the Phase 2C ingest path.

### Square

- Commercial processing rights: Merchant-owned private feedback. [Square Support](https://squareup.com/help/us/en/article/5241-get-started-with-square-feedback) documents CSV export from Customers > Feedback.
- AI analysis rights: Depend on the merchant's customer terms and the upload declaration. GapScout requires an explicit AI-analysis attestation.
- Geographic precision: Location fields if the merchant export includes them; otherwise city/ZIP supplied at upload.
- Available volume: Whatever the merchant collected. Square Online item reviews currently have no documented CSV export.
- Historical coverage: Date-range export from the dashboard.
- Cost per 1,000 records: $0 for the merchant's own CSV export.
- Access requirements: Square account with customer-feedback permission.
- Long-term sustainability: Stable merchant export; not a third-party marketplace scrape.

### Shopify

- Commercial processing rights: Merchant-owned product reviews, if the merchant still holds an export. Shopify's first-party Product Reviews app was discontinued on 2024-05-06; later merchants typically export from a reviews app they control.
- AI analysis rights: Same merchant-declaration requirement as other uploads.
- Geographic precision: Often weak; legacy Product Reviews CSV included a free-text `location` field, not reliable lat/lng.
- Available volume: Store-specific.
- Historical coverage: Only what the merchant exported or retained in a current app.
- Cost per 1,000 records: $0 for a merchant-held CSV. Current reviews apps may charge their own subscription; GapScout did not purchase any.
- Access requirements: Merchant admin export.
- Long-term sustainability: Depends on the merchant's current reviews app.

### Toast

- Commercial processing rights: Restaurant-owned guest feedback. [Toast Guest Feedback](https://support.toasttab.com/en/article/Guest-Feedback) documents the Guest Feedback report.
- AI analysis rights: Merchant declaration required. Contact fields appear only when the guest opted in.
- Geographic precision: Location name on the report; lat/lng usually absent.
- Available volume: Restaurant-specific.
- Historical coverage: Report date-range filters.
- Cost per 1,000 records: $0 for the restaurant's own report export.
- Access requirements: Toast Web reporting permission.
- Long-term sustainability: Official merchant report.

### Trustpilot Business

- Commercial processing rights: Limited to claimed domains and the purchased plan. [Trustpilot business terms](https://corporate.trustpilot.com/legal/for-businesses/terms-of-use-and-sale-for-businesses/jun-2026) prohibit scraping, text/data mining, and AI training/validation without authorization.
- AI analysis rights: Not granted for scraped public pages. API use is plan-gated.
- Geographic precision: Usually business-unit level, not reviewer location.
- Available volume: The merchant's own Trustpilot reviews.
- Historical coverage: Account history, with deletion-mirroring every 28 days if API data is stored.
- Cost per 1,000 records: [Pricing](https://business.trustpilot.com/pricing) lists Plus from $319/month/domain and Premium from $799/month/domain, billed annually. API access is an add-on; Enterprise includes API module tier 1 (200,000 calls/year). Exact API add-on price is not published: Enterprise quote required.
- Access requirements: Claimed domain and paid plan for API export.
- Long-term sustainability: Official but paid; not enabled.

### Yelp / Google public ToS boundaries

- Commercial processing rights: [Yelp API Terms](https://terms.yelp.com/developers/api_terms/20250909_en_us/) license the Places API for consumer-facing display, prohibit commercial analysis without express written consent, and limit storage to 24 hours. Google Places returns at most 5 reviews and is not an export license for a commercial demand warehouse.
- AI analysis rights: Yelp display requirements say to check before semantic analysis. Google Business Profile API storage rules independently block aggregation.
- Geographic precision: Business location, not a licensed citywide review corpus.
- Available volume: Yelp Places API returns excerpts (about 160 characters; 3 reviews default). Google Places returns 5 reviews.
- Historical coverage: Not a bulk historical license.
- Cost per 1,000 records: Yelp commercial/Insights access is Enterprise quote required ([Yelp data licensing](https://business.yelp.com/data/products/places-api/)). Google Places Place Details Enterprise + Atmosphere is $25 per 1,000 requests after 1,000 free monthly requests ([Google pricing](https://developers.google.com/maps/billing-and-pricing/pricing), updated 2026-12-16); each request returns up to 5 reviews, so 1,000 reviews is not 1,000 requests.
- Access requirements: API keys; commercial Yelp use needs written consent.
- Long-term sustainability: Unsuitable for GapScout commercial ranking without a negotiated license.

## 2. First-party survey and feedback collection

- Commercial processing rights: Available when the respondent consents and the collector has a lawful basis. GapScout records consent and a commercial-analysis disclosure.
- AI analysis rights: Collected only with explicit respondent consent and the operator's rights declaration.
- Geographic precision: City, ZIP, or lat/lng supplied on the survey or response. Radius queries drop responses missing coordinates.
- Available volume: Whatever respondents submit. No outreach is automated.
- Historical coverage: Starts when the founder shares the form.
- Cost per 1,000 records: $0 software cost in this implementation.
- Access requirements: Founder-controlled share link. No email or SMS sending.
- Long-term sustainability: Highest-control free source, but volume depends on manual distribution.

## 3. Commercially permitted community discussions

### Reddit Data API

- Commercial processing rights: [Reddit Help](https://support.reddithelp.com/hc/en-us/articles/14945211791892-Developer-Platform-Accessing-Reddit-Data) (updated 2026-05-28) and [Data API Terms](https://redditinc.com/policies/data-api-terms) (revised 2026-07-20) prohibit commercial use without permission and a contract. Model training on Reddit content also requires consent.
- AI analysis rights: Not available for commercial GapScout analysis without that contract.
- Geographic precision: Weak; posts rarely carry reliable lat/lng.
- Available volume: High globally, low for a single city after geo filtering.
- Historical coverage: API-dependent; bulk export is limited by default.
- Cost per 1,000 records: Enterprise quote required. The 2023 figure of $0.24 per 1,000 calls is not a current published rate card.
- Access requirements: Approved app; commercial use needs a separate agreement. Public self-serve access tightened through 2026.
- Long-term sustainability: Contract risk; not ingested.

### Nextdoor

- Commercial processing rights: [US Member Agreement](https://help.nextdoor.com/s/article/Member-Agreement-US-2026?language=en_US) (effective 2026-01-01) prohibits scraping and commercial exploitation of content. API access is case-by-case ([developer access](https://developer.nextdoor.com/reference/applying-for-access)).
- AI analysis rights: Not granted for neighborhood-post mining.
- Geographic precision: Neighborhood-level when officially licensed, otherwise unavailable.
- Available volume: Not available to GapScout.
- Historical coverage: Not available.
- Cost per 1,000 records: Enterprise quote required.
- Access requirements: Approved API agreement.
- Long-term sustainability: Restricted; not ingested.

### CC-licensed forums / open datasets

- Commercial processing rights: A CC BY label on a compiled file does not override Yelp, Google, Amazon, or reviewer rights. Example: [IberaSoft/ecommerce-reviews-sentiment](https://huggingface.co/datasets/IberaSoft/ecommerce-reviews-sentiment) claims CC BY 4.0 but states collection from Yelp Fusion and other platforms. GapScout does not treat that as a verified commercial license for those underlying reviews.
- AI analysis rights: Same upstream-rights problem.
- Geographic precision: Usually none for local San Jose services.
- Available volume: Dataset-specific; not local-service demand.
- Historical coverage: Dataset-specific and often stale.
- Cost per 1,000 records: $0 download cost is not the same as commercial rights.
- Access requirements: Download only after license verification.
- Long-term sustainability: Not used in commercial mode.

## 4. Search demand and keyword volume datasets

These measure search activity, not consumer language. They cannot unlock commercial opportunity ranking.

### Google Ads Keyword Planner API

- Commercial processing rights: Available to the Ads account holder under Google Ads API terms.
- AI analysis rights: Keyword metrics are not review text.
- Geographic precision: Country, metro, or city targets supported by Keyword Planner locations.
- Available volume: Up to 10,000 keywords per historical-metrics request.
- Historical coverage: Monthly historical metrics.
- Cost per 1,000 records: $0 API usage fee ([Google Ads API access levels](https://developers.google.com/google-ads/api/docs/productionize/access-levels), updated 2026-12-02). Explorer access cannot call KeywordPlanIdeaService; Basic or Standard is required ([access-level policy](https://developers.google.com/google-ads/api/docs/api-policy/access-levels), updated 2026-12-14).
- Access requirements: Google Ads account with billing on file, Cloud project, Basic/Standard access.
- Long-term sustainability: Official, but not consumer feedback.

### DataForSEO Google Ads keywords

- Commercial processing rights: Vendor license; still keyword metrics, not reviews.
- AI analysis rights: Per DataForSEO contract; not a consumer-language source.
- Geographic precision: Google Ads location codes.
- Available volume: Up to 1,000 keywords per task.
- Historical coverage: About 4 years on the search-volume endpoint.
- Cost per 1,000 records: [DataForSEO Google Ads pricing](https://dataforseo.com/pricing/keywords-data/google-ads): $0.06 per Standard task or $0.09 per Live task, up to 1,000 keywords, i.e. $60 or $90 per 1,000,000 keywords. Per 1,000 keywords that is $0.06-$0.09 if a full task is used.
- Access requirements: Paid DataForSEO account. Not enabled.
- Long-term sustainability: Paid vendor dependency.

### Semrush

- Commercial processing rights: Paid API license.
- AI analysis rights: Keyword metrics only.
- Geographic precision: Country-level keyword databases.
- Available volume: Plan/unit limited.
- Historical coverage: Monthly snapshots back to 2012 on v4 keyword metrics.
- Cost per 1,000 records: [Semrush API pricing](https://www.semrush.com/pricing/semrush-api/) lists SEO API at $599/month or $499.92/month billed annually, including 1M units. [Keyword reports v4](https://developer.semrush.com/api/v4/seo/keyword-reports/) charge 20 units per Get Keyword Metrics request. [Knowledge base](https://www.semrush.com/knowledge-base/ko/articles/18624236-seo-api) lists extra unit packages from $100/month for 1M units.
- Access requirements: Business-class subscription plus API units.
- Long-term sustainability: Paid; not enabled.

### Ahrefs

- Commercial processing rights: Paid API license.
- AI analysis rights: Keyword metrics only.
- Geographic precision: Country parameter; worldwide requires Enterprise.
- Available volume: Plan row limits.
- Historical coverage: Volume history endpoints exist.
- Cost per 1,000 records: [Ahrefs API](https://ahrefs.com/seo-api) Lite $129/month with 200,000 units; Keywords Explorer overview has a 50-unit minimum and 10 units for `volume` ([overview docs](https://docs.ahrefs.com/en/api/reference/keywords-explorer/get-overview)).
- Access requirements: Paid Ahrefs plan.
- Long-term sustainability: Paid; not enabled.

### Bing Webmaster keyword API

- Commercial processing rights: Free for a verified-site Webmaster account; Bing impressions are not Google demand and not consumer language.
- AI analysis rights: Aggregate keyword stats.
- Geographic precision: Country/language parameters.
- Available volume: Per-keyword weekly stats.
- Historical coverage: About 25 weeks in commonly documented responses; the UI advertises about six months.
- Cost per 1,000 records: $0. Official docs: [Bing Webmaster API](https://learn.microsoft.com/en-us/bingwebmaster/).
- Access requirements: Bing Webmaster Tools account, verified site, API key.
- Long-term sustainability: Free but secondary search-share data.

### Google Trends

- Commercial processing rights: Public Trends UI is not a bulk commercial API. The official Trends API remains alpha/invite-only as of December 2026, with no published price.
- AI analysis rights: Not a licensed bulk feed.
- Geographic precision: Country and sub-region interest, not business-level reviews.
- Available volume: Relative interest, not absolute review text.
- Historical coverage: Alpha documentation describes a rolling multi-year window; not independently enabled here.
- Cost per 1,000 records: No public price. Enterprise/alpha quote required.
- Access requirements: Alpha application.
- Long-term sustainability: Uncertain while alpha.

## 5. Publicly observable service and appointment availability

- Commercial processing rights: Factual homepage observations after robots.txt checks, already implemented in Phase 2B.
- AI analysis rights: Observations may be summarized; they are not consumer language.
- Geographic precision: Business lat/lng from Overture when present. Radius queries exclude observations missing coordinates.
- Available volume: 50 San Jose homepages in the committed snapshot.
- Historical coverage: Snapshot timestamp only.
- Cost per 1,000 records: $0.
- Access requirements: Public pages that allow the GapScout user agent.
- Long-term sustainability: Useful supply/availability context. Never unlocks commercial ranking.

## 6. Licensed review data providers

These vendors can return public review text. A vendor invoice is not a Google or Yelp license. GapScout did not purchase or call them.

### DataForSEO Google Reviews

- Commercial processing rights: Vendor terms plus unresolved Google content rights. Treat as legally caveated.
- AI analysis rights: Not independently verified as a Google license for commercial NLP.
- Geographic precision: Place/location parameters.
- Available volume: Depth up to thousands of reviews per place, billed in blocks of 10.
- Historical coverage: Whatever the SERP returns.
- Cost per 1,000 records: [DataForSEO Google Reviews pricing](https://dataforseo.com/pricing/business-data/google-reviews-api): $0.00075 per 10 reviews Standard ($0.075 per 1,000) or $0.0015 Priority ($0.15 per 1,000).
- Access requirements: Paid account. Not enabled.
- Long-term sustainability: Cheap, legally unresolved for commercial ranking.

### BrightLocal

- Commercial processing rights: Data APIs need a custom agreement after 250 trial requests ([BrightLocal API help](https://help.brightlocal.com/hc/en-us/articles/203649917-Does-BrightLocal-provide-APIs)).
- AI analysis rights: Agreement-dependent.
- Geographic precision: Location/directory level.
- Available volume: Multi-directory review fetch.
- Historical coverage: Vendor-dependent.
- Cost per 1,000 records: Enterprise quote required. Public subscription plans start at $31/month billed annually for one location ([pricing](https://www.brightlocal.com/pricing/)); that is not the Data API rate.
- Access requirements: Paid plan and, for Data APIs, enterprise agreement.
- Long-term sustainability: Paid.

### Outscraper

- Commercial processing rights: Scraped Google Maps reviews; Google ToS risk remains.
- AI analysis rights: Not a Google license.
- Geographic precision: Place-level.
- Available volume: High.
- Historical coverage: Public review history on the listing.
- Cost per 1,000 records: [Outscraper pricing](https://outscraper.com/pricing/): first 500 reviews free, then $3 per 1,000 up to 100,000, then $1 per 1,000.
- Access requirements: Paid account. Not enabled.
- Long-term sustainability: Price is public; rights are not.

### SerpApi

- Commercial processing rights: Same public-review caveat.
- AI analysis rights: Not a Google license.
- Geographic precision: Place ID / data ID.
- Available volume: Reviews endpoint returns up to 10 by default, `num` up to 60 per the vendor docs.
- Historical coverage: Current listing pages.
- Cost per 1,000 records: [SerpApi pricing](https://serpapi.com/pricing): Starter $25/month for 1,000 searches. At 10 reviews per search that is about $2.50 per 1,000 reviews; at 20 reviews per search about $1.25 per 1,000. Confirm page size before budgeting.
- Access requirements: Paid plan. Not enabled.
- Long-term sustainability: Paid SERP vendor.

### Apify

- Commercial processing rights: Actor output is scraped public content.
- AI analysis rights: Not a Google license.
- Geographic precision: Place URL/ID.
- Available volume: High.
- Historical coverage: Listing history.
- Cost per 1,000 records: [Compass Google Maps Reviews Scraper](https://apify.com/compass/google-maps-reviews-scraper) lists from $0.30 per 1,000 reviews; Free-plan pay-per-event rate observed on public pricing writeups is $0.60 per 1,000. Recheck the actor pricing tab before any future purchase.
- Access requirements: Apify account. Not enabled.
- Long-term sustainability: Actor prices change.

### Yelp Fusion / Places Enterprise and Google Places

Covered in section 1. Neither is enabled. Google Places review text is capped at 5 reviews per place and billed on the Enterprise + Atmosphere SKU.

## Evidence sufficiency, industry isolation, and transaction verification

These ranking gates are **uncalibrated until validated against real outcomes**.

- Ranking eligibility is computed separately for each known industry.
- Uncategorized and unrecognized industry records are excluded from industry scoring and counted in the research payload.
- `general_dissatisfaction` is reported separately and does not by itself unlock commercial ranking.
- Qualifying commercial demand signals are unmet needs, recommendation requests, purchasing intent, stated willingness to pay, quote requests, verified purchases, and repeat purchasing behavior.
- Levels: `insufficient_evidence`, `exploratory`, `directional`, `strong_evidence`. Ranking unlocks only at `directional` or `strong_evidence`.
- Self-reported purchases, survey answers, manually entered transaction IDs, and ordinary `external_id` values never become verified purchases.
- Verified purchases require trusted POS/payment/commerce provenance plus a processor reference, amount, currency, and timestamp.

## Implementation consequence

Phase 2C implements only zero-cost authorized paths: merchant/Takeout/Square/Shopify/Toast/generic uploads, and first-party surveys. No public consumer-text dataset was verified as both commercially permitted and AI-permitted for San Jose local-service research, so none was ingested.
