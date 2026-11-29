# ZoningIQ™

**Parcel-level zoning and entitlement feasibility — address in, cited answer out.**

![Python](https://img.shields.io/badge/Python-3.11%2B-blue) ![FastAPI](https://img.shields.io/badge/FastAPI-0.140-009688) ![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0-orange) ![Tests](https://img.shields.io/badge/tests-102%20passed-brightgreen) ![Coverage](https://img.shields.io/badge/coverage-87%25-brightgreen) ![Quality](https://img.shields.io/badge/ruff-mypy-clean-green) ![License](https://img.shields.io/badge/license-MIT-green) ![Real-time](https://img.shields.io/badge/real--time-NO-red)

> The highest-value fact about a parcel is not its price — it is what you are **legally allowed to do with it**. ZoningIQ turns that into a fast, cited, date-stamped answer. Every claim carries a source, an effective date, a `checked_at` timestamp and a verification class. When it does not know, it says so.

---

## Contents

- [Why it exists](#why-it-exists)
- [What you get](#what-you-get)
- [Interface and operations](#interface-and-operations)
- [Pages and navigation](#pages-and-navigation)
- [60-second quick start](#60-second-quick-start)
- [Honest data policy](#honest-data-policy)
- [How it works](#how-it-works)
- [API](#api)
- [Verification chain](#verification-chain)
- [Security](#security)
- [Testing](#testing)
- [Deployment](#deployment)
- [Configuration](#configuration)
- [Hardening notes](#hardening-notes)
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

## Interface and operations

The front end is a single design system, not four independent pages. `static/tokens.css` owns the type scale, colour tokens, spacing, radii, focus states, dark mode, print rules and reduced-motion behaviour; `static/styles.css` holds only app layout. All three server-rendered templates consume the same sheet, so H1s, scores, pills and tables no longer drift between the app, the web report, the law hub and the PDF sheet.

| Area | What shipped |
|---|---|
| Navigation | Persistent sticky header on every page with Analyze, Law changes, Jurisdictions, Console, Method, Docs and Health, active-page state and skip links |
| Analysis form | Three-step flow (Location → Intent → Scope), empty defaults with placeholders, explicit units, per-step validation and session persistence |
| Progress | Real server-side stage events streamed over SSE from `POST /api/analyze/stream`; no simulated progress or invented stage names |
| Results | SVG feasibility gauge with a shaded heuristic band, parcel/setback envelope diagram, scrollable nine-tab dashboard with WAI-ARIA keyboard navigation |
| Provenance UX | Copy-citation and copy-shareable-link buttons beside every source and result |
| Power tools | Command palette (`Ctrl`/`Cmd` + `K`), as-of comparison mode, print/PDF sheet |
| Typography | Self-hosted Inter Variable (UI) and JetBrains Mono Variable (numeric/code), seven-step 1.2-ratio scale, `tabular-nums`, self-hosted `font-display: swap` with preload |
| Accessibility | 12px minimum type, AA-safe muted text, visible focus rings, semantic pills with icons (never colour alone), reduced-motion support, proper tablist keyboard pattern |
| Operations | `/console` UI for API keys, verification queue, watchlists, audit trail, batch jobs and law freshness, authenticated with a scoped API key held only in `sessionStorage` |
| Brand assets | SVG favicon, icon sprite and social preview image |

Font binaries are under `static/fonts/` with their SIL Open Font Licenses (`OFL-Inter.txt`, `OFL-JetBrainsMono.txt`).

---

## Pages and navigation

Every page shares the same sticky header, active-page state and skip link. Human-readable views live at clean paths; the raw JSON stays under `/api/`.

| Path | Purpose |
|---|---|
| `/` | Three-step analysis form, streamed progress and results |
| `/law/changes` | Captured law-change register with effective dates and `checked_at` |
| `/jurisdictions` | Coverage register; `/jurisdictions/{slug}` shows zones and law changes |
| `/console` | Operations UI for keys, reviews, watchlists, audit and jobs |
| `/method` | How parcels, snapshots, citations and verification classes are assembled |
| `/docs` | Human-readable API reference with a quick-start `curl` example |
| `/health` | Service status, version and statutory source freshness |
| `/analysis/{slug}` | Shareable, `noindex` web report for a stored analysis |
| `/api/docs`, `/openapi.json` | Interactive Swagger UI and OpenAPI document |

Navigation never points at a raw JSON endpoint: the JSON equivalents (`/api/jurisdictions`, `/api/health`, `/api/health/law-freshness`) are linked from the relevant pages as machine-readable views. After an analysis finishes, the progress panel switches from **Analysis running** to **Analysis complete** (or **Analysis failed**) while keeping the measured stage timings visible.

---

## 60-second quick start

```powershell
git clone https://github.com/dipakjad1993/ZoningIQ.git
cd ZoningIQ
python -m pip install -r requirements.txt -r requirements-dev.txt

# Local development only: keys off, live geocoding off
$env:ZONINGIQ_REQUIRE_API_KEY = "false"
$env:ZONINGIQ_GEOCODE_ENABLED = "false"
.\run.bat
```

macOS/Linux equivalent: `ZONINGIQ_REQUIRE_API_KEY=false ZONINGIQ_GEOCODE_ENABLED=false python -m uvicorn app.main:app --reload`

Settings are also read from a gitignored `.env` in the project root — copy `.env.example` and edit the values. `run.bat` starts uvicorn with `--reload`; include that flag if you launch the server manually so code changes are picked up. Open `http://127.0.0.1:8000` for the UI and `/docs` for the API reference. The form starts empty; click **Load demo** to populate the address and scope. Press `Ctrl`/`Cmd` + `K` for the command palette, and open `/console` for the operations UI (paste a scoped API key there).

```powershell
curl -X POST http://127.0.0.1:8000/api/analyze `
  -H "Content-Type: application/json" `
  -d '{"address":"200 N Spring St","city":"Los Angeles","state":"CA","apn":"DEMO-LA-001","intended_use":"ADU","proposed_scope":{"proposed_structure":"detached_adu","proposed_sf":900,"stories":1,"height_ft":16,"lot_area_sf":5200,"lot_width_ft":50,"lot_depth_ft":104,"front_setback_ft":20,"side_setback_ft":4,"rear_setback_ft":4,"existing_primary_sf":1600},"agent_claims":"You can definitely add an ADU and rent it on Airbnb."}'
```

The browser uses the streaming variant, which emits real stage timings as they happen:

```powershell
curl -N -X POST http://127.0.0.1:8000/api/analyze/stream `
  -H "Content-Type: application/json" `
  -d '{"city":"Los Angeles","state":"CA","intended_use":"ADU"}'
```

Events are `stage` (`start`/`done` with measured milliseconds), `result` (the full `AnalysisResult`) and `end`. The UI falls back to `POST /api/analyze` if streaming is unavailable.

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
| Local dimensions, uses, parcels, permits, precedent | **Illustrative** | Seeded fixtures. They drive the demonstration scoring (use, geometry and ADU components); illustrative precedent is excluded from numeric scoring and must never be used for a real decision |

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

`POST /api/analyze` validates with Pydantic v2, authenticates and rate-limits, resolves the parcel, runs the engines against `as_of`, deduplicates citations by verification rank and recency, scores, renders, and persists the result, fact atoms and a hash-chained audit entry. An idempotency key replays only an identical payload. `POST /api/analyze/stream` runs the same service in a worker thread and pushes a `stage` event before and after every timed function, so the UI shows measured progress rather than a fabricated animation.

---

## API

| Method | Path | Purpose | Scope |
|---|---|---|---|
| POST | `/api/analyze` | Full cited analysis; supports `Idempotency-Key` | `analyze` |
| POST | `/api/analyze/stream` | Same analysis as SSE: real `stage`, `result`, `end` events | `analyze` |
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
| GET | `/jurisdictions`, `/jurisdictions/{slug}` | Human-readable jurisdiction views | public |
| GET | `/method` | Method, provenance and verification classes | public |
| GET | `/docs` | Human-readable API reference | public |
| GET | `/health` | Human-readable status and law freshness | public |
| GET | `/api/docs`, `/openapi.json` | Swagger UI and OpenAPI document | public |
| GET | `/api/verification-queue` | Pending law reviews | `review` |
| POST | `/api/verification-queue/{id}/review` | Accept/reject a change; restores `verified` | `review` |
| POST / GET / DELETE | `/api/keys` | Issue, list, revoke scoped keys | `keys` |
| GET | `/api/audit`, `/api/audit/export` | Hash-chained audit log | `admin` |
| POST | `/api/watchlists` | Signed HTTPS webhook subscriptions | `watch` |
| GET / POST | `/mcp/tools`, `/mcp/call/{tool}` | Tool listing and invocation (REST-style) | `analyze` |
| GET | `/robots.txt`, `/sitemap.xml` | Crawler discovery | public |
| GET | `/console` | Operations UI for keys, reviews, watchlists, audit and jobs | UI, API key |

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
- **Input:** buffered body-size limits, bounded string fields, idempotency payload hashes, exact normalized matching instead of substring aliases.
- **Output:** tenant-scoped reads for all private routes, no database URL in health, no raw exception strings in any API output. The public `/analysis/{slug}` page is intentionally unscoped and shareable.
- **Headers:** HSTS, Permissions-Policy, COOP/COEP, referrer policy, nonce-based CSP with no `unsafe-inline`.
- **Webhooks:** HTTPS on port 443, public-host resolution check, no credentials in URL, HMAC-signed payloads; jurisdiction, use, zone and APN filters applied per change event.
- **Audit:** SHA-256 hash chain over every audit entry, written once per event by a single atomic writer.
- **Search:** `robots.txt`, `sitemap.xml`, absolute canonicals, 301 canonical redirects, escaped nonce-bearing JSON-LD, `noindex` on user-generated analyses; `Dataset` / `WebSite` / `Organization` / `BreadcrumbList` structured data on public pages. `ZONINGIQ_ENFORCE_NOINDEX` controls both the robots directive and the robots.txt rule. The sitemap never lists paths that `robots.txt` disallows.
- **No inline code in markup:** templates use external, nonce-compatible stylesheets and scripts, so the existing CSP needs no `unsafe-inline` for the UI. Fonts and icons are same-origin.

---

## Testing

```powershell
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q
python -m pytest -q --cov=app --cov-report=term-missing
python -m ruff check .
python -m ruff format --check .
python -m mypy app
```

`pytest-xdist` is included in the dev requirements; add `-n auto --dist loadfile` locally if you want parallel workers. CI runs the same gates on Python 3.11, 3.12 and 3.13, plus `pip-audit` and `bandit`.

**Current state: 102 tests pass; 87% coverage; ruff, format, mypy, Bandit and pip-audit clean.** Property-based tests cover Wilson bounds and envelope invariants; dedicated tests cover verbatim quotes, the baseline/diff/review cycle, claim grading, fee arithmetic, SSRF rejection, scope enforcement, idempotency mismatch, JSON-LD escaping, geocoder mismatch detection, the audit hash chain, owner-scoped reads with keys enabled, per-event watch filters, scoring weight renormalisation, real SSE stage events, the console route, the robots/sitemap consistency rule and every human-readable page and navigation target. CI runs Python 3.11/3.12/3.13 with coverage, dependency audit and Bandit.

---

## Deployment

```powershell
docker compose up --build
```

The compose stack runs Postgres 16, Redis 7 and four uvicorn workers. Set `POSTGRES_PASSWORD`, `REDIS_PASSWORD`, `WEBHOOK_SIGNING_SECRET`, `BOOTSTRAP_API_KEY` and `PUBLIC_BASE_URL` in your environment. Schema upgrades use Alembic; `init_db()` applies additive, non-destructive column upgrades, purges stale demo result artifacts and never renames databases to `.bak`.

---

## Configuration

All settings are prefixed `ZONINGIQ_`. Values are read from the process environment first, then from a gitignored `.env` in the project root. Copy `.env.example` to `.env` and replace every `CHANGE_ME` value; for local development set `ZONINGIQ_REQUIRE_API_KEY=false` and `ZONINGIQ_GEOCODE_ENABLED=false`. Because `.env` is read at startup, restart the server (or run it with `--reload`) after editing it.

| Variable | Default | Purpose |
|---|---|---|
| `ZONINGIQ_DATABASE_URL` | bundled SQLite file | SQLAlchemy URL; use Postgres in production |
| `ZONINGIQ_REQUIRE_API_KEY` | `true` | Require scoped keys on all private routes |
| `ZONINGIQ_BOOTSTRAP_API_KEY` | unset | Creates the initial all-scope admin key once |
| `ZONINGIQ_GEOCODE_ENABLED` | `true` | Live US Census geocoding |
| `ZONINGIQ_GEOCODE_CACHE_TTL_S` | `86400` | Geocode cache lifetime |
| `ZONINGIQ_RATE_LIMIT_PER_MINUTE` | `60` | Default request budget |
| `ZONINGIQ_MAX_REQUEST_BYTES` | `1000000` | Request body cap |
| `ZONINGIQ_LAW_FRESHNESS_MAX_AGE_DAYS` | `30` | Staleness threshold for captured statutes |
| `ZONINGIQ_PUBLIC_BASE_URL` | `http://localhost:8000` | Canonical and sitemap base URL |
| `ZONINGIQ_WEBHOOK_SIGNING_SECRET` | `change-me-in-production` | HMAC secret for watch alerts |
| `ZONINGIQ_REDIS_URL` | unset | Shared rate-limit backend |
| `ZONINGIQ_ENFORCE_NOINDEX` | `true` | Noindex meta + robots.txt rule for web reports |
| `ZONINGIQ_LOG_LEVEL` | `INFO` | Application logging level |
| `ZONINGIQ_CORS_ORIGINS` | empty | Comma-separated allowed origins |
| `ZONINGIQ_SEED_ON_STARTUP` | `false` | Load illustrative fixtures only when explicitly enabled |

---

## Hardening notes

- **Fail closed before writing.** Address mismatches return 422 before any analysis, fact atom or audit row is committed.
- **One audit event, one hash chain.** `record_audit` is the single atomic writer; every path (analyze, batch, MCP, law refresh) uses it, with `prev_hash` and `entry_hash` on every row.
- **Access control that holds in production.** Private read routes require the `read` scope; `/analysis/{slug}` is deliberately public and shareable.
- **Law freshness without false positives.** Page hashes and passage hashes are tracked separately, so an offline refresh after a network baseline no longer marks every rule stale. `old_sha256` is captured before row mutation.
- **Precise matching and filtering.** Jurisdiction and parcel joins use exact normalized identifiers; webhook watch targets apply use, jurisdiction, zone and APN filters per change event.
- **Structured data that renders.** JSON-LD carries the CSP nonce, `ZONINGIQ_ENFORCE_NOINDEX` controls both meta and robots directives, and canonical URLs no longer conflict with crawler rules.
- **Operable at load.** Fact atoms are written in one pass, law fetches run concurrently, raw exception strings never reach API responses, and every module logs through standard `logging`.
- **Streaming without body-replay conflicts.** The SSE path is exempt from the body-buffering replay wrapper and enforces the size cap through `Content-Length`, so the response stream and disconnect listener do not fight over the request body.

---

## Known limits

- No production jurisdiction data is bundled; city zones, parcels, permits and precedent are illustrative. Real adapters (Isopleth / Regrid / ZIMAS / municipal eCode) require credentials and licensing.
- No calibrated approval probability: calibration requires ten held-out, sourced observations.
- MCP endpoints are REST-style, not a JSON-RPC transport.
- Privacy deletion/retention endpoints require a policy decision; configure retention via `ZONINGIQ_PII_RETENTION_DAYS`.
- LA is the only jurisdiction with a dedicated short-term-rental rule module.
- Screening output is not legal advice and must be confirmed with the local planning department.
- Only Latin and Latin-ext font subsets are bundled; other writing systems need additional `@font-face` subsets.
- Accessibility automation (axe, Lighthouse CI, Core Web Vitals RUM) is documented as a recommendation but is not wired into CI yet.
- The console surfaces existing APIs only; it does not add endpoints that are absent from the backend (for example, there is no watchlist listing or deletion route).
- The Swagger UI at `/api/docs` loads external assets; the default CSP blocks them, so use `/docs` for the human-readable reference or `/openapi.json` for the machine-readable spec.

---

## Research basis

- [Pew: ADUs can meaningfully boost housing supply (Oct 2026)](https://www.pew.org/en/research-and-analysis/reports/2026/10/accessory-dwelling-units-can-meaningfully-boost-housing-supply)
- [Pew: states embracing housing reform in 2026](https://www.pew.org/en/research-and-analysis/articles/2026/10/29/more-states-have-embraced-housing-policy-reform-in-2026)
- [AEI: 2026 state housing supply legislation update](https://www.aei.org/wp-content/uploads/2026/10/AEI-2026-State-Housing-Supply-Legislation-Update-10.22.2026-final.pdf)
- [Google: AI optimization and search guidance](https://developers.google.com/search/docs/fundamentals/ai-optimization-guide)
- [Google: Core Web Vitals thresholds (LCP, INP, CLS)](https://developers.google.com/search/docs/appearance/core-web-vitals)
- [Atlassian: typography at scale](https://www.atlassian.com/blog/how-we-build/implementing-typography-at-scale-the-journey-behind-the-screens)
- [Lollypop: enterprise SaaS typography rules, 2026](https://lollypop.design/blog/2026/july/enterprise-saas-typography-rules/)
- Zoning data vendors and full comparison: [`docs/RESEARCH.md`](docs/RESEARCH.md)

---

## License

MIT. See [LICENSE](LICENSE).
