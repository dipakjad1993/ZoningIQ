# Data sources and verification register

## Verified sources (checked against official pages during build)

All links below are official California sources. Effective dates are taken from the amendment notes on the official code pages.

| Rule | Citation | Effective | Verified quote (excerpt) |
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
| Plain-language summary of prohibited local restrictions | HCD ADU fact sheet | current at build time | "Jurisdictions may... not... impose minimum lot size requirements... [or] require rear and side setbacks greater than four feet..." |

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

State law changes frequently. At minimum each quarter: re-fetch each leginfo section, diff the text, update effective dates, and re-run `python -m pytest -q`. Any change that alters a field in `STATE_RULES` (`app/engines/adu.py`) must be accompanied by an updated citation and a new verification date.
