# ZoningIQ™

**Parcel-level zoning and entitlement feasibility — address in, cited answer out.**

![Python](https://img.shields.io/badge/Python-3.11%2B-blue) ![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688) ![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0-orange) ![Tests](https://img.shields.io/badge/tests-79%20passed-brightgreen) ![Quality](https://img.shields.io/badge/ruff-mypy-CI-green) ![License](https://img.shields.io/badge/license-MIT-green) ![Real-time](https://img.shields.io/badge/real--time-NO-red)

> The highest-value fact about a parcel is not its price — it is what you are **legally allowed to do with it**. ZoningIQ turns that into a fast, cited, date-stamped answer. Every claim carries a source, an effective date, a `checked_at` timestamp and a verification class. When it does not know, it says so.

---

## Contents

- [Why it exists](#why-it-exists)
- [What you get](#what-you-get)
- [60-second quick start](#60-second-quick-start)
- [Honest data policy](#honest-data-policy)
- [How it works](#how-it-works)
- [API](#api)
- [Verification chain](#verification-chain)
- [Security](#security)
- [Testing](#testing)
- [Deployment](#deployment)
- [Known limits](#known-limits)
- [Research basis](#research-basis)
- [License](#license)

---

## Why it exists

Real-estate tooling is excellent at price, comparables and days-on-market, and poor at **legal possibility**. The answer lives in municipal codes, zoning GIS, state preemption statutes, planning decisions and building-permit records — scattered across PDFs, eCode sites and open-data portals.

Buyers increasingly ask general-purpose AI first, and AI confidently repeats stale rules. ZoningIQ replaces fluency with **provenance**: deterministic engines, verbatim statutory passages, effective dates, captured snapshots and explicit refusal when data is missing.

Design principles:

1. **Provenance over fluency** — no uncited claims.
2. **Feasibility over recitation** — test the proposed scope, do not just quote code.
3. **State law over local inertia** — apply statutory floors and ceilings.
4. **Honest uncertainty** — no approval band from illustrative or unsourced cases.
5. **Refusal over fabrication** — unsupported jurisdiction returns a data gap.

### Why 2026 matters

California ADU law sits in Gov. Code Chapter 13 (§§ 66310–66342), amended effective 2026-01-01. **AB 956** (Ch. 791, Stats. 2026) and **SB 1117** (Ch. 809, Stats. 2026) were signed 2026-09-29 and take effect **2027-01-01**: two by-right detached ADUs on a single-family lot (a local agency *may* cap each at 800 sf), and impact fees above 750 sf only on lots with up to two ADUs. About one-third of US states passed significant housing reform in 2026 and 22 have ADU preemption laws ([Pew, Oct 2026](https://www.pew.org/en/research-and-analysis/articles/2026/10/29/more-states-have-embraced-housing-policy-reform-in-2026)).

---

## What you get

A single analysis returns:

| Output | Description |
|---|---|
| Screening score | 0–100 weighted composite **plus a heuristic band explicitly labelled "not a probability"** |
| Buildable envelope | Footprint intersected with setbacks + coverage, and floor area intersected with FAR + height-derived stories; assumptions printed |
| Zoning resolution | District, name, category, effective date, citations; fails closed on address mismatch |
| Use matrix | Permitted / conditional / prohibited with cited code sections |
| Geometry verdicts | Setbacks, FAR, coverage, height with margins and `fits` / `needs_variance` / `does_not_fit` / `unknown` |
| ADU eligibility | State-law ceilings and floors, JADU, conversions, AB 956 / SB 1117 gating, `triggered` and `verify_with_city` conditions |
| Short-term rentals | LA Home-Sharing rules (LAMC §12.22 A.32; guidelines effective 2026-09-28) |
| Precedent band | Wilson 90% interval **only** when at least three citable, sourced cases exist; otherwise not reported |
| Permit history | Close-out status per permit, with verification class |
| Change watch | Ordinances matching the district/use and their effective dates |
| Claim checks | Each agent statement graded against the actual rules and cited |
| Variance-risk brief | What must be argued and what comparable cases did |
| One-page sheet | Printable HTML/PDF for buyer, agent or builder |
| Source register | Citation ID, section, effective date, checked date, verbatim quote, page/passage hashes |
| Timings | Measured milliseconds per engine stage, persistence and total |

**Demo outcome:** "You can definitely add an ADU and rent it on Airbnb" now returns **Contradicted as stated**, because LA home-sharing is limited to a host's primary residence and an ADU permitted after 2017 cannot be used for it unless that ADU is the primary residence.

---

## 60-second quick start

```powershell
git clone https://github.com/dipakjad1993/ZoningIQ.git
cd ZoningIQ
python -m pip install -r requirements.txt

# Local development (API keys disabled for convenience only)
$env:ZONINGIQ_REQUIRE_API_KEY = "false"
.\run.bat
```

Open `http://127.0.0.1:8000` for the UI and `/docs` for OpenAPI. Click **Load demo** to populate the address and scope.

```powershell
curl -X POST http://127.0.0.1:8000/api/analyze `
  -H "Content-Type: application/json" `
  -d '{"address":"200 N Spring St","city":"Los Angeles","state":"CA","apn":"DEMO-LA-001","intended_use":"ADU","proposed_scope":{"proposed_structure":"detached_adu","proposed_sf":900,"stories":1,"height_ft":16,"lot_area_sf":5200,"lot_width_ft":50,"lot_depth_ft":104,"front_setback_ft":20,"side_setback_ft":4,"rear_setback_ft":4,"existing_primary_sf":1600},"agent_claims":"You can definitely add an ADU and rent it on Airbnb."}'
```

Migrations and production mode:

```powershell
python -m alembic upgrade head
$env:ZONINGIQ_BOOTSTRAP_API_KEY = "generate-a-long-random-string"
$env:ZONINGIQ_PUBLIC_BASE_URL = "https://your-domain.example"
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

---

## Honest data policy

The bundled jurisdictions, zones, parcels, permits and precedent cases are **illustrative demonstration fixtures**. This is a research aid, not legal advice, and it does not claim real-time coverage or 100% accuracy.

| Layer | Status | Basis |
|---|---|---|
| Geocoding | Live, cached, no key | US Census Bureau geocoder; directional mismatches fail closed |
| California ADU state law | Captured snapshot, verbatim passages | [leginfo](https://leginfo.legislature.ca.gov/); 18 rules with passage + page hashes |
| AB 956 / SB 1117 | Captured snapshot, effective 2027-01-01 | Chaptered bill text on leginfo |
| LA short-term rental rules | Captured snapshot, effective 2026-09-28 | LA City Planning Home-Sharing guidelines + LAMC §12.22 A.32 |
| Local dimensions, uses, parcels, permits, precedent | **Illustrative** | Seeded fixtures; never used in numeric scoring |

Verification classes: `live`, `verified`, `snapshot`, `stale_pending_review`, `illustrative`, `superseded`. Only a human-reviewed, freshly captured passage becomes `verified`. See [`docs/DATA_SOURCES.md`](docs/DATA_SOURCES.md).

---

## How it works

```mermaid
flowchart TD
    A[Address / APN + scope + claims + as_of] --> B[Code Resolver]
    G[US Census Geocoder - cached] --> B
    P[Parcel point-in-polygon join] --> B
    B --> C[Use Matrix]
    B --> D[Geometry with envelope intersection]
    B --> E[ADU + JADU + AB 956 / SB 1117]
    B --> F[Precedent - citable cases only]
    B --> H[Permit History]
    B --> I[Change Watcher]
    B --> O[Overlays]
    B --> FE[Fees - primary-dwelling proportional]
    B --> AC[ADU Combinations]
    B --> SR[Short-Term Rentals - LA]
    C --> J[Screening score + honest band]
    D --> J
    E --> J
    F --> J
    SR --> J
    J --> K[Report: print sheet, noindex web page, claim checks]
    J --> L[(SQLite / Postgres: analyses, provenance, audit, facts)]
    LR[Law Registry + hash-diff freshness job] --> E
    LR --> I
```

`POST /api/analyze` validates with Pydantic v2, authenticates and rate-limits, resolves the parcel, runs the engines against `as_of`, deduplicates citations by verification rank and recency, scores, renders, and persists the result, fact atoms and a hash-chained audit entry. An idempotency key replays only an identical payload.

---

## API

| Method | Path | Purpose | Scope |
|---|---|---|---|
| POST | `/api/analyze` | Full cited analysis; supports `Idempotency-Key` | `analyze` |
| POST | `/api/analyze/batch` | Queued batch (≤100 analyses) | `analyze` |
| GET | `/api/analyze/batch/{id}` | Batch status | read |
| GET | `/api/analysis/{id}` | Stored result | read, owner-scoped |
| GET | `/api/report/{id}` | Printable one-page sheet | read, owner-scoped |
| GET | `/analysis/{slug}` | Web report, 301 to canonical, `noindex` | public |
| GET | `/api/timeline/{id}` | Ordinance + permit timeline | read |
| GET | `/api/jurisdictions`, `/api/jurisdictions/{slug}` | Jurisdiction and zone data | public |
| GET | `/api/facts/{id}` | DefinedTerm for a fact atom | public |
| GET | `/api/calibration` | Held-out coverage (requires n≥10) | public |
| POST | `/api/jobs/law-refresh` | Fetch, hash, diff statutes | `jobs` |
| GET | `/api/health`, `/api/health/law-freshness`, `/api/law/changelog` | Freshness and change register | public |
| GET | `/law/changes` | Human-readable law-change hub | public |
| GET | `/api/verification-queue` | Pending law reviews | `review` |
| POST | `/api/verification-queue/{id}/review` | Accept/reject a change; restores `verified` | `review` |
| POST / GET / DELETE | `/api/keys` | Issue, list, revoke scoped keys | `keys` |
| GET | `/api/audit`, `/api/audit/export` | Hash-chained audit log | `admin` |
| POST | `/api/watchlists` | Signed HTTPS webhook subscriptions | `watch` |
| GET / POST | `/mcp/tools`, `/mcp/call/{tool}` | Tool listing and invocation (REST-style) | `analyze` |
| GET | `/robots.txt`, `/sitemap.xml` | Crawler discovery | public |

---

## Verification chain

1. `seed_law_freshness` stores the **verbatim passage** and its SHA-256, with no page hash — so the first fetch establishes a baseline instead of 15 false "changed" events.
2. `/api/jobs/law-refresh` fetches each official page, stores an idempotent `source_snapshots` row with normalised text, hashes the page, locates the verbatim passage and records offsets.
3. On a page-hash change: one deduplicated `LawChangeEvent` with old/new quotes, a `VerificationQueue` item, and only that rule downgraded to `stale_pending_review`.
4. A reviewer accepts or rejects via the review endpoint. Acceptance writes the new verbatim passage, refreshes the passage hash and sets `verified`; rejection retains the old passage and sets `snapshot`. Change events resolve once and cannot re-fire.
5. Staleness is computed from `ZONINGIQ_LAW_FRESHNESS_MAX_AGE_DAYS` and surfaced in `/api/health/law-freshness`.

---

## Security

- **On by default:** `ZONINGIQ_REQUIRE_API_KEY=true`, empty CORS allowlist, `seed_on_startup=false`, scoped keys with expiry and revocation, optional Redis-backed rate limits.
- **Input:** streamed body-size limits, bounded string fields, idempotency payload hashes, exact/normalized matching instead of substring aliases.
- **Output:** tenant-scoped reads, no database URL in health, no raw exception strings in batch errors.
- **Headers:** HSTS, Permissions-Policy, COOP/COEP, referrer policy, nonce-based CSP with no `unsafe-inline`.
- **Webhooks:** HTTPS on port 443, public-host resolution check, no credentials in URL, HMAC-signed payloads; watch filters respected.
- **Audit:** SHA-256 hash chain over every audit entry.
- **Search:** `robots.txt`, `sitemap.xml`, absolute canonicals, 301 canonical redirects, escaped JSON-LD, `noindex` on user-generated analyses; `Dataset` / `WebSite` / `Organization` / `BreadcrumbList` structured data on public pages.

---

## Testing

```powershell
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q --dist loadfile
python -m ruff check .
python -m ruff format --check .
python -m mypy app
python -m pytest -q --cov=app --cov-report=term-missing
```

**Current state: 79 tests pass; 84% coverage; ruff, format and mypy clean.** Property-based tests cover Wilson bounds and envelope invariants; dedicated tests cover verbatim quotes, the baseline/diff/review cycle, claim grading, fee arithmetic, SSRF rejection, scope enforcement, idempotency mismatch, JSON-LD escaping and geocoder mismatch detection. CI runs Python 3.11/3.12/3.13 with coverage, dependency audit and Bandit.

---

## Deployment

```powershell
docker compose up --build
```

The compose stack runs Postgres 16, Redis 7 and four uvicorn workers. Set `POSTGRES_PASSWORD`, `REDIS_PASSWORD`, `WEBHOOK_SIGNING_SECRET`, `BOOTSTRAP_API_KEY` and `PUBLIC_BASE_URL` in your environment. Schema upgrades use Alembic; `init_db()` applies additive, non-destructive column upgrades and never renames databases to `.bak`.

---

## Known limits

- No production jurisdiction data is bundled; city zones, parcels, permits and precedent are illustrative. Real adapters (Isopleth / Regrid / ZIMAS / municipal eCode) require credentials and licensing.
- No calibrated approval probability: calibration requires ten held-out, sourced observations.
- MCP endpoints are REST-style, not a JSON-RPC transport.
- Privacy deletion/retention endpoints require a policy decision; configure retention via `ZONINGIQ_PII_RETENTION_DAYS`.
- LA is the only jurisdiction with a dedicated short-term-rental rule module.
- Screening output is not legal advice and must be confirmed with the local planning department.

---

## Research basis

- [Pew: ADUs can meaningfully boost housing supply (Oct 2026)](https://www.pew.org/en/research-and-analysis/reports/2026/10/accessory-dwelling-units-can-meaningfully-boost-housing-supply)
- [Pew: states embracing housing reform in 2026](https://www.pew.org/en/research-and-analysis/articles/2026/10/29/more-states-have-embraced-housing-policy-reform-in-2026)
- [AEI: 2026 state housing supply legislation update](https://www.aei.org/wp-content/uploads/2026/10/AEI-2026-State-Housing-Supply-Legislation-Update-10.22.2026-final.pdf)
- [Google: AI optimization and search guidance](https://developers.google.com/search/docs/fundamentals/ai-optimization-guide)
- Zoning data vendors and full comparison: [`docs/RESEARCH.md`](docs/RESEARCH.md)

---

## License

MIT. See [LICENSE](LICENSE).
