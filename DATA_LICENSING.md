# GapScout — Legal, Privacy & Compliance Matrix (DATA_LICENSING.md)

**Workstream:** Agent 10 — Legal, Privacy & Compliance
**Prepared:** Tuesday, Dec 22, 2026 (PT)
**⚠️ This is a practical engineering and risk guide, not legal advice.** ⚖️ marks issues that need **qualified counsel**, ideally California technology, privacy and IP counsel, **before commercial launch**.

---

## 1. Compliance matrix

| Area | Key verified rules | Risk to GapScout | Practical position |
|---|---|---|---|
| **Yelp API terms** | License limited to display on consumer-facing platforms. No storage beyond **24 hours**. No commercial purpose or metrics without written consent. **No ingesting Yelp Content into any Generative AI model** (§9.4). ([Yelp API Terms, Sept 22, 2026](https://terms.yelp.com/developers/api_terms/20260922_en_us/)) | Breach of contract, API termination, and loss of a data source. A paid analytics product built on Yelp data would conflict directly. | Exclude Yelp from the MVP. Negotiate a Data Licensing agreement only if Yelp data proves essential. |
| **Google Maps Platform** | No scraping. No caching except as permitted. Places lat/lng may be cached 30 days, and place_id may be stored. No creating content from Google Maps Content, including use to train, test, validate or fine-tune ML/AI. Places may not be shown on a non-Google map. Places Aggregate counts may become transformed "Customer Values". ([Terms](https://cloud.google.com/maps-platform/terms), [Service Specific Terms](https://cloud.google.com/maps-platform/terms/maps-service-terms)) | Losing the Google key, and contract claims. Building a stored Google-derived review corpus is prohibited. | Store place_id only. Keep Google data out of the analytics and LLM pipeline. Use Aggregate counts only in transformed scores. |
| **Reddit** | Approval is required for any data access. Commercial use needs explicit written approval. No revenue from the API without written approval. No AI training on User Content without rightsholders' permission. Delete derived data and models on termination. ([Data API Terms](https://redditinc.com/policies/data-api-terms), [Responsible Builder Policy](https://support.reddithelp.com/hc/en-us/articles/42728983564564-Responsible-Builder-Policy)) | Contract breach and access revocation. | Exclude unless approved in writing. |
| **X** | No training or fine-tuning a foundation or frontier model. No use of X Content or derivative analysis to target ads outside X. Delete on removal or termination. $0.005 per post read. ([Developer Agreement](https://docs.x.com/developer-terms/agreement), [Pricing](https://docs.x.com/x-api/getting-started/pricing)) | Terms breach. The ad-targeting clause conflicts with prospecting use cases. | Exclude from the MVP. |
| **TripAdvisor** | Only location_id may be cached. No storing or indexing other content. ([Caching Policy](https://tripadvisor-content-api.readme.io/reference/caching-policy)) | Cannot support persistent analytics. | Exclude. |
| **Meta / TikTok research tools** | Limited to qualified academic or non-profit researchers. ([Meta](https://developers.facebook.com/documentation/meta-content-library/get-access), [TikTok](https://developers.tiktok.com/products/research-api)) | Ineligible. Scraping would breach platform terms. | Exclude. |
| **Scraping and resellers** | Google sued SerpApi on Dec 19, 2025, alleging circumvention of security measures protecting content in search results. ([Google blog](https://blog.google/innovation-and-ai/technology/safety-security/serpapi-lawsuit/)) Reseller terms put compliance on the buyer ([Outscraper Terms](https://outscraper.com/terms-of-service/)). | Contract and anti-circumvention claims, and supply cut-off. Whether buying scraped data creates liability for the buyer is fact-specific. ⚖️ | Do not use scraped data in the MVP. |
| **Census / BLS** | Commercial use allowed. Census requires its non-endorsement notice. BLS requires the retrieval date and its disclaimer. Do not re-identify Census respondents. ([Census ToS](https://www.census.gov/data/developers/about/terms-of-service.html), [BLS ToS](https://www.bls.gov/developers/termsOfService.htm)) | Low. Attribution failures only. | Use, with automated attribution footers. |
| **Overture Places** | CDLA-Permissive-2.0 / Apache-2.0, with no OSM share-alike. ([Overture](https://docs.overturemaps.org/guides/places/)) | Low. Keep license notices. | Core supply layer. |
| **Municipal data** | SF Registered Business Locations is PDDL ([DataSF](https://data.sf.gov/Economy-and-Community/Registered-Business-Locations-San-Francisco/g8m3-pdis)). Other portals vary. | License mismatch. Owner names may be personal data. | Check each dataset's license. Suppress owner names. |
| **Copyright in reviews** | Review text is generally protected by copyright held by its author or platform. US fair use (17 U.S.C. §107) is a fact-specific, four-factor defense. Aggregated statistics and themes are more transformative than reproduced text. Contract terms can restrict use even where copyright law might allow it. ⚖️ | Infringement claims from platforms or authors. Contract claims. | Store derived labels and aggregates, not full review text, unless the source license allows it. Quote short excerpts only as evidence, with a link to the source. ⚖️ |
| **CCPA/CPRA** | Applies to for-profit "businesses" meeting thresholds: prior-year gross revenue over $25M, inflation-adjusted to **$26,625,000 for 2025–2026** and **$28,488,750 from Jan 1, 2027**; or buying, selling or sharing PI of 100,000+ consumers or households; or 50%+ of revenue from selling or sharing PI. "Personal information" includes names, online identifiers and inferences. Deidentified or aggregate information is excluded. The B2B exemption became inoperative **Jan 1, 2023**. ([Civ. Code §1798.140](https://california.public.law/codes/civil_code_section_1798.140), [§1798.145](https://california.public.law/codes/civil_code_section_1798.145), [CPPA thresholds](https://cppa.ca.gov/regulations/cpi_adjustment.html)) | GapScout will likely be below the thresholds at launch. Customers and enterprise buyers may still require CCPA-grade practices. Reviewer usernames, sole-proprietor owner names and survey respondents are PI. | Comply voluntarily from day one: notice, minimization, deletion, no sale or sharing. |
| **Data broker (Delete Act)** | A data broker is a business that *"knowingly collects and sells to third parties the personal information of a consumer with whom the business does not have a direct relationship"*. Brokers must register annually; the fee is **$6,000** plus processing. They must process DROP deletion requests: every 45 days from Aug 1, 2026, and **at least every 30 days from Jan 1, 2027** under AB 883. Penalties are $200/day for failing to register and $200/day per request for failing to delete. ([CalPrivacy DROP](https://privacy.ca.gov/drop-for-data-brokers/)) | Low **if** GapScout never sells personal information and publishes only aggregated business-level insights. Risk rises if it sells contact lists of owners, reviewers or consumers, or profile-level data. ⚖️ | Never sell or share personal-level data. Sell aggregates only. Counsel to confirm GapScout is not a "data broker" under its actual data flows. |
| **Geographic privacy** | Under CCPA, "precise geolocation" is sensitive personal information. It means device-derived location within a radius of 1,850 feet or less. Separately, Google Places Aggregate bars use for housing, employment, credit or insurance decisions about individuals. | Low if GapScout uses area-level market data, not device location of individuals. Risk rises if user device location or individual movement data is collected. | Analyze by neighborhood, ZIP, tract or H3 cell. Do not collect end-user precise location. Never infer where individuals live or go. |
| **Defamation / commercial disparagement** | Publishing false statements of fact that harm a business's reputation can create liability. **Opinion** based on disclosed facts is generally better protected than assertions of fact. California's anti-SLAPP statute (CCP §425.16) can strike claims arising from speech on public issues, with fee-shifting, but it is not a guarantee. ([CCP §425.16](https://california.public.law/codes/ca_civ_proc_code_section_425.16)) Truth is a defense. ⚖️ Section 230 immunity for republishing user content is nuanced and should not be relied on for GapScout's own scores. | Labeling a named business "vulnerable", "weak", "failing" or a "bad operator", especially in agency prospect lists sold to third parties, invites demand letters. So do AI-hallucinated complaints. | Score **markets, categories and themes**, not named businesses' worth. For named businesses, show factual, sourced metrics ("38% of sampled reviews mention wait times") with sample size and date range. Offer a business correction and dispute process. |
| **Earnings / profit claims (FTC)** | The FTC Act requires a reasonable basis for objective claims. The Business Opportunity Rule (16 CFR 437.4) requires written substantiation for earnings claims and bars industry earnings information that exceeds typical purchaser experience, **when made in connection with selling a business opportunity**. ([eCFR §437.4](https://www.ecfr.gov/current/title-16/chapter-I/subchapter-D/part-437/section-437.4)) California's Unfair Competition Law also prohibits deceptive claims. | "Estimated owner earnings", "profitable opportunity" or "expected startup profit" shown to entrepreneurs could be treated as unsubstantiated. ⚖️ Whether GapScout is a "business opportunity" seller is a counsel question. | Do not publish earnings or profit estimates in the MVP. If revenue potential is shown, present sourced ranges with methodology, data date and limitations, and label them "illustrative estimate, not a projection of your results". |

---

## 2. Platform ToS traps: summary

1. **Paying for an API is not a license to analyze.** Yelp sells API access yet bars commercial analysis and AI ingestion.
2. **Caching windows differ by platform:** 24 hours for Yelp, 30 days for Google Places lat/lng, no caching except location_id for TripAdvisor, 24 hours display refresh for Trustpilot.
3. **AI clauses are now common.** Yelp bars even prompting LLMs with its content. Google bars improving ML/AI models. X bars training foundation models. Reddit bars training without rightsholders' permission.
4. **Derived data can be restricted too.** Reddit requires deleting derived models on termination. X restricts derivative analysis used for ad targeting. Google restricts "content based on" its content.
5. **Termination for convenience.** Yelp may end subscriptions on 30 days' notice. Architect so that no single provider is a single point of failure.
6. **Resellers do not launder rights.**

---

## 3. Engineering guardrails (build these into the product)

**Data minimization and PII**
- [ ] Drop reviewer names, usernames, avatars, profile URLs and user IDs at ingestion. Keep only a salted hash if deduplication needs one.
- [ ] Run NER-based PII redaction on free text: person names, phone numbers, emails and home addresses. Keep business names.
- [ ] Suppress "Ownership Name" and sole-proprietor names from municipal datasets in all outputs.
- [ ] Do not collect precise device geolocation from users. Store only the search area they enter.
- [ ] Never infer sensitive traits (health, religion, politics and similar) from text.

**Aggregation-first analytics**
- [ ] Publish theme and category statistics at market level. Set a minimum sample threshold (assumption: at least 20 reviews or mentions per theme) before showing a percentage.
- [ ] Show sample size, date range, sources and confidence on every insight.
- [ ] Separate **explicit evidence** (quoted or counted statements) from **inferred conclusions**, and label each.

**Provenance, licensing and retention**
- [ ] Tag each record with source, license, retrieval time, expiry and attribution.
- [ ] Run automated expiry jobs: delete or refresh per source policy.
- [ ] Keep source-isolated stores so one provider's restrictions cannot leak into another's data. In particular, Google content must never enter LLM prompts or training sets.
- [ ] Honor deletion and removal notices from sources, such as deleted reviews, within the source's required window.
- [ ] Keep a CSV/JSON import path with an uploader attestation checkbox: "I have the right to upload and analyze this data."

**Attribution and disclaimers**
- [ ] Footer notices: Census non-endorsement statement; BLS retrieval date plus disclaimer; Overture/Foursquare license credits; Google attribution wherever Google content is displayed.
- [ ] Report disclaimer: "Insights are derived from limited samples of permitted sources and may not reflect all customer experiences. Not legal, financial or investment advice."

**Named-business safety**
- [ ] Replace evaluative labels ("weak", "vulnerable", "bad") with descriptive, measured ones ("higher share of complaints about X than category median").
- [ ] Never state or imply unlawful conduct by a business.
- [ ] Link every negative theme for a named business to its evidence and date range.
- [ ] Provide a public **business correction / dispute / opt-out** page with a response SLA (assumption: 15 business days). Log disputes.
- [ ] Do not let agency prospect exports include pejorative labels. Include factual observations and suggested service improvements instead.

**Claims and marketing**
- [ ] No "guaranteed" opportunity, profit or earnings language.
- [ ] Substantiate any performance marketing claim with internal records.

**Privacy operations**
- [ ] Privacy policy covering collection, use, LLM subprocessors and retention.
- [ ] Request channels for access, deletion and correction, with identity verification.
- [ ] Data-processing terms for agency and SMB uploads, stating no training on customer data without consent.
- [ ] Use LLM API tiers whose terms bar training on API data. Verify each provider's current terms.

---

## 4. Issues requiring qualified legal counsel before commercial launch ⚖️

1. Whether sending third-party platform content (Google, licensed Yelp) to LLM APIs for inference is permitted under each platform's terms and AI clauses.
2. Whether GapScout's aggregation, theme extraction and short quotations of reviews are fair use or otherwise lawful, and how this interacts with platform contracts.
3. Customer-authorized data: whether a business owner or agency may lawfully supply reviews of their own business, or their clients' businesses, for third-party analysis, and what warranties the upload attestation should carry.
4. Use of reseller or scraped review data (DataForSEO, Outscraper, Bright Data): buyer liability, indemnity and supply risk.
5. Defamation, trade libel and commercial disparagement exposure from named-business scoring and agency prospect lists. Also the design of the dispute and correction process.
6. Whether "estimated owner earnings", "profitability" or "opportunity" outputs, or marketing around them, trigger FTC substantiation duties or the Business Opportunity Rule, or California UCL exposure.
7. CCPA/CPRA applicability as GapScout grows; status of reviewer and sole-proprietor data; and **data broker** classification under the Delete Act given actual data flows.
8. Terms of Service, limitation of liability, indemnities and acceptable-use terms for GapScout customers, including agencies that reuse reports with their clients.
9. White-label terms: who is responsible for attribution and accuracy when agencies rebrand reports.
10. Trademark clearance for "GapScout" and any alternative names. The brief asks for this; it was not performed in this workstream.
11. Survey consent language and privacy notices for first-party research.
12. Municipal dataset reuse terms beyond SF (Santa Clara County, San José, and other cities).

---

## 5. Launch-readiness checklist

| Item | Owner | Done? |
|---|---|---|
| MVP data stack limited to permitted sources (see DATA_SOURCES.md §3) | Eng | ☐ |
| PII stripping and hashing implemented and tested | Eng | ☐ |
| Source license and expiry metadata plus deletion jobs | Eng | ☐ |
| Attribution footers rendered in app and PDF exports | Eng | ☐ |
| Named-business neutral language review of UI copy | Product + counsel | ☐ |
| Business dispute/correction workflow live | Support | ☐ |
| Privacy policy, ToS, upload attestation drafted and reviewed | Counsel | ☐ |
| No earnings or profit claims in product or marketing | Marketing | ☐ |
| Counsel sign-off on items in §4 | Founder | ☐ |
