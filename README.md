# ZoningIQ™

**Parcel-level zoning and entitlement feasibility — address in, cited answer out.**

![Python](https://img.shields.io/badge/Python-3.13-blue) ![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688) ![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0-orange) ![Tests](https://img.shields.io/badge/tests-62%20passed-brightgreen) ![Lint](https://img.shields.io/badge/ruff-mypy-green) ![License](https://img.shields.io/badge/license-MIT-green) ![Data policy](https://img.shields.io/badge/data-captured--snapshots-yellow) ![Real-time](https://img.shields.io/badge/real--time-NO-red)

> The highest-value fact about a parcel is not its price. It is what you are **legally allowed to do with it**. ZoningIQ turns that fact into a fast, cited, date-stamped answer that an agent, buyer, or small builder can actually use. Every fact carries a `captured_at` timestamp, an effective date and a verification class. ZoningIQ does **not** claim real-time coverage or 100% accuracy. When it does not know, it says so.

---

## Table of contents

1. [Executive summary](#1-executive-summary)
2. [The problem](#2-the-problem-the-most-valuable-hidden-fact-in-real-estate)
3. [Why 2026](#3-why-2026)
4. [What the tool returns](#4-what-the-tool-returns)
5. [Quick start](#5-quick-start)
6. [Honest data policy](#6-honest-data-policy-read-this-first)
7. [Architecture](#7-architecture)
8. [Repository layout](#8-repository-layout)
9. [Engine deep dives](#9-engine-deep-dives)
10. [Data model](#10-data-model)
11. [API reference](#11-api-reference)
12. [Web application](#12-web-application)
13. [Configuration](#13-configuration)
14. [Testing and verification](#14-testing-and-verification)
15. [Deployment](#15-deployment)
16. [Competitive analysis](#16-competitive-analysis)
17. [Business impact](#17-business-impact)
18. [Security, privacy, and legal posture](#18-security-privacy-and-legal-posture)
19. [Known limitations](#19-known-limitations)
20. [Roadmap](#20-roadmap)
21. [Contributing](#21-contributing)
22. [References](#22-references)
23. [License](#23-license)

---

## 1. Executive summary

ZoningIQ is a full-stack, working application that answers the question that decides whether a deal is a deal: *"What can I actually build here?"*

It resolves a parcel's zoning district, tests a proposed scope against dimensional standards, checks accessory-dwelling-unit (ADU) eligibility against state-law overrides, searches local precedent to produce a defensible approval-probability band, reads permit history for close-out status, watches pending ordinances, and emits a one-page **"Can I do this?"** sheet.

An agent who opens a listing with ZoningIQ stops saying *"you could probably add an ADU"* and starts saying *"here is the code section, here is the setback, here is the effective date, and here is an approval band based on comparable local cases."* That is a trust event that wins listings. Small builders use it to kill bad parcels before paying architects. Buyers stop paying for "potential" that is not legal. Planning departments field fewer confused applications.

The engineering thesis is equally important: **the durable asset is not an answer, it is a provenance pipeline**. Every claim carries a source URL, a code section, an effective date, and a verification status. When the tool does not know something, it says so instead of guessing.

---

## 2. The problem: the most valuable hidden fact in real estate

Real-estate tooling is exceptionally good at price, comparables, days-on-market, and property condition. It is remarkably bad at **legal possibility**.

The information exists:

- Municipal codes define permitted, conditional, and prohibited uses.
- Zoning ordinances define FAR, lot coverage, setbacks, and height limits.
- State statutes preempt local rules that try to block ADUs and missing-middle housing.
- Planning departments hold variance and entitlement decisions with outcomes.
- Building departments hold permit histories that show what was actually built and closed out.

But that information is scattered across unreadable PDFs, eCode sites, GIS viewers, and open-data portals. Nobody had turned it into a small **address-in / answer-out** tool for the people who need it at the moment of a decision.

Meanwhile, buyers increasingly ask general-purpose AI first. Those systems are fluent but not authoritative: they repeat rules from years ago and cite three or more sources, so a single outdated zoning blog post can become "consensus" about a specific parcel. (**Note:** the "88% of AI summaries cite three or more sources" statistic in the original product brief is treated here as a hypothesis to validate, not as an independently verified fact.)

### Design principles

1. **Provenance over fluency** — no uncited claims, ever.
2. **Feasibility over recitation** — test the proposed scope, do not just quote the code.
3. **State law over local inertia** — apply statutory overrides, not stale local ordinances.
4. **Honest uncertainty** — confidence bands widen when data is weak; no band when there are no cases.
5. **Refusal over fabrication** — unsupported jurisdiction means an explicit data gap.

---

## 3. Why 2026

- California's ADU law sits in Government Code Chapter 13 (§§ 66310–66342). Article 2 (§§ 66314–66331) was added by Stats. 2024, Ch. 7; § 66314 was amended by Stats. 2025, Ch. 67, § 109 (AB 1170), effective **2026-01-01**, with further 2026 amendments from SB 543.
- **AB 956 (Ch. 791, Stats. 2026)** and **SB 1117 (Ch. 809, Stats. 2026)** were signed 2026-09-29 and take effect **2027-01-01** under Gov. Code § 9600. AB 956 raises the by-right detached ADU count on a single-family lot from one to two (each cappable at 800 sf, § 66323(a)(2)). SB 1117 limits impact fees on lots with up to two ADUs to the area above 750 sf (§ 66311.5(c)).
- About one-third of US states passed significant housing reform in 2026; 22 states now have ADU preemption laws (Pew, Oct 2026). Missing-middle reforms and parking-minimum repeals keep moving city by city.
- The rate of legal change now exceeds the refresh cycle of MLS data and of general-purpose AI training data.

This creates a structural advantage for a tool that re-fetches, hashes, diffs and re-cites current law rather than embedding answers in a static model. ZoningIQ ships a law-freshness job that downgrades a citation from `snapshot` to `stale_pending_review` when the official source text changes.

---

## 4. What the tool returns

For a single analysis, ZoningIQ produces:

| Output | Description |
|---|---|
| **Feasibility Score** | 0–100 weighted composite with a confidence band |
| **Buildable envelope** | Plain-language summary of the largest code-compliant footprint, FAR cap, and height cap |
| **Zoning resolution** | District code, name, category, ordinance summary, effective date |
| **Use matrix** | Permitted / conditional / prohibited with code citations |
| **Geometry verdicts** | Setbacks, FAR, lot coverage, height — each `fits`, `does_not_fit`, `needs_variance`, or `unknown`, with margins |
| **ADU eligibility** | State-law floor/ceiling checks and the specific conditions that kill most applications |
| **Approval band** | 90% Wilson interval over similar local cases, with sample size and confidence label |
| **Permit history** | What was built, when, and whether it was closed out / finaled |
| **Change watch** | Proposed or adopted ordinances affecting the district or use |
| **Claim checks** | The listing agent's statements graded against the analysis |
| **Variance-risk brief** | What you would have to argue and what similar cases did |
| **One-page sheet** | Printable HTML/PDF artifact for buyer, agent, or builder |
| **Source register** | Every cited source with citation ID, section, effective date, `checked_at` and verification status |
| **Execution timings** | Measured milliseconds for each backend function, persistence and total |

---

## 5. Quick start

```powershell
# Clone
git clone https://github.com/dipakjad1993/ZoningIQ.git
cd ZoningIQ

# Install
python -m pip install -r requirements.txt

# Run
.\run.bat
```

Open **http://127.0.0.1:8000** for the web UI, **http://127.0.0.1:8000/docs** for the OpenAPI UI, and click **Load demo** in the UI to populate a fully worked example.

Direct API call:

```powershell
curl -X POST http://127.0.0.1:8000/api/analyze ^
  -H "Content-Type: application/json" ^
  -d "{\"address\":\"200 N Spring St\",\"city\":\"Los Angeles\",\"state\":\"CA\",\"apn\":\"DEMO-LA-001\",\"intended_use\":\"ADU\",\"proposed_scope\":{\"proposed_structure\":\"detached_adu\",\"proposed_sf\":900,\"stories\":1,\"height_ft\":16,\"lot_area_sf\":5200,\"lot_width_ft\":50,\"lot_depth_ft\":104,\"front_setback_ft\":20,\"side_setback_ft\":4,\"rear_setback_ft\":4,\"existing_primary_sf\":1600},\"agent_claims\":\"You can add an ADU and rent it short-term.\"}"
```

Tests:

```powershell
python -m pytest -q
```

---

## 6. Honest data policy (read this first)

This tool is **architected** for production data, but it does **not** claim 100% accuracy or universal real-time coverage. That claim would be false and dangerous in a legal or underwriting context.

| Layer | Status in this build | Basis |
|---|---|---|
| Geocoding | **Live and real** — no API key | US Census Bureau geocoder, verified live during build |
| California ADU state law | **Captured snapshot** — exact sections, exact quotes, `captured_at`, `checked_at`, source hash | California Legislative Information (leginfo), HCD fact sheets |
| Enacted 2026 bills (AB 956, SB 1117) | **Captured snapshot**, effective 2027-01-01 | Chaptered bill text on leginfo |
| City zoning dimensions / use tables | **Illustrative demonstration data** | Seeded fixtures, labeled `illustrative` |
| Precedent cases / permits | **Illustrative demonstration data** | Seeded fixtures, labeled `illustrative` |

Every claim in every output carries one of these verification values:

| Value | Meaning |
|---|---|
| `live` | Retrieved from a live authoritative service at request time |
| `verified` | Checked against the cited official source and still fresh |
| `snapshot` | Captured from an authoritative source at a recorded `captured_at` and `checked_at` |
| `stale_pending_review` | Source hash changed; human re-verification required before it can be trusted |
| `illustrative` | Demonstration data — must never be relied on for a real decision |
| `superseded` | Replaced by a higher-verification or newer citation during deduplication |

Each citation also carries `citation_id`, `quote_exact`, `role`, `source_sha256`, `captured_at`, `checked_at` and `effective_date_precision`. The UI renders verification as colored badges. The engine **never** infers zoning from coordinates; parcel joins use point-in-polygon with a reported confidence, and an unmatched address returns an explicit data gap. See [`docs/DATA_SOURCES.md`](docs/DATA_SOURCES.md) for the verification register and re-verification procedure.

---

## 7. Architecture

```mermaid
flowchart TD
    A[Address / APN + scope + claims + as_of] --> B[Code Resolver]
    G[US Census Geocoder - cached, live] --> B
    P[Parcel point-in-polygon join] --> B
    B --> C[Use Matrix]
    B --> D[Geometry Engine v2]
    B --> E[ADU Eligibility incl JADU, conversion, AB 956]
    B --> F[Precedent Search]
    B --> H[Permit History]
    B --> I[Change Watcher]
    B --> O[Overlay Screening]
    B --> FE[Fee Engine incl SB 1117]
    B --> AC[ADU Combination Engine]
    C --> J[Role-weighted Scoring]
    D --> J
    E --> J
    F --> J
    H --> J
    I --> J
    O --> J
    FE --> J
    AC --> J
    LR[Law Registry + freshness job] --> E
    LR --> I
    J --> K[Report: print sheet, indexable web page, JSON-LD, claim checks]
    J --> L[(SQLite: analyses, provenance, audit, facts)]
```

### Request lifecycle

1. `POST /api/analyze` validates the request with Pydantic v2 (bounded claims, `as_of` date, area consistency). Auth and rate limiting are applied when enabled.
2. `CodeResolver` uses a cached live Census lookup, resolves jurisdiction by normalized entity, joins the parcel by APN/address or point-in-polygon with a reported confidence, and attaches captured citations.
3. Ten independent engines run against the resolved context and `as_of` date.
4. Citations are deduplicated by keeping the highest verification and newest `checked_at`.
5. `Scoring` computes a role-weighted composite and widens a **heuristic** band for weak inputs; precedent citations are excluded from source-quality scoring.
6. `Report` renders the variance brief, grades agent claims, and emits an indexable page with `Dataset` and `FAQPage` JSON-LD.
7. The result, fact atoms and an audit record are persisted; an idempotency key can replay the same result.

**Failure philosophy:** network failures, missing parcels, unknown jurisdictions, and absent limits degrade to `unknown` plus an explanatory gap — never to an invented value.

---

## 8. Repository layout

```text
ZoningIQ/
├─ app/
│  ├─ main.py                 FastAPI routes and lifespan seeding
│  ├─ config.py               pydantic-settings configuration
│  ├─ models.py               SQLAlchemy ORM entities
│  ├─ db.py                   engine, sessions, schema init
│  ├─ schemas.py              Pydantic request/response contract
│  ├─ providers/
│  │  ├─ base.py              geocoding protocol + citation factory
│  │  └─ geocoding.py         cached live US Census geocoder with backoff
│  ├─ engines/
│  │  ├─ utils.py             normalization, slug and use aliases
│  │  ├─ code_resolver.py     jurisdiction + zone + parcel join
│  │  ├─ use_matrix.py        permitted / conditional / prohibited
│  │  ├─ geometry.py          v2 setbacks, FAR, coverage, height, verdicts
│  │  ├─ adu.py               exact-quote state law, JADU, conversions, AB 956
│  │  ├─ precedent.py         Wilson band with honest method disclosure
│  │  ├─ permit_history.py    close-out analysis
│  │  ├─ change_watcher.py    ordinance relevance + as_of gating
│  │  ├─ overlays.py          historic / coastal / flood / fire / airport
│  │  ├─ fees.py              impact-fee exemptions and SB 1117 basis
│  │  ├─ adu_combos.py        section 66323 three-unit configurations
│  │  ├─ calibration.py       held-out coverage report
│  │  ├─ scoring.py           role-weighted composite + heuristic band
│  │  └─ report.py            print sheet, web page, law hub, claim checks
│  ├─ jobs/law_watch.py       hash-and-diff law freshness + webhook alerts
│  ├─ geo.py                  point-in-polygon and haversine joins
│  ├─ provenance.py           hashing, safe URLs, dedup, role weighting
│  ├─ law_registry.py         canonical statutes, exact quotes, effective dates
│  ├─ security.py             API keys, rate limits, CSP, request IDs
│  ├─ seo.py                  canonical URLs, JSON-LD, entity records
│  ├─ services/analysis.py    orchestration, audit, fact atoms, persistence
│  └─ data/seed.py            captured law rules + illustrative fixtures
├─ static/                    index.html, app.js, styles.css
├─ templates/                 report.html, analysis.html, law_changes.html
├─ tests/                     62 tests incl property-based and data gates
├─ docs/
│  ├─ DATA_SOURCES.md         verification register and integration plan
│  └─ RESEARCH.md             market and competitive research
├─ pyproject.toml             ruff, mypy, pytest configuration
├─ .pre-commit-config.yaml
├─ .github/workflows/ci.yml
├─ requirements.txt
├─ run.bat
├─ .env.example
├─ LICENSE
└─ README.md
```

---

## 9. Engine deep dives

### 9.1 Code Resolver

- Geocodes via `https://geocoding.geo.census.gov/geocoder/geographies/onelineaddress` with benchmark `Public_AR_Current` and vintage `Current_Current`.
- Extracts state, county, place, tract, and block from the Census response.
- Matches jurisdiction from `jurisdiction`, `city`, Census `place`, then Census `county`, filtered by state.
- Resolves the district from `zone_code_override`, then a seeded parcel APN/address, then a single-district baseline (with an explicit gap warning).
- Returns ordinance summary, effective date, and source citations.

**Important:** the Census geocoder can snap to the wrong site (the demo address `200 N Spring St` resolves to `200 S SPRING ST`). Coordinates are informational and are never used to infer zoning.

### 9.2 Use Matrix

Builds permitted / conditional / prohibited rows from `use_rules` plus the district's use schedules. The intended use is normalized (for example, `ADU` → `accessory_dwelling_unit`) and highlighted. If no rule exists, the status is `unknown` with a note: permission is never inferred from silence.

### 9.3 Geometry Engine

Deterministic and independently unit-tested. For each dimension:

| Test | Rule | Verdict |
|---|---|---|
| Front / side / rear setback | proposed ≥ required | `fits`, otherwise `needs_variance` |
| FAR | proposed floor area ≤ lot area × FAR | `fits`, otherwise `needs_variance` |
| Lot coverage | proposed footprint ≤ lot area × coverage % | `fits`, otherwise `needs_variance` |
| Height | proposed height ≤ district height | `fits`, otherwise `needs_variance` |

Details:

- If lot dimensions are absent, they are estimated as a rectangle with `depth = 1.25 × width`, and the output explicitly flags `dimensions_assumed`.
- If height is absent but stories are given, 10 ft per story is assumed and disclosed.
- `total_floor_area_sf` and `footprint_sf` are explicit inputs; `proposed_sf` is interpreted as total floor area for backward compatibility, and contradictory total/footprint/story combinations are rejected.
- Scope values take precedence over parcel values only when they are not `None`; a supplied zero is never silently replaced.
- Buildable envelope = `(width − 2 × side) × (depth − front − rear)`, using the **greater** of proposed and legally required setbacks.
- For **any ADU that is not an in-place conversion**, side and rear setbacks are capped at the statutory **4 ft** (Gov. Code § 66314(d)(7)); conversions and JADUs use **0 ft**. The exact chaptered quote is stored in `quote_exact`.
- A prohibited intended use now produces a real `does_not_fit` overall verdict.
- Missing inputs or missing code limits produce `unknown`, never a fabricated pass.

Overall verdict is `does_not_fit` if any test fails, else `needs_variance` if any test needs relief, else `fits`.

### 9.4 ADU Eligibility

Applies captured California state law as floors and ceilings. Every rule is rendered from `app/law_registry.py` with an exact quote, a `captured_at`/`checked_at` pair and a source hash. `"verified"` is never claimed without a freshness check:

| Rule | Statute | Effect |
|---|---|---|
| Detached size ceiling | § 66314(d)(5) | ≤ 1,200 sf |
| Local size floor | § 66321(b)(2) | local cap cannot be below 850 sf, or 1,000 sf for 2+ bedrooms |
| Attached size | § 66314(d)(4) | ≤ 50% of primary dwelling |
| Side/rear setback | § 66314(d)(7) | ≤ 4 ft for any non-converted ADU; 0 ft for in-place conversions and JADUs |
| JADU size | § 66313 | ≤ 500 sf interior livable space |
| No minimum lot size | § 66314(b)(1) | local standards may not impose a minimum lot size |
| Impact fee exemption | § 66311.5(c) | no impact fee for an ADU ≤ 750 sf |
| Two detached ADUs by right | § 66323(a)(2), AB 956 | effective 2027-01-01; two detached ADUs, each cappable at 800 sf |
| Marginal impact fees | § 66311.5(c), SB 1117 | effective 2027-01-01; fees above 750 sf only for lots with ≤ 2 ADUs |
| Height floor | § 66321(b)(4) | local must allow ≥ 16 ft detached, 18 ft near major transit / multifamily, 25 ft attached (or lower primary limit) |
| Ministerial approval | § 66323 | qualifying ADUs must be approved ministerially |
| Owner occupancy | § 66315 | no owner-occupancy requirement may be imposed |
| Fire sprinklers | § 66314(d)(12), § 66323(d) | not required if primary has none |
| Parking | § 66314(d)(10) | ≤ 1 space per ADU or bedroom; tandem and setback parking allowed |
| Nonconforming conditions | § 66323(c) | cannot be required to cure as a condition of ministerial approval |

The output lists only **application conditions that actually matter for this request**: each is marked `triggered` when a check failed, or `verify_with_city` when no authoritative local ordinance is loaded. The old static nine-item list is gone.

### 9.5 Precedent Search

- Filters local cases by normalized use, then scores similarity: base `0.7`, plus `0.1` for matching district, plus `0.1` for matching intended use, minus `0.01` per year since decision (capped at `0.25`), capped at `1.0`.
- Keeps the 25 most similar cases.
- Computes a **Wilson score interval at 90% confidence** (`z = 1.645`):

```text
p̂     = approvals / n
denom  = 1 + z²/n
center = (p̂ + z²/(2n)) / denom
half   = z · sqrt(p̂(1−p̂)/n + z²/(4n²)) / denom
band   = [max(0, center − half), min(1, center + half)]
```

- Confidence labels: `n ≥ 20` moderate, `n ≥ 8` low-to-moderate, `n ≥ 3` low, otherwise insufficient data.
- **Zero comparable cases means no band is reported.** Fabricating a probability would be misleading.
- Similarity ranks and truncates the pool; it does **not** weight the Wilson count. The `method` string is generated from the code path and says so explicitly. Outcomes are classified as `approved` (including "approved with conditions"), `denied`, `withdrawn`, `pending`, or `other`, and the class counts are returned.
- Recency decay uses `as_of` (request-supplied or current year), never a hardcoded year.

### 9.6 Permit History

Joins permits by parcel, counts records in closed/final status, and distinguishes *"what was built"* from *"what was signed off."* An open record is flagged for follow-up, not declared illegal.

### 9.7 Change Watcher

Flags proposed or adopted ordinances whose `affects_zones` includes the district (or `*`) or whose `affects_uses` includes the intended use. Each item carries status, dates, relevance reason, and source.

### 9.8 Scoring and confidence

```text
score = 0.30 · use_permission
      + 0.30 · geometry
      + 0.20 · use_specific_eligibility
      + 0.10 · local_precedent
      + 0.10 · source_verification
```

Mappings: permitted 100, conditional 65, prohibited 10, unknown 40; fits 100, needs variance 55, does not fit 15, unknown 50; verification live/verified 1.0, snapshot 0.75, stale_pending_review 0.4, illustrative 0.25, superseded 0.0. Source quality is **role-weighted** (statute > ordinance > geocoding > parcel > permit > precedent > note), and precedent citations are excluded from the verification component so illustrative case volume cannot dilute statutory authority.

The band widens by a base of 6 points, plus up to 22 points for weak sources, plus 10 for unknown geometry, plus 8 for no precedent, plus 6 for future-effective code changes. Labels: strong ≥ 80, moderate ≥ 60, weak ≥ 40, else poor. The band is explicitly labeled a **heuristic confidence band, not a calibrated probability**; `/api/calibration` reports held-out coverage when observations exist.

### 9.9 Reporting and claim checks

`variance_risk_brief` combines the flagging dimensions, conditional-use findings, precedent band, and pending code changes. `claim_checks` splits the agent's statements and grades each against the use matrix, envelope, and precedent, with the supporting evidence attached. The printable sheet is rendered by Jinja2 from `templates/report.html`.

---

## 10. Data model

```mermaid
erDiagram
    JURISDICTION ||--o{ ZONE_DISTRICT : has
    JURISDICTION ||--o{ USE_RULE : has
    JURISDICTION ||--o{ ADU_RULE : has
    JURISDICTION ||--o{ PRECEDENT_CASE : has
    JURISDICTION ||--o{ ORDINANCE_CHANGE : has
    JURISDICTION ||--o{ PARCEL : contains
    PARCEL ||--o{ PERMIT_RECORD : has
    ANALYSIS ||--o{ RESULT_JSON : stores
```

| Table | Purpose |
|---|---|
| `jurisdictions` | name, state, aliases, code source, effective date, verification |
| `zone_districts` | dimensional limits, use schedules, code section, source, effective date |
| `parcels` | APN, address, lot geometry, existing dwelling, transit distance, coordinates |
| `use_rules` | use status per district with citation |
| `adu_rules` | state/local ADU rules with override flag |
| `precedent_cases` | case type, requested use, outcome, year, key factors |
| `permit_records` | permit type, status, issued/closed dates, valuation |
| `ordinance_changes` | proposed/adopted changes with affected zones and uses |
| `analyses` | persisted request and result JSON with score and band |

---

## 11. API reference

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/` | Web UI |
| `GET` | `/api/health` | Health, version, law-freshness summary (`real_time: false`) |
| `GET` | `/api/health/law-freshness` | Every statute's `captured_at`, `checked_at`, hash and verification |
| `POST` | `/api/jobs/law-refresh` | Hash-and-diff official sources; downgrade stale rules |
| `GET` | `/api/law/changelog` | Unresolved source changes |
| `GET` | `/law/changes` | Indexable law-change content hub with JSON-LD |
| `GET` | `/api/jurisdictions` | Supported jurisdictions, entity slugs and districts |
| `POST` | `/api/analyze` | Run an analysis (supports `X-API-Key`, `Idempotency-Key`) |
| `POST` | `/api/analyze/batch` | Queue up to 100 analyses as a background job |
| `GET` | `/api/analyze/batch/{id}` | Poll batch job status |
| `GET` | `/api/analysis/{id}` | Retrieve a saved analysis by id |
| `GET` | `/api/timeline/{id}` | Effective-date timeline: ordinances and permits |
| `GET` | `/api/report/{id}` | Printable one-page HTML sheet |
| `GET` | `/analysis/{slug}-{id}` | Indexable web report with canonical and JSON-LD |
| `GET` | `/api/facts/{fact_id}` | Machine-readable citable fact atom |
| `GET` | `/api/calibration` | Held-out band coverage, or explicit "uncalibrated" |
| `GET` | `/api/audit`, `/api/audit/export` | Audit trail and JSON export |
| `POST` | `/api/keys` | Issue an API key (returned once) |
| `GET`/`POST` | `/api/verification-queue` | Human verification queue and review |
| `POST` | `/api/watchlists` | Watchlist with https-only webhook target |
| `GET`/`POST` | `/mcp/tools`, `/mcp/call/{tool}` | MCP-style tool listing and invocation |
| `GET` | `/static/{path}` | UI assets |
| `GET` | `/docs` | Interactive OpenAPI documentation |

### Request schema (core fields)

```json
{
  "address": "200 N Spring St",
  "apn": "DEMO-LA-001",
  "city": "Los Angeles",
  "state": "CA",
  "jurisdiction": "Los Angeles",
  "zone_code_override": "R1",
  "intended_use": "ADU",
  "agent_claims": "You can add an ADU.",
  "proposed_scope": {
    "proposed_structure": "detached_adu",
    "proposed_sf": 900,
    "stories": 1,
    "height_ft": 16,
    "lot_area_sf": 5200,
    "lot_width_ft": 50,
    "lot_depth_ft": 104,
    "front_setback_ft": 20,
    "side_setback_ft": 4,
    "rear_setback_ft": 4,
    "existing_primary_sf": 1600
  }
}
```

### Response shape (abridged)

```json
{
  "id": 1,
  "scoring": {"score": 90.9, "band_low": 69.9, "band_high": 100.0, "label": "strong"},
  "code_resolver": {"zone_code": "R1", "geocoding": {"ok": true}},
  "geometry": {"overall": "fits", "checks": [], "buildable_envelope": {}},
  "adu": {"eligible": true, "application_killers": []},
  "precedent": {"approval_low": 0.513, "approval_high": 0.895, "sample_size": 12},
  "as_of": "2026-11-29",
  "timing": {"CodeResolver.resolve": 12.4, "Geometry.evaluate": 0.8, "persistence": 9.1, "total": 69.1},
  "sources": [{"citation_id": "cit_...", "label": "...", "section": "...", "effective_date": "...", "checked_at": "...", "verification": "snapshot", "role": "statute"}],
  "variance_risk_brief": "...",
  "disclaimers": ["..."]
}
```

---

## 12. Web application

The browser UI is dependency-free vanilla HTML/CSS/JS served by FastAPI:

- **All fields are pre-filled with a worked example** (200 N Spring St / Los Angeles / CA / DEMO-LA-001 / R1 / 2026-11-29 / ADU / Detached ADU / 900 sf / 1 story / 16 ft / 5,200 sf lot / 50 x 104 ft / 20-4-4 setbacks / 1,600 sf primary) and every text and numeric field has a `<datalist>` dropdown of valid presets. Intended use, proposed structure and **agent-claim presets** are `<select>` menus; choosing a claim preset appends a line to the textarea (one claim per line).
- **Live run feedback:** clicking **Run feasibility analysis** starts a wall-clock timer (updating every 50 ms), a progress bar and a 15-stage list showing the exact backend function that is currently running (`CodeResolver.resolve`, `Geometry.evaluate`, `Adu.build`, `Scoring.score`, ...). Each stage is labelled with what it does. The indicator is explicitly client-side; the real measurements appear after completion.
- **Measured backend timings:** `services/analysis.py` wraps every engine call in `time.perf_counter()` and returns `timing` with milliseconds for each function plus `persistence` and `total`. The **Backend** tab shows function, description, duration and share of total; the results header shows server total and client wall clock.
- Results dashboard with score gauge, confidence band, and tabbed sections, including the new **Backend** tab.
- Verification badges on every citation, including `stale_pending_review` and `snapshot`.
- **One-page sheet** link and **Print / save PDF** button.
- Explicit data-gap callout when jurisdiction or parcel data is missing.
- Non-JSON server errors are surfaced as readable text instead of a parse exception.

---

## 13. Configuration

All settings are `pydantic-settings` fields prefixed `ZONINGIQ_`:

| Variable | Default | Purpose |
|---|---|---|
| `ZONINGIQ_DATABASE_URL` | `sqlite:///./app/data/zoningiq.db` | SQLAlchemy database URL |
| `ZONINGIQ_GEOCODE_ENABLED` | `true` | Toggle live Census geocoding |
| `ZONINGIQ_REQUEST_TIMEOUT_S` | `8.0` | Geocoder timeout |
| `ZONINGIQ_CENSUS_BENCHMARK` | `Public_AR_Current` | Census benchmark |
| `ZONINGIQ_CENSUS_VINTAGE` | `Current_Current` | Census vintage |
| `ZONINGIQ_SEED_ON_STARTUP` | `true` | Seed demo data when empty |

Copy `.env.example` to `.env` to override. Secrets are never logged or committed.

---

## 14. Testing and verification

```powershell
python -m pip install -r requirements.txt
python -m pytest
python -m ruff check .
python -m ruff format --check .
python -m mypy app
```

**62 tests pass.** Coverage includes:

- Geometry: all-fits, FAR exceedance, setback below minimum, missing inputs, state ADU setback override, explicit area fields, `does_not_fit`, zero-value precedence.
- ADU: detached/JADU/attached caps, 0-ft conversions, 16/18/25-ft height branches, correct § 66314(b)(1) citation, AB 956 gating by `as_of`, scoped application conditions.
- Precedent: Wilson bracketing, zero sample, widening, outcome classes, truthful method disclosure.
- Provenance: hashing, safe URLs, dedup keeping highest verification and newest `checked_at`, role-weighted quality, exact statutory quotes.
- Law freshness: snapshot seeding, hash-diff downgrade to `stale_pending_review`, unresolved change log.
- Property-based invariants (Hypothesis) for Wilson bounds and buildable-envelope geometry.
- API: health, law-freshness, changelog, idempotency, batch jobs, audit, keys, watchlists, MCP tools, as-of gating, JSON-LD pages, fact atoms, timeline, unsupported jurisdiction refusal.

CI (`.github/workflows/ci.yml`) runs lint, format check, typecheck, tests with xdist, and a dedicated law-freshness data gate. Pre-commit hooks mirror these checks.

---

## 15. Deployment

Development:

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Production (single process behind a reverse proxy):

```powershell
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

Notes:

- Lifespan hook creates tables and seeds only when empty. A `schema_meta` version gate archives an incompatible SQLite file as `.db.bak` instead of crashing on startup.
- `db.py` now branches on the backend: SQLite-only `connect_args` and path creation are applied only to SQLite; PostgreSQL URLs use `pool_pre_ping`/`pool_recycle` and no SQLite kwargs. Production should use PostgreSQL via `ZONINGIQ_DATABASE_URL`.
- Set `ZONINGIQ_REQUIRE_API_KEY=true` and issue keys via `POST /api/keys` before exposing the write endpoints. Rate limits, request-size caps, CORS and security headers are enabled by default.
- The Census geocoder is cached with a TTL and retry/backoff, and fails gracefully.
- Set `ZONINGIQ_SEED_ON_STARTUP=false` in production once real jurisdiction data is loaded.
- Run `POST /api/jobs/law-refresh` on a scheduler to keep `checked_at` current.

---

## 16. Competitive analysis

### Landscape

| Category | Strength | Gap | ZoningIQ position |
|---|---|---|---|
| Municipal GIS viewers | Authoritative base zoning | No scope testing, no plain-language citations, no cross-jurisdiction UX | Interpretation layer above the GIS; cites the source |
| Municipal code / eCode sites | Exact adopted text | Unreadable, no parcel join, no effective-date diff | Attaches text to a parcel and a specific question |
| MLS / listing platforms | Parcel and listing context | Rarely encode entitlement feasibility; static "potential" claims | Claim-check layer that tests the agent's statement |
| National zoning atlases | Broad comparative coverage | Usually coarse and municipal-level; limited permit history | Parcel-level engine plus precedent and permits |
| General-purpose AI assistants | Fluent and fast | No authoritative source of truth; stale rules; false certainty | Captured citations, verification badges, explicit refusal |
| Architecture / permit consultants | Human judgment and accountability | Expensive, slow, not self-serve | Self-serve triage that prepares the human escalation |

### Verified 2026 API landscape (not hypotheses)

| Player | What they actually ship | Implication |
|---|---|---|
| [Zoned (AU)](https://zoned.com.au/api) | `/v1/zoning/at`, `/planning/rules` with `source_clause`, `/planning/what-if`, `/strata/at`, `/feasibility/yield`, `/feasibility/rlv`, vector tiles | Closest product benchmark. Financial feasibility as an API is table stakes by 2027. |
| [Regrid + Zoneomics](https://regrid.com/zoning) | Standardized zoning polygons, permitted uses, height/FAR/setbacks/coverage, raw code and ordinance link, monthly updates, `zoning_data_date`, `NZ` for confirmed no-zoning | Owns standardized US zoning; a real adapter will likely license or mirror this shape. |
| [LightBox Zoning API](https://developer.lightboxre.com/apis/zoning) | Query by zoning ID, parcel ID, address **or spatial geometry**, map tiles | Spatial query is the correct primitive; string matching is not. |
| [Isopleth](https://isopleth.dev/docs/parcels) | 88,423,792 parcels across 35 states + DC (2026-10-29); publisher, licence, vintage and fill rates per state; MCP endpoints | Their provenance UX — naming publisher and vintage in every response — is the same thesis at national scale. |
| [USZoning](https://www.uszoning.com/developers) | `zone-lookup`, `parcels/{pin}`, `rezoning`, `feasibility` and `hearing-calendar` (announced) | Directly adjacent; watch the feasibility launch. |

### Verified 2026 demand data

[Pew (Oct 2026)](https://www.pew.org/en/research-and-analysis/reports/2026/10/accessory-dwelling-units-can-meaningfully-boost-housing-supply), all 346 US cities ≥100k population: 276 (80%) allow an ADU; 118 (43%) of those still impose a significant restriction; 49 bar ADUs in the main single-family district, 27 require a special use permit, 71 require owner occupancy, 81 require parking. Permissive cities issued 81 ADU permits per 100k residents in 2025 — 11× restrictive cities and 75× cities with no law. 22 states had ADU preemption laws as of Aug 2026. 266 of 346 cities revised an ADU ordinance since 2016.

The highest-value product question is therefore not "is an ADU allowed?" but **"which restrictions does this city still impose, and when do they change?"** ZoningIQ's condition engine is aimed at that question, but it needs real per-jurisdiction ordinance data to be authoritative. The original positioning hypotheses remain in [`docs/RESEARCH.md`](docs/RESEARCH.md).

### Differentiation

1. **Provenance-first** — source, section, effective date, and verification status on every claim.
2. **Feasibility, not recitation** — the proposed scope is tested, with margins.
3. **State-law override engine** — statutory ceilings and floors applied against local rules.
4. **Defensible probability band** — Wilson interval with sample size and confidence label; suppressed when unsupported.
5. **Permit close-out check** — separates "built" from "signed off."
6. **Change watch** — pending ordinances surfaced at decision time.
7. **Claim checker** — grades the listing agent's statement against the analysis.

### Moat

Each jurisdiction adapter is costly to build but reusable, so the adapter library compounds. Every analysis creates structured inputs and outcomes that can become verified precedent records. Effective-date diffs become a proprietary "what changed" timeline. Agents who trust the one-page sheet distribute it, and distribution creates more case outcomes.

---

## 17. Business impact

| Persona | Job to be done | Value |
|---|---|---|
| Listing agent | Differentiate a listing with defensible potential | Trust event, one-page sheet, faster listing win |
| Buyer / investor | Avoid paying for illegal "potential" | Variance-risk brief, kill bad parcels early |
| Small builder | Kill bad parcels before design spend | Geometry engine, entitlement probability |
| Planning department | Reduce confused applications | Cleaner pre-application questions |
| Lender / underwriter | Assess collateral with legal use risk | Permit history and compliance evidence |

Monetization hypotheses: free single-address triage, Pro subscriptions for unlimited analyses and PDF sheets, brokerage/team plans with brandable sheets and watchlists, and higher-ACV municipal or lender white-label triage.

---

## 18. Security, privacy, and legal posture

- API keys are optional in development (`ZONINGIQ_REQUIRE_API_KEY=false`). In production, enable them and issue via `POST /api/keys`; only a SHA-256 hash is stored and the raw key is returned once.
- Per-key sliding-window rate limits, request-size caps, CORS policy, request IDs, structured audit records, and `Content-Security-Policy`/`X-Content-Type-Options`/`Referrer-Policy` headers are enabled.
- Both `http://` and `javascript:` URL schemes are rejected at citation ingestion (Pydantic validator) and at render time in the frontend; webhooks must be `https://`.
- Addresses are submitted to the US Census geocoder only when geocoding is enabled; disable with `ZONINGIQ_GEOCODE_ENABLED=false` for fully local operation. Geocode results are cached; `cache_hit` is disclosed.
- `agent_claims` is bounded to 8,000 characters, stored in the analysis record, and treated as untrusted text; all UI output is escaped by Jinja2 and by the frontend.
- `.env` and `*.db` are gitignored. Audit export is authenticated.
- The tool is a **research aid, not legal advice**. Every report carries explicit disclaimers and requires human confirmation with the local planning department. It does not claim real-time or 100% accuracy.

---

## 19. Known limitations

- No universal national zoning API exists. **Zero jurisdictions are production-supported**; all three seeded cities contain illustrative data only.
- There are no real jurisdiction adapters yet — only protocols and a `snapshot` data model. The parcel geometry join is demonstrated on synthetic polygons.
- The Census geocoder can snap to the wrong site; coordinates are informational and parcel match confidence is reported.
- Assessor and local definitions of "floor area" vary; FAR tests use total floor area from explicit fields or `proposed_sf`.
- The precedent band is a heuristic Wilson summary of self-selected cases, not a calibrated prediction. `/api/calibration` says so until held-out data is loaded.
- Only California state ADU law is encoded. AB 956 and SB 1117 are captured but take effect 2027-01-01.
- The law-freshness job hashes source text but does not yet parse semantic changes; a hash change means "review", not "this clause changed".
- Overlay screening reads booleans from the demonstration parcel; it does not simulate overlay findings.
- Financial estimates require a user-supplied flat fee rate and are illustrative.

---

## 20. Roadmap

| Horizon | Deliverable |
|---|---|
| v2.0 (now) | Captured-law provenance model, 10 engines, AB 956/SB 1117 gating, law-freshness job, auth/rate limits, batch API, geocode cache, audit + fact atoms, indexable JSON-LD pages, law-change hub, 62 tests, lint/typecheck/CI |
| +30 days | Three real jurisdiction adapters with adopted code text, `captured_at`, effective dates and tested parcel-to-zone joins |
| +60 days | Real permit and precedent feeds; backtested calibration observations; live webhook alert delivery |
| +90 days | Additional states, automated claim checking, brokerage pilot, white-label municipal/lender tier |

Delivered in v2.0 from the original "additional" list: overlay screening, impact-fee engine with SB 1117, § 66323 three-unit configurations, point-in-polygon parcel join, audit log and export, human verification queue, watchlists, MCP-style tools, effective-date timeline, public calibration endpoint, law-change content hub, and citable fact atoms with permanent URLs. Still requires real data: adapters, feeds, and semantic law-diff parsing.

A jurisdiction is "supported" only when adopted code text is captured with URL and effective date, parcel-to-zone joins are tested against staff determinations, permits and precedent are joined by APN, and verification is set to `snapshot` with a captured-at date.

---

## 21. Contributing

1. Fork and clone.
2. Create a feature branch.
3. Add tests for new engine behavior.
4. Run `python -m pytest`, `python -m ruff check .`, `python -m ruff format --check .` and `python -m mypy app`.
5. Never claim real-time coverage, never fabricate source URLs, and never upgrade a verification status without a fresh `checked_at` and hash.

See [`docs/DATA_SOURCES.md`](docs/DATA_SOURCES.md) for the re-verification procedure before changing any statutory rule.

---

## 22. References

Official sources captured in `app/law_registry.py` (all snapshots with `captured_at`/`checked_at`, never real-time):

- [CA Gov. Code Chapter 13, Article 2 (§§ 66314–66331)](https://leginfo.legislature.ca.gov/faces/codes_displayText.xhtml?article=2&chapter=13.&division=1.&lawCode=GOV&part=&title=7.)
- [CA Gov. Code § 66311.5 (impact fees)](https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=GOV&sectionNum=66311.5)
- [CA Gov. Code § 66313](https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=GOV&sectionNum=66313)
- [CA Gov. Code § 66314](https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=GOV&sectionNum=66314)
- [CA Gov. Code § 66315](https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=GOV&sectionNum=66315)
- [CA Gov. Code § 66321](https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=GOV&sectionNum=66321)
- [CA Gov. Code § 66323](https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=GOV&sectionNum=66323)
- [HCD ADU fact sheet](https://www.hcd.ca.gov/sites/default/files/docs/planning-and-community/adu.pdf)
- [HCD ADU handbook](https://www.hcd.ca.gov/sites/default/files/docs/policy-and-research/adu-handbook-update.pdf)
- [AB 956 bill text (Ch. 791, Stats. 2026)](https://leginfo.legislature.ca.gov/faces/billTextClient.xhtml?bill_id=202520260AB956)
- [SB 1117 bill text (Ch. 809, Stats. 2026)](https://leginfo.legislature.ca.gov/faces/billTextClient.xhtml?bill_id=202520260SB1117)
- [BBK summary of AB 956 and SB 1117 (22 Oct 2026)](https://bbklaw.com/resources/la102226-california-further-expands-state-accessory-dwelling-unit-law)
- [Pew: ADUs can meaningfully boost housing supply (Oct 2026)](https://www.pew.org/en/research-and-analysis/reports/2026/10/accessory-dwelling-units-can-meaningfully-boost-housing-supply)
- [Google Search Central: AI optimization guide](https://developers.google.com/search/docs/fundamentals/ai-optimization-guide)
- [US Census Bureau geocoder](https://geocoding.geo.census.gov/geocoder/geographies/onelineaddress)

---

## 23. License

MIT — see [`LICENSE`](LICENSE).
