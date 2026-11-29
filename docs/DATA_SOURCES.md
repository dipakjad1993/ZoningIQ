# Data sources and verification register

## Captured sources (NOT real-time)

All links below are official California sources. Effective dates are taken from the amendment notes on the official code pages. Every row is a **captured snapshot** with `captured_at = 2026-11-29T00:00:00+00:00` and a `checked_at` timestamp in `law_freshness`. ZoningIQ does not claim real-time coverage or 100% accuracy, and it will downgrade any rule to `stale_pending_review` when the source hash changes.

| Rule | Citation | Effective | Exact quote (captured excerpt) |
|---|---|---|---|
| ADU definition, JADU ≤ 500 sf | Gov. Code § 66313 (SB 543, Stats. 2025, Ch. 520) | 2026-01-01 | "Junior accessory dwelling unit means a unit that is no more than 500 square feet of interior livable space..." |
| Local ADU ordinance standards; no minimum lot size | Gov. Code § 66314(b)(1) (AB 1170, Stats. 2025, Ch. 67) | 2026-01-01 | "These standards shall not include requirements on minimum lot size." |
| Detached ADU ≤ 1,200 sf | Gov. Code § 66314(d)(5) | 2026-01-01 | "The total floor area for a detached accessory dwelling unit shall not exceed 1,200 square feet." |
| Attached ADU ≤ 50% of primary | Gov. Code § 66314(d)(4) | 2026-01-01 | "the total floor area of an attached accessory dwelling unit shall not exceed 50 percent of the existing primary dwelling." |
| Side/rear setback ≤ 4 ft; 0 ft for in-place conversions | Gov. Code § 66314(d)(7) | 2026-01-01 | "a setback of no more than four feet from the side and rear lot lines shall be required..." |
| Parking ≤ 1 space per ADU or bedroom | Gov. Code § 66314(d)(10)(A) | 2026-01-01 | "Parking requirements for accessory dwelling units shall not exceed one parking space per accessory dwelling unit or per bedroom, whichever is less." |
| No fire sprinklers unless primary has them | Gov. Code § 66314(d)(12); § 66323(d) | 2026-01-01 | "Accessory dwelling units shall not be required to provide fire sprinklers if they are not required for the primary residence." |
| No owner-occupancy requirement; 30-day rental minimum allowed | Gov. Code § 66315 (Stats. 2024, Ch. 7) | 2024-03-25 | "No additional standards... shall be used or imposed, including an owner-occupant requirement, except that a local agency may require that the property may be used for rentals of terms 30 days or longer." |
| Local size floor 850 sf / 1,000 sf for 2+ bedrooms; height floors 16/18/25 ft | Gov. Code § 66321(b)(2), (b)(4) (SB 543) | 2026-01-01 | "A local agency shall not establish... a maximum square footage requirement... that is less than... 850 square feet... [or] 1,000 square feet... for more than one bedroom." |
| Ministerial approval paths; no cure of nonconforming conditions | Gov. Code § 66323(a)-(c) (SB 543) | 2026-01-01 | "a local agency shall ministerially approve an application... [and] shall not require... the correction of nonconforming zoning conditions." |
| Plain-language summary of prohibited local restrictions | HCD ADU fact sheet | captured 2026-11-29 | "Jurisdictions may... not... impose minimum lot size requirements... [or] require rear and side setbacks greater than four feet..." |
| Two detached by-right ADUs | AB 956, Ch. 791, Stats. 2026, § 66323(a)(2) | 2027-01-01 | Two detached new-construction ADUs on a single-family lot, each cappable at 800 sf; signed 2026-09-29, effective under Gov. Code § 9600. |
| Marginal impact fees above 750 sf | SB 1117, Ch. 809, Stats. 2026, § 66311.5(c) | 2027-01-01 | For lots with no more than two ADUs, impact fees apply only to area above 750 sf; charter cities included. |
| Article 2 provenance note | Stats. 2024, Ch. 7, Sec. 20; § 66314 amended by Stats. 2025, Ch. 67, § 109 (AB 1170) | 2026-01-01 | Article 2 (§§ 66314–66331) was added in 2024; § 66314's current text is the 2025 amendment effective 1 January 2026. Do not conflate the two. |

URLs:

- https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=GOV&sectionNum=66313
- https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=GOV&sectionNum=66314
- https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=GOV&sectionNum=66315
- https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=GOV&sectionNum=66321
- https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=GOV&sectionNum=66323
- https://www.hcd.ca.gov/sites/default/files/docs/planning-and-community/adu.pdf
- https://www.hcd.ca.gov/sites/default/files/docs/policy-and-research/adu-handbook-update.pdf

## Live source (no key)

- **US Census Bureau Geocoder** — `https://geocoding.geo.census.gov/geocoder/geographies/onelineaddress`
  Verified live with a real address during build; returns coordinates, Census place/county/tract/block. It does **not** return zoning.

## Illustrative data (not authoritative)

The seeded jurisdictions (Los Angeles, San Francisco, Oakland), zone dimensions, use tables, parcels, permit records, precedent cases, and ordinance-watch items are demonstration fixtures. They are labeled `illustrative` in every output. They exist to exercise the full pipeline end-to-end, not to describe any real property.

## What must be integrated for production

1. **Parcel fabric + zoning** — county assessor GIS and adopted zoning maps (often Esri REST services or Socrata datasets). One adapter per jurisdiction.
2. **Ordinance text with effective dates** — municipal eCode (Municode/General Code) or adopted PDFs, captured with a `captured_at` timestamp.
3. **Permits** — municipal open-data portals (e.g., Socrata APIs), joined by APN.
4. **Precedent** — planning commission agenda/minutes and variance decisions, normalized into case records with outcomes.
5. **Change watch** — planning agenda feeds, introductions, and adopted ordinances with effective dates.
6. **State-law overlays** — other states' ADU/missing-middle statutes; currently only California is encoded.

## Re-verification procedure

State law changes frequently. The automated procedure is:

1. `POST /api/jobs/law-refresh` (requires the `jobs` scope) fetches each URL, hashes the captured page body with SHA-256, stores an idempotent `source_snapshots` row with the normalised text, updates `checked_at`, and records both a page hash (`source_sha256`/`raw_sha256`) and a verbatim-passage hash (`quote_sha256`) with character offsets.
2. The first fetch establishes a baseline instead of a false "changed" event. Subsequent fetches compare the page hash. On mismatch the rule alone is set to `stale_pending_review`, one deduplicated `law_change_events` row is written with old/new quotes, and a `verification_queue` item is opened.
3. A reviewer calls `POST /api/verification-queue/{id}/review` with `accept` or `reject`. Accepting writes the new verbatim passage, refreshes `quote_sha256`, and sets `verification=verified`. Rejecting retains the prior passage and sets `snapshot`. Either way the change event is resolved and cannot fire twice.
4. Staleness is computed from `ZONINGIQ_LAW_FRESHNESS_MAX_AGE_DAYS` and surfaced by `/api/health/law-freshness`. Tests in `tests/test_provenance.py`, `tests/test_law_watch.py` and `tests/test_enterprise_hardening.py` cover verbatim quotes, baseline/diff, review/restore and effective-date gates. Run `python -m pytest`, `python -m ruff check .`, `python -m ruff format --check .` and `python -m mypy app` before deploying.

Never upgrade a verification status without a fresh hash and `checked_at`. Never fabricate a source URL.
