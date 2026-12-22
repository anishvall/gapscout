# GapScout — Data Source Audit (DATA_SOURCES.md)

**Workstream:** Agent 3 — Data Acquisition Engineer
**Prepared:** Tuesday, Dec 22, 2026 (PT)
**Status:** Research for decision-making. **Not legal advice.** Items marked ⚖️ need review by qualified counsel before commercial launch.

---

## 0. How to read this document

- **Verified** means I read the statement on the cited page on Dec 22, 2026. Terms change often, so re-check them before signing contracts or launching.
- **Third-party** means the figure comes from a non-official source. Treat it as indicative only.
- **Assumption** means a planning estimate, not a verified fact.
- "AI/ML" covers two different things: (a) sending content to an LLM to analyze it (inference), and (b) training, fine-tuning or evaluating models. Several providers restrict one or both.

---

## 1. Executive summary

1. **Yelp's self-serve API cannot power a paid GapScout.** Yelp's API Terms (updated Sept 22, 2026) do four things:
   - They limit the license to *display* on a consumer-facing platform.
   - They bar storing Yelp content for more than **24 hours**.
   - They bar any **commercial purpose** without Yelp's written consent.
   - They bar **submitting or ingesting Yelp content into any Generative AI model**.

   Commercial Yelp use would need a negotiated Yelp Data Licensing / Insights agreement. **Recommendation: do not use Yelp in the MVP.**
2. **Google Places is display-only in practice.**
   - The only Places content you may cache is latitude/longitude, for **30 days**. \`place_id\` may be stored indefinitely.
   - You may not copy and save business names, addresses or user reviews.
   - You may not use Google Maps Content to train, test, validate or fine-tune ML/AI models.
   - **Places Aggregate API** is the useful exception. It returns POI *counts*, and you may use those counts to build substantially transformed "Customer Values".
   - **Recommendation:** use Places only for live, user-triggered lookups and place_id references. Never persist Google content into the analysis store.
3. **Reddit and X are poor MVP sources.**
   - Reddit requires **approval** for any data access, plus **explicit written approval** for commercial use. Its terms also forbid selling access or deriving revenue without written approval.
   - X costs $0.005 per post read and forbids training foundation or frontier models on X content. Its agreement also restricts using derived analysis to target ads outside X.
4. **Meta (Facebook/Instagram) Content Library and TikTok Research API are for qualified non-profit or academic researchers.** A commercial startup does not qualify.
5. **The best permitted MVP stack is open and public data, first-party data, and customer-authorized data:**
   - **Overture Maps Places**, under CDLA-Permissive-2.0 / Apache-2.0. This gives supply density and competitor counts by category.
   - **US Census** ACS, CBP and ZIP Business Patterns. These give demographics, income and establishment counts, and may be used commercially with the required notice.
   - **BLS** QCEW, CPI and wages.
   - **Municipal open data:** SF Registered Business Locations (public domain dedication) and Santa Clara County DEH food facility data. Every municipal dataset's license still needs checking.
   - **First-party surveys and interviews.**
   - **Customer-provided exports**, such as an agency's own client reviews exported by the business owner, plus CSV/JSON import.
   - Optionally, **Google Places Aggregate counts** and live display.
6. **Scraped review data from resellers (DataForSEO, Outscraper, and similar) is cheap but carries legal and supply risk.** A reseller cannot grant rights that the source platform's terms withhold. Google sued SerpApi in Dec 2025 over scraping. ⚖️ Do not build core IP on resold scraped reviews without counsel review and a contractual indemnity.

---

## 2. Source-by-source matrix

### 2.1 Google Maps Platform (Places API New, Places Aggregate API, Places UI Kit)

| Dimension | Finding |
|---|---|
| Available APIs/datasets | Places API (New): Text Search, Nearby Search, Place Details, including ratings, review counts and reviews at Enterprise + Atmosphere tiers. **Places Aggregate API** returns POI counts by area, type and other filters. Places UI Kit. |
| Commercial licensing | Commercial use is allowed under the Google Maps Platform Terms, within the restrictions. |
| Access restrictions | **No scraping.** The terms bar exporting, extracting or scraping Google Maps Content for use outside the Services. The examples given include "pre-fetch, index, store, reshare, or rehost" and "copy and save business names, addresses, or user reviews". Places content **must not be used with a non-Google map**. Places UI Kit may be used with or without any map. |
| Caching / retention | Places API: *"Customer may temporarily cache latitude and longitude values from the Places API for up to 30 consecutive calendar days, after which Customer must delete"*. \`place_id\` may be cached (Google ID Caching clause). General rule: no caching except as expressly permitted. Places Aggregate: the POI Count may be cached for 30 days *"solely for the purpose of calculating the Customer Value"*. |
| AI/ML | **No creating content from Google Maps Content.** The examples include *"use Google Maps Content to improve machine learning and artificial intelligence models, including to train, test, validate or fine-tune the models."* ⚖️ Whether sending Places reviews to a third-party LLM for inference counts as "creating content" or "testing" is unresolved. Avoid it. |
| Places Aggregate "Customer Values" | You may combine POI Counts with third-party data, or turn them into a metric built with proprietary logic, if the result cannot substitute for the POI Counts and cannot be reverse engineered. You may not use the API in a way that breaks consumer-protection law, or for scoring individuals on housing, employment, credit or insurance. |
| Attribution | You must display the attribution Google provides and the attribution the documentation specifies. |
| Estimated cost | Per 1,000 requests, first paid tier:<br>• Text Search Essentials (IDs only): free, unlimited<br>• Place Details Essentials: $5.00, with 10,000 free per month<br>• Text Search Pro / Nearby Search Pro: $32.00, with 5,000 free<br>• **Places Aggregate API: $10.00, with 5,000 free**<br>• Place Details Enterprise + Atmosphere (reviews): $25.00, with 1,000 free<br>• Text Search Enterprise + Atmosphere: $40.00, with 1,000 free |
| Geographic coverage | Global, including all 8 Bay Area launch cities. |
| Update frequency | Live. |
| Reliability | High uptime. Terms and pricing change often. |
| **MVP posture** | **Limited use.** Store \`place_id\` only. Use Places Aggregate counts as one input to supply and saturation scores. Allow live display of Google details on a Google map if attribution is shown. **Do not** persist names, ratings or reviews, and do not send Google content to LLMs. |
| **Phase 2** | Consider a negotiated Google agreement if persistent Google data becomes essential. Otherwise keep Google as a display and count layer. |

Sources: [Maps Platform Terms of Service](https://cloud.google.com/maps-platform/terms) (§3.2.3 a–c, attribution); [Service Specific Terms](https://cloud.google.com/maps-platform/terms/maps-service-terms) (§3 Google ID Caching, §14 Places Aggregate, §15 Places API, §16 Places UI Kit); [Pricing list](https://developers.google.com/maps/billing-and-pricing/pricing).

### 2.2 Yelp Places API (formerly Fusion) and Yelp Data Licensing

| Dimension | Finding |
|---|---|
| Available APIs/datasets | Places API plans Base, Enhanced and Premium. Premium adds up to 7 review excerpts per business and Review Highlights. The Base plan returns no review excerpts. Above 150,000 calls per month you must contact Yelp's Data Licensing team. |
| Commercial licensing | **Restrictive.** The license covers access and **display on a consumer-facing content distribution platform**. *"You may not use the API, Yelp Content, or Yelp Brand Features for any other purpose without Yelp's prior written consent."* The terms also forbid using Yelp Content *"for any commercial purpose without the express written consent of Yelp (i.e. don't sell any Yelp data or content whatsoever)"*. Non-commercial analysis is allowed only when it *"does not generate promotional or monetary value"*. For commercial use, Yelp points to insights-api.yelp.com. |
| Caching / retention | No caching or storing of Yelp Content *"for a period longer than twenty-four (24) hours from receipt"*. The exceptions are non-commercial analysis and Yelp business IDs kept solely for back-end matching. |
| Display limits | Star ratings may not be shown alongside other user-generated content. Review excerpts are capped by plan: 0 on Base, 3 on Enhanced, 7 on Premium. Display Requirements apply. |
| AI/ML | **§9 bars AI use.** You may not use Yelp Content to train or fine-tune generative AI without written approval. You may not *"Submit or ingest any Yelp Content into any Generative AI Model (e.g., prompts that contain any Yelp Content into ChatGPT or other such models)."* |
| Other | The 30-day trial may not be used for a public launch. Yelp may terminate a subscription on 30 days' notice for any reason. |
| Estimated cost | Third-party report, Dec 2026: Base $229/mo, Enhanced $299/mo, Premium $643/mo, plus $5.91–$14.13 per 1,000 extra calls ([lobstr.io](https://www.lobstr.io/blog/yelp-api-pricing)). I could not read Yelp's own price list: the fetch timed out and business.yelp.com returned 403. |
| Geographic coverage | Strong in the US and Bay Area for restaurants and local services. |
| Reliability | High data quality. Contract risk is high because Yelp can terminate for convenience. |
| **MVP posture** | **Do not use.** |
| **Phase 2** | Only under a negotiated **Yelp Data Licensing / Insights** contract that expressly permits analytics, AI processing and retention. ⚖️ |

Sources: [Yelp API Terms of Use, updated Sept 22, 2026](https://terms.yelp.com/developers/api_terms/20260922_en_us/) (§1, §4, §5a, §5d, §7.3, §9); [Yelp Places API Plan Details](https://docs.developer.yelp.com/docs/plans); [Yelp Insights API](https://business.yelp.com/data/products/insights-api/).

### 2.3 Reddit Data API

| Dimension | Finding |
|---|---|
| Available | Posts, comments and subreddit search, including local subreddits such as r/SanJose and r/bayarea. |
| Commercial licensing | Commercial use needs a separate agreement. *"If you are interested in using the Data APIs for commercial purposes ... you will need to enter into a separate agreement with Reddit."* You may not *"derive revenues from the use or provision of the Data APIs ... unless there is express written approval from Reddit."* The Responsible Builder Policy (updated Dec 16, 2026) adds: approval is required before accessing any Reddit data, and *"If you'd like to use Reddit data for commercial purposes, you'll need Reddit's explicit written approval first."* |
| AI/ML | No use of User Content to train ML/AI models without the rightsholders' express permission. |
| Retention / deletion | Keep data only within the approved use case. On termination, delete cached User Content, including *"data or models that were derived from User Content"*. |
| Privacy | You must not infer sensitive characteristics about users or re-identify them. |
| Attribution | Show any attribution Reddit requires. |
| Cost | Free within limits for approved non-commercial use. Commercial pricing is negotiated and not published. |
| Coverage | Good for demand signals ("anyone know a good ... in Sunnyvale?"), but geographically sparse and noisy. |
| **MVP** | **Do not use**, unless Reddit grants written commercial approval. |
| **Phase 2** | Apply for commercial approval if community demand signals prove valuable. |

Sources: [Reddit Data API Terms (revised July 20, 2026)](https://redditinc.com/policies/data-api-terms) (§2.4, §3.1, §3.2, §6); [Responsible Builder Policy](https://support.reddithelp.com/hc/en-us/articles/42728983564564-Responsible-Builder-Policy).

### 2.4 X API

| Dimension | Finding |
|---|---|
| Available | Post search and reads, user reads, counts. |
| Pricing (verified) | Pay-per-use with no subscription. **Posts read: $0.005 per resource.** User read: $0.010. Counts (recent): $0.005. Pay-per-use is capped at 3M post reads per monthly cycle, and higher volume needs Enterprise. |
| AI/ML | The Developer Agreement (updated Apr 27, 2026) forbids using the X API or X Content *"to fine-tune or train a foundation or frontier model"*. |
| Advertising restriction | You may not use X Content, or *"derivative analysis therefrom, to target or serve users with advertising outside of the X Applications."* ⚖️ This matters for agency prospecting lists built from X data. |
| Retention | Make reasonable efforts to delete content that was removed or protected on X. On termination, delete all licensed material. |
| Coverage | Weak for hyperlocal Bay Area service complaints. Geotags are rare. |
| **MVP** | **Not recommended.** The cost is high, relevance is low and the terms are restrictive. |
| **Phase 2** | Optional trend signal, only after counsel review. |

Sources: [X API pay-per-use pricing](https://docs.x.com/x-api/getting-started/pricing); [X Developer Agreement](https://docs.x.com/developer-terms/agreement).

### 2.5 US Census Bureau (ACS, CBP, ZIP Business Patterns)

| Dimension | Finding |
|---|---|
| Available | Census Data API. ACS gives demographics, income, households and commute data by tract, ZCTA and place. **CBP** gives annual counts of employer establishments, employment and payroll by NAICS at county, ZIP and MSA level. ZBP gives ZIP-level business patterns. |
| Licensing | Public federal data. The API terms allow you to *"develop a service ... to search, display, analyze, retrieve, view"* Census data. |
| Restrictions | Do not use the data, alone or combined with other data, to identify any person, household or business. |
| AI/ML | No specific restriction found. |
| Attribution | Display prominently: *"This product uses the Census Bureau Data API but is not endorsed or certified by the Census Bureau."* |
| Cost | Free. The Census Data API now requires a key for all queries. GapScout Phase 2A uses the keyless bulk summary files on www2.census.gov instead. |
| Coverage | National, with tract and ZIP granularity across the Bay Area. |
| Update frequency | ACS annually (1-year and 5-year). CBP annually, with a lag. The latest CBP year listed on the API page is 2023. |
| Reliability | High. It is the authoritative source. |
| **MVP** | **Core.** Use it for demand potential (population and income), supply counts (establishments per NAICS) and saturation baselines. |
| **Phase 2** | Add Longitudinal Employer-Household Dynamics and migration data. |

Sources: [Census API Terms of Service](https://www.census.gov/data/developers/about/terms-of-service.html); [CBP APIs](https://www.census.gov/data/developers/data-sets/cbp-zbp/cbp-api.html).

### 2.6 Bureau of Labor Statistics (BLS)

| Dimension | Finding |
|---|---|
| Available | Public Data API v1/v2. Series include QCEW (county employment and wages by industry), CPI (including the SF area), OEWS wages and unemployment. |
| Licensing | Public data. *"Data accessed through BLS.gov do not, and should not, include controls over its end use."* |
| Attribution | Cite the retrieval date. You must state: *"BLS.gov cannot vouch for the data or analyses derived from these data after the data have been retrieved from BLS.gov."* Do not use the BLS logo. |
| Cost | Free. Registration raises rate limits (assumption based on general BLS documentation; confirm when integrating). |
| Update | Monthly, quarterly or annually depending on the series. |
| **MVP** | **Core supporting data** for labor cost, wage and demand-trend context, and profitability inputs. Label any profitability figure as an estimate. |

Source: [BLS API Terms of Service](https://www.bls.gov/developers/termsOfService.htm).

### 2.7 Municipal and state open data

| Source | Finding | MVP posture |
|---|---|---|
| **San Francisco — Registered Business Locations** ([data.sf.gov g8m3-pdis](https://data.sf.gov/Economy-and-Community/Registered-Business-Locations-San-Francisco/g8m3-pdis)) | License: **Open Data Commons Public Domain Dedication and License (PDDL)**. Fields include DBA name, ownership name, address, business and location start/end dates, self-reported NAICS and neighborhood. Updated after SF Prop M changes on 7/6/2026. | **Use.** Business openings and closures are a strong supply-dynamics signal. ⚠️ Ownership Name can be a sole proprietor's personal name. Treat it as potential PII and do not expose it. |
| **Santa Clara County — DEH Food Facility data** ([SCC_DEH_Food_Data_BUSINESS vuw7-jmjk](https://data.sccgov.org/)) | County environmental health food-facility business list with name, address, city and coordinates. Inspection datasets are also available. No license ID is shown in the metadata. | Useful for restaurants and food. ⚖️ Confirm the terms of use before commercial reuse. |
| **San José Open Data** ([data.sanjoseca.gov](https://data.sanjoseca.gov/)) | The portal lists 171 datasets. A catalog search found permits, business districts and business associations, but **no business-tax or business-license listing dataset**. The guessed business-tax dataset URL returned 404. Third-party mirrors (for example opengovus.com) republish San José business tax certificates, but their provenance and license are unverified. | Do not rely on mirrors. Ask San José for a Public Records Act extract if needed. |
| **California Secretary of State** ([bizfile bulk orders](https://www.sos.ca.gov/administration/public-records-act-requests/business-entity-records)) | Bulk business-entity data (corporations, LLCs, LPs) can be ordered through bizfile Online "BE & UCC Bulk Orders". The SOS does not collect ownership information. | Phase 2. Useful for new-entity formation trends. Check reuse terms at order time. |
| Other Bay Area cities (Oakland, Berkeley, Palo Alto, etc.) | Not audited in this pass. | Audit each city's license before use. |

### 2.8 Google Trends

| Dimension | Finding |
|---|---|
| Available | The public Trends website. A **Google Trends API alpha** offers 5 years of rolling data, daily to yearly aggregation, sub-region data and consistently scaled data. **Access is by application only.** |
| Licensing | Alpha terms were not reviewed because access is gated. ⚖️ |
| Scraping | Unofficial libraries such as pytrends scrape the site. Not recommended, because this conflicts with the "no scraping / circumventing" posture of Google terms. |
| **MVP** | Apply for alpha access. Until then, use manual Trends exports as analyst inputs, or omit Trends. |
| **Phase 2** | Integrate the API if access is granted. |

Source: [Google Trends API Alpha](https://developers.google.com/search/apis/trends).

### 2.9 Nextdoor

| Dimension | Finding |
|---|---|
| Available | The developer platform documents **sharing and publishing into Nextdoor**: Share Plugin, events and listings. I found **no public API for reading neighborhood posts or recommendations**. |
| **MVP / Phase 2** | **Do not collect Nextdoor content.** Scraping would violate the no-bypass principle. Consider a partnership only if Nextdoor offers one. Users may voluntarily paste their own exported content. |

Source: [Nextdoor for Developers overview](https://developer.nextdoor.com/docs/sharing-overview).

### 2.10 TripAdvisor Content API

| Dimension | Finding |
|---|---|
| Available | Locations, reviews and ratings for more than 7.5M locations. Pay-as-you-go. The first 5,000 calls per month are free, and a card is required. A new "Terra API" platform is announced. |
| Caching | *"Caching, storing or indexing is not permitted for any content except Location ID"*. |
| Attribution | Required: logo and bubble ratings. |
| Fit | Mostly travel, hotels and restaurants. No storage means it cannot feed a persistent analytics store. |
| **MVP** | **Do not use.** |

Sources: [Caching Policy](https://tripadvisor-content-api.readme.io/reference/caching-policy); [FAQ](https://tripadvisor-content-api.readme.io/reference/faq).

### 2.11 Trustpilot

| Dimension | Finding |
|---|---|
| Available | The API module is an add-on for **Trustpilot for Business** customers. It gives access to *"your business data"*: your own business unit, reviews and invitations. |
| Retention | If you store review data, mirror Trustpilot deletions through the Deletions API every 28 days. Display caches must refresh every 24 hours. |
| Fit | Low for US local SMBs. Aimed at businesses managing their own Trustpilot presence. |
| **MVP** | Only as a **customer-authorized** source: a business connects its own Trustpilot account. |

Source: [Trustpilot API module overview](https://developers.trustpilot.com/api-module-overview/).

### 2.12 Facebook / Instagram (Meta) and TikTok

| Source | Finding | Posture |
|---|---|---|
| Meta Content Library / API | Eligibility requires affiliation with a qualified academic or **non-profit** research institution ([Meta, updated Nov 16, 2026](https://developers.facebook.com/documentation/meta-content-library/get-access)). | **Not available** to GapScout. Do not scrape. |
| TikTok Research API | Applicants must be *"independent of commercial interests"* and affiliated with eligible academic or non-profit bodies ([TikTok](https://developers.tiktok.com/products/research-api)). | **Not available.** |
| Meta Graph API (Pages) | Page data access is generally limited to Pages you manage or that authorize your app. I did not re-verify the current scope rules in this pass. | Phase 2: a customer connects Pages they own or manage. |

### 2.13 Open POI datasets: Overture Maps Places and Foursquare OS Places

| Dimension | Overture Maps Places | Foursquare OS Places |
|---|---|---|
| Content | Tens of millions of places: names, categories (\`taxonomy\`, \`basic_category\`), addresses, websites, and more. **No reviews.** | 100M+ global POIs, 1000+ categories. |
| License | **CDLA-Permissive-2.0 and Apache-2.0.** Contains no OSM data, so no ODbL share-alike. | The landing page says "open source" but shows no license text. Foursquare's Overture contribution is Apache-2.0. ⚖️ Confirm the OS Places license file before use. |
| Update | Monthly releases. \`categories\` was removed in Sept 2026 in favor of \`taxonomy\`. | Periodic. |
| Cost | Free. Download from cloud storage. | Free download. |
| **MVP** | **Core supply layer.** Count competitors by category and area, detect gaps, and track openings and closures across releases. | Alternative or supplement after the license is confirmed. |

Sources: [Overture Places guide](https://docs.overturemaps.org/guides/places/); [Overture attribution & licensing](https://docs.overturemaps.org/attribution/); [Foursquare OS Places](https://opensource.foursquare.com/os-places/).

### 2.14 Licensed and third-party commercial providers

| Provider | What it offers | Cost (verified unless noted) | Legal posture | Posture |
|---|---|---|---|---|
| **DataForSEO** | Google Reviews, Trustpilot and TripAdvisor reviews; Google Business Profile info. | Google Reviews *"Starting price $0.00075 per 10 reviews"*, which is about $75 per 1M reviews per the page title. GBP Business Info is $1.50 per 1,000 profiles on the standard queue, $5.40 live. | Resells data collected from platforms whose own terms restrict scraping and storage. ⚖️ Buying from a reseller does not cure the upstream terms. Google sued SerpApi on Dec 19, 2025 for circumventing scraping protections. | **Not for MVP core.** Consider only after counsel review, with vendor warranties and indemnity. |
| **Outscraper** | Scraped Google Maps places and reviews. | Not verified in this pass. | Outscraper's terms put legal compliance on the user: *"You may not use our products for any illegal or unauthorized purpose nor may you ... violate any laws ... (including but not limited to copyright laws)."* No license grant for upstream platform content was found. ⚖️ | **Avoid.** |
| **Bright Data** | Scraped datasets and collection tools. | Not verified. | Same upstream-terms issue. Litigation history exists on both sides; not reviewed in depth here. ⚖️ | **Avoid for MVP.** |
| **SafeGraph via Dewey** | POI and places data. | Not verified. | Dewey's standard subscription terms (updated Nov 20, 2026) limit data to *"academic, non-commercial research"* with *"No commercial use."* Commercial use would need a direct SafeGraph commercial license. | Phase 2 option. Overture already covers POI needs for free. |
| **Foursquare Places API** | Commercial Places API. | Pricing page reviewed shows spatial products, not API call pricing. Not verified. | Commercial terms apply. | Phase 2 alternative to Overture if freshness matters. |
| **Yelp Data Licensing / Insights** | Licensed Yelp data for commercial analytics. | Quote only. | The sanctioned route for Yelp data. | Phase 2, if budget allows. |

Sources: [DataForSEO Reviews pricing](https://dataforseo.com/pricing/reviews); [DataForSEO Google My Business pricing](https://dataforseo.com/pricing/business-data/business-data-api); [Outscraper Terms](https://outscraper.com/terms-of-service/); [Dewey subscription terms](https://docs.deweydata.io/article/subscription-terms); [Google on the SerpApi lawsuit, Dec 19, 2025](https://blog.google/innovation-and-ai/technology/safety-security/serpapi-lawsuit/); [Foursquare pricing](https://foursquare.com/pricing/).

### 2.15 First-party and customer-authorized data

| Source | Notes | Posture |
|---|---|---|
| **GapScout surveys and interviews** | You own the data, subject to consent, privacy notice and CCPA duties toward respondents. | **Core.** Ask about willingness to pay, unmet needs and travel-for-service behavior. |
| **Business-owner review exports** | An owner can export or supply reviews of their own business, for example a Google Business Profile data download. ⚖️ Confirm the owner has the right to share them and that platform terms allow the owner's downstream use. | **Core for agency and SMB workflows.** |
| **Agency client data** | Agencies upload client performance data or reviews under a data-processing agreement. | **Core.** |
| **Public business websites** | Factual business info such as services and hours. Respect robots.txt and site terms. Facts are generally not copyrightable, but compilations may be. ⚖️ | Limited, manual use. |
| **CSV/JSON import** | Keeps the product working independently of API approvals. | **Required MVP feature.** |

---

## 3. Recommended MVP data stack

| Layer | Source | Why it is permitted | Stored? |
|---|---|---|---|
| Supply / competitors | Overture Places | CDLA-Permissive-2.0 / Apache-2.0 | Yes |
| Supply dynamics | SF Registered Business Locations; SCC DEH food facilities | PDDL (SF); SCC terms to confirm | Yes |
| Demand potential | Census ACS | Public, commercial use allowed with notice | Yes |
| Establishment baselines | Census CBP / ZBP | Same | Yes |
| Economy / wages / prices | BLS | Public, with citation duties | Yes |
| Consumer voice | First-party surveys; customer and agency uploads | First-party or authorized | Yes, with PII stripping |
| Optional counts | Google Places Aggregate | Customer Values allowed; 30-day count cache | Derived values only |
| Optional live display | Google Places Details | Display only, place_id stored | place_id only |
| **Excluded from MVP** | Yelp API, Reddit, X, Nextdoor, TripAdvisor, Meta, TikTok, scraped resellers | Terms prohibit commercial analytics, AI ingestion, storage, or access | — |

## 4. Engineering implications

- Tag every record with \`source\`, \`license\`, \`retrieved_at\`, \`expires_at\` and \`attribution_text\`. Enforce expiry with scheduled deletion jobs: Google lat/lng at 30 days, any Yelp content at 24 hours if ever licensed.
- Keep Google content in an isolated display cache. Never join it into LLM prompts or training and evaluation sets.
- Build connector interfaces so a licensed provider (for example Yelp Insights) can be added later without schema changes.
- Show attribution footers: Census notice, BLS disclaimer plus retrieval date, Overture credit, and Google attribution when Google content is displayed.

## 5. Open items

1. Yelp's official price list and Data Licensing pricing could not be fetched. Third-party figures are used and labeled.
2. Santa Clara County dataset terms of use and the Foursquare OS Places license are unconfirmed.
3. Other Bay Area city portals are not yet audited.
4. ⚖️ Counsel should confirm whether LLM inference on Google Places content is permitted. The design avoids the question by not doing it.
