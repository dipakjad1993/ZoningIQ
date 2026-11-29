# ZoningIQ™

**Parcel-level zoning and entitlement feasibility — address in, cited answer out.**

![Python](https://img.shields.io/badge/Python-3.13-blue) ![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688) ![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0-orange) ![Tests](https://img.shields.io/badge/tests-16%20passed-brightgreen) ![License](https://img.shields.io/badge/license-MIT-green) ![Data policy](https://img.shields.io/badge/data-provenance--first-yellow)

> The highest-value fact about a parcel is not its price. It is what you are **legally allowed to do with it**. ZoningIQ turns that fact into a fast, cited, date-stamped answer that an agent, buyer, or small builder can actually use.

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

- California recodified its ADU law into Government Code Chapter 13 (§§ 66310–66342), added by Stats. 2024, Ch. 7, with significant amendments effective **2026-01-01** (AB 1170, SB 543).
- Missing-middle reforms, parking-minimum repeals, and accessory-structure rules are changing city by city.
- The rate of legal change now exceeds the refresh cycle of MLS data and of general-purpose AI training data.

This creates a structural advantage for a tool that re-fetches and re-cites current law rather than embedding answers in a static model.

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
| **Source register** | Every cited source with section, effective date, and verification status |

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
| California ADU state law | **Verified** — exact sections, quotes, effective dates | California Legislative Information (leginfo), HCD fact sheets |
| City zoning dimensions / use tables | **Illustrative demonstration data** | Seeded fixtures, labeled `illustrative` |
| Precedent cases / permits / ordinance watch | **Illustrative demonstration data** | Seeded fixtures, labeled `illustrative` |

Every claim in every output carries one of these verification values:

| Value | Meaning |
|---|---|
| `live` | Retrieved from a live authoritative service at request time |
| `verified` | Checked against the cited official source at build time |
| `snapshot` | Captured from an authoritative feed at a recorded date |
| `illustrative` | Demonstration data — must never be relied on for a real decision |

The UI renders these as colored badges. The engine **never** infers zoning from coordinates; if no jurisdiction or provider matches, it returns an explicit data gap and suppresses the answer it cannot support. See [`docs/DATA_SOURCES.md`](docs/DATA_SOURCES.md) for the full verification register.

---

## 7. Architecture

```mermaid
flowchart TD
    A[Address / APN + scope + claims] --> B[Code Resolver]
    G[US Census Geocoder - live] --> B
    B --> C[Use Matrix]
    B --> D[Geometry Engine]
    B --> E[ADU Eligibility]
    B --> F[Precedent Search]
    B --> H[Permit History]
    B --> I[Change Watcher]
    C --> J[Scoring + Confidence]
    D --> J
    E --> J
    F --> J
    H --> J
    I --> J
    J --> K[Report: one-page sheet, variance brief, claim checks]
    J --> L[(SQLite: analyses + provenance)]
```

### Request lifecycle

1. `POST /api/analyze` validates the request with Pydantic v2.
2. `CodeResolver` geocodes live, resolves jurisdiction and district, and attaches citations.
3. Six independent engines run against the resolved context.
4. Citations are deduplicated into a single source register.
5. `Scoring` computes the composite and widens the band for weak inputs.
6. `Report` renders the variance brief and grades agent claims.
7. The complete result is persisted as JSON in the `analyses` table and returned.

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
│  │  ├─ base.py              provider protocols + citation factory
│  │  └─ geocoding.py         live US Census geocoder
│  ├─ engines/
│  │  ├─ utils.py             normalization and citation helpers
│  │  ├─ code_resolver.py     jurisdiction + zone + ordinance
│  │  ├─ use_matrix.py        permitted / conditional / prohibited
│  │  ├─ geometry.py          setbacks, FAR, coverage, height
│  │  ├─ adu.py               state-law overrides + killers
│  │  ├─ precedent.py         Wilson score approval band
│  │  ├─ permit_history.py    close-out analysis
│  │  ├─ change_watcher.py    ordinance relevance
│  │  ├─ scoring.py           weighted composite + confidence band
│  │  └─ report.py            one-page sheet + variance brief + claim checks
│  ├─ services/analysis.py    orchestration and persistence
│  └─ data/seed.py            verified state rules + illustrative fixtures
├─ static/                    index.html, app.js, styles.css
├─ templates/report.html      printable one-page sheet
├─ tests/                     16 engine + API tests
├─ docs/
│  ├─ DATA_SOURCES.md         verification register and integration plan
│  └─ RESEARCH.md             market and competitive research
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
- Buildable envelope = `(width − 2 × side) × (depth − front − rear)`, using the **greater** of proposed and legally required setbacks.
- For a **new detached ADU**, side and rear setbacks are capped at the verified state-law maximum of **4 ft** (Gov. Code § 66314(d)(7)) instead of the district standard.
- Missing inputs or missing code limits produce `unknown`, never a fabricated pass.

Overall verdict is `does_not_fit` if any test fails, else `needs_variance` if any test needs relief, else `fits`.

### 9.4 ADU Eligibility

Applies verified California state law as floors and ceilings:

| Rule | Statute | Effect |
|---|---|---|
| Detached size ceiling | § 66314(d)(5) | ≤ 1,200 sf |
| Local size floor | § 66321(b)(2) | local cap cannot be below 850 sf, or 1,000 sf for 2+ bedrooms |
| Attached size | § 66314(d)(4) | ≤ 50% of primary dwelling |
| Side/rear setback | § 66314(d)(7) | ≤ 4 ft new construction; 0 ft for in-place conversions |
| Height floor | § 66321(b)(4) | local must allow ≥ 16 ft detached, 18 ft near major transit / multifamily, 25 ft attached (or lower primary limit) |
| Ministerial approval | § 66323 | qualifying ADUs must be approved ministerially |
| Owner occupancy | § 66315 | no owner-occupancy requirement may be imposed |
| Fire sprinklers | § 66314(d)(12), § 66323(d) | not required if primary has none |
| Parking | § 66314(d)(10) | ≤ 1 space per ADU or bedroom; tandem and setback parking allowed |
| Nonconforming conditions | § 66323(c) | cannot be required to cure as a condition of ministerial approval |

The output also lists **application killers**: the local conditions that most often derail otherwise lawful ADUs (owner-occupancy rules, minimum lot size, >4 ft setbacks, over-size attached units, sprinkler triggers, parking demands, and nonconforming-condition cures).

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

Mappings: permitted 100, conditional 65, prohibited 10; fits 100, needs variance 55, does not fit 15; verification verified/live 1.0, snapshot 0.7, illustrative 0.5.

The band widens by a base of 6 points, plus up to 22 points for weak sources, plus 10 for unknown geometry, plus 8 for no precedent, plus 6 when code changes are pending. Labels: strong ≥ 80, moderate ≥ 60, weak ≥ 40, else poor.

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
| `GET` | `/api/health` | Health, version, database, geocoding flag |
| `GET` | `/api/jurisdictions` | Supported jurisdictions and districts |
| `POST` | `/api/analyze` | Run a full analysis and persist it |
| `GET` | `/api/analysis/{id}` | Retrieve a saved analysis |
| `GET` | `/api/report/{id}` | Printable one-page HTML sheet |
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
  "sources": [{"label": "...", "section": "...", "effective_date": "...", "verification": "verified"}],
  "variance_risk_brief": "...",
  "disclaimers": ["..."]
}
```

---

## 12. Web application

The browser UI is dependency-free vanilla HTML/CSS/JS served by FastAPI:

- Address / APN / city / state, jurisdiction and zone overrides.
- Intended use and proposed structure selectors.
- Collapsible advanced scope panel with all dimensional inputs.
- Agent-claim textarea (one claim per line).
- Results dashboard with score gauge, confidence band, and tabbed sections.
- Verification badges on every citation.
- **One-page sheet** link and **Print / save PDF** button.
- Explicit data-gap callout when jurisdiction or parcel data is missing.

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
python -m pytest -q
```

Coverage includes:

- Geometry: all-fits, FAR exceedance, setback below minimum, missing inputs, state ADU setback override.
- ADU: state cap pass/fail, attached 50% rule, non-ADU intent handling.
- Precedent math: Wilson interval bracketing, zero sample, widening for small samples.
- API: health, seeded jurisdictions, full end-to-end analysis, report rendering, unsupported jurisdiction refusal.

End-to-end smoke testing also confirmed live geocoding, score 90.9 with band 69.9–100.0, `geometry=fits`, `adu.eligible=true`, 12 precedent cases, 28 deduplicated citations, and a 12 KB printable report.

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

- Lifespan hook creates tables and seeds only when empty.
- SQLite is sufficient for a single-node demo; production should use PostgreSQL via `ZONINGIQ_DATABASE_URL`.
- The geocoder is the only outbound dependency and fails gracefully.
- Set `ZONINGIQ_SEED_ON_STARTUP=false` in production once real jurisdiction data is loaded.

---

## 16. Competitive analysis

### Landscape

| Category | Strength | Gap | ZoningIQ position |
|---|---|---|---|
| Municipal GIS viewers | Authoritative base zoning | No scope testing, no plain-language citations, no cross-jurisdiction UX | Interpretation layer above the GIS; cites the source |
| Municipal code / eCode sites | Exact adopted text | Unreadable, no parcel join, no effective-date diff | Attaches text to a parcel and a specific question |
| MLS / listing platforms | Parcel and listing context | Rarely encode entitlement feasibility; static "potential" claims | Claim-check layer that tests the agent's statement |
| National zoning atlases | Broad comparative coverage | Usually coarse and municipal-level; limited permit history | Parcel-level engine plus precedent and permits |
| General-purpose AI assistants | Fluent and fast | No authoritative source of truth; stale rules; false certainty | Verified citations, verification badges, explicit refusal |
| Architecture / permit consultants | Human judgment and accountability | Expensive, slow, not self-serve | Self-serve triage that prepares the human escalation |

These are positioning hypotheses, not measured market share. Validate with the plan in [`docs/RESEARCH.md`](docs/RESEARCH.md).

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

- No secrets, API keys, or credentials are required or stored.
- Addresses are submitted to the US Census geocoder only when geocoding is enabled; disable with `ZONINGIQ_GEOCODE_ENABLED=false` for fully local operation.
- `agent_claims` is stored only in the analysis record and is treated as untrusted text; all UI output is escaped by Jinja2 and by the frontend.
- `.env` and `*.db` are gitignored.
- The tool is a **research aid, not legal advice**. Every report carries explicit disclaimers and requires human confirmation with the local planning department.

---

## 19. Known limitations

- No universal national zoning API exists. Coverage is limited to loaded jurisdictions.
- The Census geocoder can snap to the wrong site; coordinates are informational.
- Assessor and local definitions of "floor area" vary; FAR tests use the proposed building area.
- Variance probability is a statistical summary of past decisions, not a prediction. Small samples produce wide bands.
- Only California state ADU law is encoded; other states require additional statutory adapters.
- Local dimensional and use data in this repository is illustrative until real adapters are added.

---

## 20. Roadmap

| Horizon | Deliverable |
|---|---|
| v1.0 (now) | Verified CA state ADU engine, live geocoding, full seven-engine pipeline, one-page sheet, API, 16 tests |
| +30 days | Three real jurisdiction adapters with adopted code text and effective dates; `snapshot` verification |
| +60 days | Real permit and precedent feeds; backtested calibration report; change-watch alerts |
| +90 days | Additional states, automated claim checking, brokerage pilot, audit-log export |

A jurisdiction is "supported" only when adopted code text is captured with URL and effective date, parcel-to-zone joins are tested against staff determinations, permits and precedent are joined by APN, and verification is set to `snapshot` with a captured-at date.

---

## 21. Contributing

1. Fork and clone.
2. Create a feature branch.
3. Add tests for new engine behavior.
4. Run `python -m pytest -q`.
5. Never downgrade a verification status without explanation, and never fabricate source URLs.

See [`docs/DATA_SOURCES.md`](docs/DATA_SOURCES.md) for the re-verification procedure before changing any statutory rule.

---

## 22. References

Official sources used for verified rules:

- [CA Gov. Code § 66313](https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=GOV&sectionNum=66313)
- [CA Gov. Code § 66314](https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=GOV&sectionNum=66314)
- [CA Gov. Code § 66315](https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=GOV&sectionNum=66315)
- [CA Gov. Code § 66321](https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=GOV&sectionNum=66321)
- [CA Gov. Code § 66323](https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=GOV&sectionNum=66323)
- [HCD ADU fact sheet](https://www.hcd.ca.gov/sites/default/files/docs/planning-and-community/adu.pdf)
- [HCD ADU handbook](https://www.hcd.ca.gov/sites/default/files/docs/policy-and-research/adu-handbook-update.pdf)
- [US Census Bureau geocoder](https://geocoding.geo.census.gov/geocoder/geographies/onelineaddress)

---

## 23. License

MIT — see [`LICENSE`](LICENSE).
