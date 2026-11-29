# Market, product, and competitive research

## 1. The wedge

The most decision-relevant fact about a parcel is not its price; it is what the owner is legally allowed to do with it. That fact exists in municipal code and GIS, but it is scattered, unreadable, and jurisdiction-specific. The agent in the living room usually cannot cite it. Buyers ask AI first, and generic AI confidently repeats stale rules.

**ZoningIQ's wedge:** convert "you could probably add an ADU" into "here is the code section, the setback, the effective date, and an approval band based on comparable local cases." That is a trust event that wins listings and kills bad parcels before architects are paid.

> The brief's statistic that "88% of AI summaries cite three or more sources" is a user-supplied thesis. It is reproduced here as a hypothesis, not as an independently verified fact; validate before using it in external material.

## 2. Why 2026 (policy tailwinds)

- California recodified its ADU law into Gov. Code Chapter 13 (§§ 66310-66342) effective 2024, with further amendments effective **2026-01-01** (AB 1170, SB 543). See `DATA_SOURCES.md`.
- Missing-middle reforms, parking-minimum repeals, and accessory-structure rules are moving city by city.
- The rate of change exceeds the refresh cycle of MLS data and of general-purpose AI training data.

Implication: the durable asset is not a static answer; it is a **citing, date-stamped, re-verifiable pipeline** plus a jurisdiction adapter network.

## 3. Buyer personas

| Persona | Job to be done | What they pay for |
|---|---|---|
| Listing agent | Differentiate a listing with defensible potential | Trust event, one-page sheet, faster listing win |
| Buyer / investor | Avoid paying for illegal "potential" | Variance-risk brief, kill bad parcels early |
| Small builder | Kill bad parcels before design spend | Geometry engine, entitlement probability |
| Planning department | Reduce confused applications | Cleaner pre-application questions |
| Lender / underwriter | Collateral with legal use risk | Permit history, code compliance evidence |

## 4. Competitive landscape (directional — validate with live diligence)

| Category | Typical strength | Typical gap | ZoningIQ position |
|---|---|---|---|
| Municipal GIS viewers | Authoritative base zoning | No proposed-scope testing, no citations in plain language, no cross-jurisdiction UX | Sits on top as the interpretation layer; cites the GIS |
| Municipal code / eCode sites | Exact text | Unreadable, no parcel join, no effective-date diff | Pulls text and attaches it to a parcel and a question |
| MLS / listing platforms | Parcel + listing context | Rarely encode entitlement feasibility; static "potential" claims | Claim-check layer: tests the agent's statement |
| National zoning atlases | Broad comparative data | Coarse (often municipal-level, not parcel-level), limited permitting history | Parcel-level engine + precedent + permits |
| General-purpose AI assistants | Fluent, fast | No authoritative source of truth; stale rules; hallucinated certainty | Captured citations, verification badges, explicit refusal |
| Architecture / permit consultants | Human judgment, accountability | Expensive, slow, not self-serve | Self-serve triage; escalate to humans with a prepared brief |

**Honest caveat:** the category table above is positioning, not measured market share. The tables below are sourced 2026 observations and should be used instead of the hypotheses where they conflict.

### 4.1 Verified API landscape (retrieved 2026-11-29)

| Player | Capability | Source |
|---|---|---|
| Zoned (Australia) | Zoning/planning rules with `source_clause`, `what-if`, strata, yield and residual land value over `/v1`; vector tiles | https://zoned.com.au/api |
| Regrid + Zoneomics | Standardized US zoning polygons, permitted uses, development controls, raw code + ordinance link, monthly updates, `zoning_data_date`, `NZ` | https://regrid.com/zoning |
| LightBox Zoning API v1.7.0 | Lookup by zoning ID, parcel ID, address and spatial geometry; map tiles | https://developer.lightboxre.com/apis/zoning |
| Isopleth | 88,423,792 parcels, 35 states + DC (2026-10-29), publisher/licence/vintage per state, MCP endpoints | https://isopleth.dev/docs/parcels |
| USZoning | `zone-lookup`, parcels, rezoning, `feasibility` and `hearing-calendar` announced | https://www.uszoning.com/developers |

### 4.2 Verified demand-side data

Pew's October 2026 review of all 346 US cities ≥100k population: 276 (80%) allow an ADU; 118 (43%) of those impose at least one significant restriction; 49 do not allow ADUs in the main single-family district, 27 require a special use permit, 71 require owner occupancy, 81 require parking in most cases. Permissive ordinances produced 81 ADU permits per 100k residents in 2025, 11× restrictive cities and 75× cities with no law (26 per 100k outside California, still 3× and 23×). 22 states had ADU preemption laws as of August 2026, and 131 of 158 permissive cities (83%) are in those states. 266 of 346 cities revised an ADU ordinance since 2016. Source: https://www.pew.org/en/research-and-analysis/reports/2026/10/accessory-dwelling-units-can-meaningfully-boost-housing-supply

Pew's 2026 state reform roundup: about one-third of states passed significant housing reform (WA SB 6026, NH HB 1588, NC S 445, CA AB 2074, KS SB 418, ID SB 1352). Source: https://www.pew.org/en/research-and-analysis/articles/2026/10/29/more-states-have-embraced-housing-policy-reform-in-2026

AEI (22 Oct 2026): 29 legislatures with 62 bills aligned to playbook options 1–3; 41 legislatures with 129 bills aligned to KISS. Source: https://www.aei.org/wp-content/uploads/2026/10/AEI-2026-State-Housing-Supply-Legislation-Update-10.22.2026-final.pdf

### 4.3 Search and AI visibility, 2026

Google's own guidance says SEO remains relevant to generative search (RAG grounding + query fan-out), treats AEO/GEO as SEO rather than a new discipline, rewards non-commodity first-party content, and warns against scaled content abuse and inauthentic mention-seeking: https://developers.google.com/search/docs/fundamentals/ai-optimization-guide

Vendor studies are directional and conflict in places: Surfer reports AI Overviews on 47% of 400k+ queries with 52% of cited sources also ranking top 10, while a separate Surfer analysis in the same piece reports 67% of cited pages outside the top 10; Ahrefs found fewer than 40% in a March review with changed methodology. Surfer's 57k-URL study found cited pages had 31% fact coverage vs 24%, and pages with 10+ facts were cited at more than twice the rate of pages with fewer than 5. Seer reports ~11 sources per AI Overview; HeyTony found 45% of cited pages appeared only once across repeated days. Treat these as unstable signals, not laws. Sources: https://surfer.ai/blog/seo-trends-2026/ , https://searchengineland.com/ai-overviews-content-adapt-502641

**Product implication:** the moat is retrievable, date-stamped facts and entity consistency, not rankings. ZoningIQ's `/law/changes` hub, JSON-LD analysis pages and citable fact atoms implement this.

## 5. Differentiation

1. **Provenance-first output** — every claim has a source, section, effective date, and verification status. The tool refuses to answer when it has no supported data.
2. **Feasibility, not recitation** — proposed scope is tested against setbacks, FAR, coverage, and height, returning fits / doesn't fit / needs variance with margins.
3. **State-law override engine** — state ADU ceilings and floors are applied against local rules rather than merely summarized.
4. **Defensible probability band** — Wilson interval over similar local cases, with explicit sample size and confidence label; no band when there are no cases.
5. **Permit close-out check** — distinguishes "built" from "built legally and signed off."
6. **Change watch** — pending ordinances that would change feasibility are surfaced at decision time.
7. **Claim checker** — ingests the listing agent's statement and grades it against the analysis.

## 6. Data moat and flywheel

- Each jurisdiction adapter is expensive to build but reusable; the adapter library compounds.
- Every analysis produces structured inputs/outcomes that can be fed back as precedent records (with human verification).
- Verified effective-date diffs become a proprietary "what changed" timeline.
- Agents who trust the one-page sheet distribute it; distribution creates more case outcomes.

## 7. Monetization hypotheses

- Free: single-address feasibility with watermarked sheet.
- Pro (~$49-99/mo): unlimited analyses, claim checks, PDF sheets, change-watch alerts.
- Team / brokerage: brandable sheets, listing integration, portfolio watchlists.
- Municipal / lender: white-label pre-application triage (higher ACV, longer cycle).

Validate price sensitivity with agent interviews before committing.

## 8. Risks and mitigations

| Risk | Severity | Mitigation |
|---|---|---|
| Incorrect or stale code | Critical | Verification badges, effective dates, quarterly re-verification, disclaimers, no guessing |
| Legal-advice exposure | High | Explicit "not legal advice"; require human confirmation; audit trail of sources |
| Coverage gaps | High | Honest data-gap output; jurisdiction adapter roadmap; no inferred zoning |
| Geocoder imprecision | Medium | Show matched address; coordinates informational only; allow APN/zone override |
| Small precedent samples | Medium | Wilson interval; confidence labels; suppress band below n=1 |
| Adoption friction | Medium | One-page artifact agents can actually use in a listing conversation |

## 9. Validation plan

1. Interview 15 agents and 5 small builders: capture real "potential" claims and compare to ZoningIQ output.
2. Pick 3 jurisdictions and obtain authoritative datasets; measure precision/recall of zone resolution against planning staff determinations.
3. Backtest the precedent band: hold out known decisions and measure calibration (does the stated band contain the outcome at the expected rate?).
4. Time-to-value: target under 60 seconds from address to one-page sheet.
5. Trust test: ask agents whether they would send the sheet to a buyer; measure objections.

## 10. Roadmap

- **Now (v1.0):** verified CA state ADU engine, live geocoding, full pipeline, one-page sheet, API, tests.
- **+30 days:** 3 real jurisdiction adapters with adopted code text and effective dates; snapshot verification.
- **+60 days:** real permit + precedent feeds; backtested calibration report; change-watch alerts.
- **+90 days:** additional states, agent-facing claim-check automation, brokerage pilot, audit log export.

## 11. Definition of done for a real jurisdiction

A jurisdiction is "supported" only when: adopted code text is captured with URL and effective date; parcel-to-zone join is tested against a staff determination; permits and precedent are joined by APN; and the dataset's verification status is set to `snapshot` with a captured-at date. Until then it stays `illustrative` and the UI says so.
