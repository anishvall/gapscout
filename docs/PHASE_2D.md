# Phase 2D | GapScout validation, December 22, 2026

## What the financial complaint pilot found

The [aggregate snapshot](cfpb.json) covers complaints received December 23, 2024 through December 22, 2026. Each cell is a count of published complaints, with the leading issue count in parentheses. The three scopes overlap. Never sum across columns.

| Product and leading issue | San Jose 13 ZIPs | Santa Clara County 29 ZIPs | California |
|---|---:|---:|---:|
| Checking/savings · account management | 331 (192) | 676 (375) | 23,492 (13,806) |
| Cards · purchase shown on statement | 425 (128) | 979 (329) | 28,033 (8,735) |
| Mortgage · payment process | 50 (31) | 95 (51) | 7,174 (3,433) |
| Vehicle · managing loan or lease | 55 (20) | 93 (32) | 5,047 (1,458) |
| Student · lender or servicer | 43 (24) | 76 (42) | 3,959 (2,437) |
| Payday/title/personal/advance · unexpected fees or interest | 45 (14) | 69 (17) | 3,936 (1,005) |
| **Selected total** | **949** | **1,988** | **71,641** |

- Cards make up 44.8% of the San Jose sample, 49.2% of the wider sample and 39.1% statewide. Try interviewing people about how they identify unfamiliar purchases, what happened when they disputed one and whether anyone paid for help.
- Payment processing accounts for 62% of San Jose mortgage complaints versus 47.9% statewide. With only 50 local mortgage complaints, test this with borrowers before drawing conclusions. Ask about payment confirmation, timing and failed attempts.
- In the San Jose sample, Bank of America appears in 63 checking/savings complaints and Citibank in 57 card complaints. The separate issue and company totals cannot attribute a specific problem to either firm. Obtain issue-by-company counts and customer exposure denominators before comparing performance. No verified competitor weakness or purchase demand follows from these counts.

## Reproduction and safeguards

From backend with Python and curl, run `python -m app.finance_pilot --end 2026-12-22 --output ../docs/cfpb.json`. This is a manual network operation. Offline inspection only needs the JSON. The connector checks API license, shard status, total accuracy, product totals and update consistency within an area. It retains up to four issues and companies per selected product with at least five observations each. Under-five product buckets are omitted. The API sends a single example hit with each aggregate query. It is discarded in memory. No individual complaints, addresses or consumer IDs are in the snapshot.

[CFPB](https://www.consumerfinance.gov/data-research/consumer-complaints/) permits public reuse and the API metadata identified CC0. [September 2026 release notes](https://cfpb.github.io/api/ccdb/release-notes.html) document narrative removal. No text extraction, sentiment analysis or personal profiling was performed. Keep this dataset isolated from scoring. Complaint categories cannot verify purchases, intent, local service shortages or willingness to pay.

The ZIP lists and exact API queries are in the snapshot. Local lists use the app catalog plus four San Jose ZIPs. They are incomplete postal samples, with possible boundary overlap, missing or masked ZIPs and no exact city or county claim. California uses the state filter. Complaints reflect reporting behavior, product mix, publication delays and differing customer bases. Recent periods can change on refresh. No population rates or statistically representative estimates are implied.

## Survey geography

The public response form now asks for an optional service city and ZIP. It omits the survey creator's target location. The response API accepts a complete coordinate pair or neither. Imported coordinates come from mapped columns. Only map location columns describing the relevant service location. An import cannot prove who supplied a point.

Use the existing authenticated `GET /api/consumer/feedback` and `POST /api/consumer/uploads` filters. For survey files select `first_party_survey`, map text, city, postal_code, latitude and longitude as available, and supply the required rights declaration. Do not import paid panels as first-party records to bypass licensing. Geography and commercial eligibility are separate checks.

| Input | Match |
|---|---|
| city=San Jose | Recognized reported city |
| postal_code=95123 | Same five digits, including ZIP+4 |
| lat=37.33&lng=-121.89 | Same point |
| lat=37.33&lng=-121.89&radius_miles=5 | Reported coordinates within five miles |

Combined filters intersect. See `geographic_scope.reported_precision` for the most precise available field per matched record. Legacy survey rows without location provenance remain visible without filters and are excluded from scoped results. Missing points stay out of radius research. A ZIP match does not establish city limits, residence or distance. These filters do not change the commercial research engine into a ZIP-only ranking engine.

## Acquisition economics

Run `python -m app.data_economics --customers 20 --price 99 --rows 1000` in backend. All values below are hypothetical for one month. Assume $25/hour acquisition labor, $9/customer delivery, $100 overhead, 20 customers and one reusable dataset. Reuse requires actual rights. If a merchant allows only its own analysis, model the cost separately for each client. Usable means eligible after rights, location, quality and duplicate screening for the specified purpose.

| Source | Cash | Hours | Usable | Loaded $/usable | Gross margin | Break-even customers |
|---|---:|---:|---:|---:|---:|---:|
| Public context only | $0 | 2 | 900 | 0.056 | 88.4% | 2 |
| Merchant partnership | $0 | 8 | 700 | 0.286 | 80.8% | 4 |
| First-party survey | $0 | 12 | 800 | 0.375 | 75.8% | 5 |
| Pollfish scenario | $2,000 | 3 | 750 | 2.767 | −13.9% | 25 |
| Prolific scenario | $960 | 4 | 600 | 1.767 | 37.4% | 13 |
| Licensed feed placeholder | $1,500 | 3 | 650 | 2.423 | 11.4% | 19 |

Loaded cost includes cash and acquisition labor. Gross margin deducts loaded cost and delivery from revenue. Break-even rounds (loaded cost + overhead) / (price − delivery) up. Assumes no acquisition costs for customers, taxes, refunds or churn. Public context has zero qualifying purchasing records. No panel feasibility or vendor quote was obtained. [Pollfish](https://www.pollfish.com/pricing/) starts at $0.95. The $2 targeted case and [Prolific](https://www.prolific.com/pricing) $0.96 all-in case are sensitivity inputs. Replace licensing with an actual quote via `--license-fee`.

## Pollfish decision

Hold procurement. Reviewed [Researcher Terms](https://www.pollfish.com/terms/researcher) ([source](https://github.com/pollfish/docs/blob/master/terms/researcher.md), revision dated September 26, 2023). Recheck the operative agreement before ordering.

- Part A §1.2 and §6.1 assign ownership of survey questions and answers to the researcher. §6.2 preserves a limited perpetual license for Pollfish.
- Pre-existing demographics including panel ZIP can fall under §6.3. Pollfish retains ownership and the license has marketing-purpose and contractual limits. Keep these fields separate from direct answers.
- §7.3 and Appendix A address controller duties, disclosure, retention and transfers of personal data. Minimize location detail, define deletion dates, and avoid identifiers.
- I found no explicit blanket permission covering model training, external AI processing, permanent retention of personal data or resale of geographic dashboards combining panel metadata and answers. Confirm each intended use, including embeddings, de-identified commercial reports and third-party processing, in writing before enabling a feed. Keep exports out of Git.

Start with a single authorized merchant's own feedback or consented responses. Measure the share that survives location and rights checks and whether a merchant acts on a finding before paying for more coverage.
