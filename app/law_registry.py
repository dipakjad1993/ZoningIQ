from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date

from sqlalchemy.orm import Session

from app.models import LawFreshness
from app.provenance import make_citation
from app.schemas import Citation, CitationRole, Verification

LEGI = "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml"


@dataclass(frozen=True)
class LawRule:
    key: str
    section: str
    url: str
    effective_date: date
    exact_quote: str
    caption: str
    bill: str | None = None
    chapter: str | None = None
    role: CitationRole = "statute"


LAW_RULES: dict[str, LawRule] = {
    "jadu_max_sf": LawRule(
        key="jadu_max_sf",
        section="Gov. Code § 66313",
        url=f"{LEGI}?lawCode=GOV&sectionNum=66313",
        effective_date=date(2026, 1, 1),
        exact_quote=(
            "Junior accessory dwelling unit means a unit that is no more than 500 "
            "square feet of interior livable space..."
        ),
        caption="CA Gov. Code § 66313 - JADU maximum 500 sf",
        bill="SB 543",
        chapter="Stats. 2025, Ch. 520",
    ),
    "no_min_lot_size": LawRule(
        key="no_min_lot_size",
        section="Gov. Code § 66314(b)(1)",
        url=f"{LEGI}?lawCode=GOV&sectionNum=66314",
        effective_date=date(2026, 1, 1),
        exact_quote="These standards shall not include requirements on minimum lot size.",
        caption="CA Gov. Code § 66314(b)(1) - no minimum lot size",
        bill="AB 1170",
        chapter="Stats. 2025, Ch. 67, § 109",
    ),
    "attached_max_pct": LawRule(
        key="attached_max_pct",
        section="Gov. Code § 66314(d)(4)",
        url=f"{LEGI}?lawCode=GOV&sectionNum=66314",
        effective_date=date(2026, 1, 1),
        exact_quote=(
            "If there is an existing primary dwelling, the total floor area of an "
            "attached accessory dwelling unit shall not exceed 50 percent of the "
            "existing primary dwelling."
        ),
        caption="CA Gov. Code § 66314(d)(4) - attached ADU maximum",
        bill="AB 1170",
        chapter="Stats. 2025, Ch. 67, § 109",
    ),
    "detached_max_sf": LawRule(
        key="detached_max_sf",
        section="Gov. Code § 66314(d)(5)",
        url=f"{LEGI}?lawCode=GOV&sectionNum=66314",
        effective_date=date(2026, 1, 1),
        exact_quote=(
            "The total floor area for a detached accessory dwelling unit shall not exceed 1,200 square feet."
        ),
        caption="CA Gov. Code § 66314(d)(5) - detached ADU maximum",
        bill="AB 1170",
        chapter="Stats. 2025, Ch. 67, § 109",
    ),
    "setback_ft": LawRule(
        key="setback_ft",
        section="Gov. Code § 66314(d)(7)",
        url=f"{LEGI}?lawCode=GOV&sectionNum=66314",
        effective_date=date(2026, 1, 1),
        exact_quote=(
            "No setback shall be required for an existing living area or accessory "
            "structure or a structure constructed in the same location and to the "
            "same dimensions as an existing structure that is converted to an "
            "accessory dwelling unit or to a portion of an accessory dwelling unit, "
            "and a setback of no more than four feet from the side and rear lot "
            "lines shall be required for an accessory dwelling unit that is not "
            "converted from an existing structure or a new structure constructed in "
            "the same location and to the same dimensions as an existing structure."
        ),
        caption="CA Gov. Code § 66314(d)(7) - side/rear setback ceiling",
        bill="AB 1170",
        chapter="Stats. 2025, Ch. 67, § 109",
    ),
    "parking": LawRule(
        key="parking",
        section="Gov. Code § 66314(d)(10)(A)",
        url=f"{LEGI}?lawCode=GOV&sectionNum=66314",
        effective_date=date(2026, 1, 1),
        exact_quote=(
            "Parking requirements for accessory dwelling units shall not exceed one "
            "parking space per accessory dwelling unit or per bedroom, whichever is less."
        ),
        caption="CA Gov. Code § 66314(d)(10) - parking limits",
        bill="AB 1170",
        chapter="Stats. 2025, Ch. 67, § 109",
    ),
    "sprinklers": LawRule(
        key="sprinklers",
        section="Gov. Code § 66314(d)(12)",
        url=f"{LEGI}?lawCode=GOV&sectionNum=66314",
        effective_date=date(2026, 1, 1),
        exact_quote=(
            "Accessory dwelling units shall not be required to provide fire "
            "sprinklers if they are not required for the primary residence."
        ),
        caption="CA Gov. Code § 66314(d)(12) - fire sprinklers",
        bill="AB 1170",
        chapter="Stats. 2025, Ch. 67, § 109",
    ),
    "owner_occupancy": LawRule(
        key="owner_occupancy",
        section="Gov. Code § 66315",
        url=f"{LEGI}?lawCode=GOV&sectionNum=66315",
        effective_date=date(2024, 3, 25),
        exact_quote=(
            "No additional standards, including an owner-occupant requirement, shall "
            "be imposed except that a local agency may require that the property may "
            "be used for rentals of terms 30 days or longer."
        ),
        caption="CA Gov. Code § 66315 - no owner-occupancy requirement",
        chapter="Stats. 2024, Ch. 7",
    ),
    "local_min_sf": LawRule(
        key="local_min_sf",
        section="Gov. Code § 66321(b)(2)",
        url=f"{LEGI}?lawCode=GOV&sectionNum=66321",
        effective_date=date(2026, 1, 1),
        exact_quote=(
            "A local agency shall not establish a maximum square footage requirement "
            "for an accessory dwelling unit that is less than 850 square feet, or "
            "1,000 square feet for an accessory dwelling unit with more than one bedroom."
        ),
        caption="CA Gov. Code § 66321(b)(2) - local size floor",
        bill="SB 543",
        chapter="Stats. 2025, Ch. 520",
    ),
    "height": LawRule(
        key="height",
        section="Gov. Code § 66321(b)(4)",
        url=f"{LEGI}?lawCode=GOV&sectionNum=66321",
        effective_date=date(2026, 1, 1),
        exact_quote=(
            "A local agency shall allow a detached accessory dwelling unit to have a "
            "height of at least 16 feet, except as otherwise provided in this paragraph; "
            "18 feet if the unit is located within half a mile of a major transit stop "
            "or on a parcel with an existing or proposed multifamily dwelling; and, for "
            "an attached accessory dwelling unit, the height shall be at least 25 feet "
            "or the height limit for the existing primary dwelling, whichever is less."
        ),
        caption="CA Gov. Code § 66321(b)(4) - height floors",
        bill="SB 543",
        chapter="Stats. 2025, Ch. 520",
    ),
    "ministerial": LawRule(
        key="ministerial",
        section="Gov. Code § 66323",
        url=f"{LEGI}?lawCode=GOV&sectionNum=66323",
        effective_date=date(2026, 1, 1),
        exact_quote=(
            "A local agency shall ministerially approve an application for a building "
            "permit for an accessory dwelling unit or junior accessory dwelling unit "
            "that meets the requirements of this article."
        ),
        caption="CA Gov. Code § 66323 - ministerial approval paths",
        bill="SB 543",
        chapter="Stats. 2025, Ch. 520",
    ),
    "nonconforming": LawRule(
        key="nonconforming",
        section="Gov. Code § 66323(c)",
        url=f"{LEGI}?lawCode=GOV&sectionNum=66323",
        effective_date=date(2026, 1, 1),
        exact_quote=(
            "A local agency shall not require the correction of nonconforming zoning "
            "conditions as a condition of approval of an application for an accessory "
            "dwelling unit pursuant to this section."
        ),
        caption="CA Gov. Code § 66323(c) - nonconforming conditions",
        bill="SB 543",
        chapter="Stats. 2025, Ch. 520",
    ),
    "impact_fee_exemption": LawRule(
        key="impact_fee_exemption",
        section="Gov. Code § 66311.5(c)",
        url=f"{LEGI}?lawCode=GOV&sectionNum=66311.5",
        effective_date=date(2026, 1, 1),
        exact_quote=(
            "An accessory dwelling unit of 750 square feet or less of interior "
            "livable space shall be exempt from impact fees."
        ),
        caption="CA Gov. Code § 66311.5(c) - impact fee exemption",
    ),
    "ab956": LawRule(
        key="ab956",
        section="Gov. Code § 66323(a)(2) (AB 956)",
        url="https://leginfo.legislature.ca.gov/faces/billTextClient.xhtml?bill_id=202520260AB956",
        effective_date=date(2027, 1, 1),
        exact_quote=(
            "A local agency shall ministerially approve two detached, new construction "
            "accessory dwelling units on a lot with a proposed or existing single-family "
            "dwelling, each of which may have side and rear yard setbacks of no more "
            "than four feet."
        ),
        caption="AB 956 - two detached by-right ADUs",
        bill="AB 956",
        chapter="Ch. 791, Stats. 2026",
    ),
    "sb1117": LawRule(
        key="sb1117",
        section="Gov. Code § 66311.5(c) (SB 1117)",
        url="https://leginfo.legislature.ca.gov/faces/billTextClient.xhtml?bill_id=202520260SB1117",
        effective_date=date(2027, 1, 1),
        exact_quote=(
            "For a lot with no more than two accessory dwelling units, the proportion "
            "of an impact fee shall be calculated based only on the area in excess of "
            "750 square feet of interior livable space of the accessory dwelling unit."
        ),
        caption="SB 1117 - marginal impact fees above 750 sf",
        bill="SB 1117",
        chapter="Ch. 809, Stats. 2026",
    ),
}


def registry_citation(key: str, label: str | None = None) -> Citation:
    rule = LAW_RULES[key]
    return make_citation(
        label=label or rule.caption,
        section=rule.section,
        source_url=rule.url,
        effective_date=rule.effective_date,
        verification="snapshot",
        quote=rule.exact_quote,
        quote_exact=rule.exact_quote,
        role=rule.role,
        captured_at="2026-11-29T00:00:00+00:00",
        checked_at="2026-11-29T00:00:00+00:00",
        freshness_note=(
            "Build-time capture. Not real-time. Re-check against the official source "
            "before relying on this rule."
        ),
    )


def citation_for(db: Session | None, key: str, label: str | None = None) -> Citation:
    row = db.query(LawFreshness).filter(LawFreshness.rule_key == key).first() if db else None
    if row is None:
        return registry_citation(key, label)
    rule = LAW_RULES.get(key)
    verification: Verification = row.verification  # type: ignore[assignment]
    return make_citation(
        label=label or (rule.caption if rule else row.section),
        section=row.section,
        source_url=row.source_url,
        effective_date=row.effective_date,
        verification=verification,
        quote=row.quote_exact,
        quote_exact=row.quote_exact,
        role=rule.role if rule else "statute",
        captured_at=row.captured_at.isoformat() if row.captured_at else None,
        checked_at=row.checked_at.isoformat() if row.checked_at else None,
        source_sha256=row.source_sha256,
        freshness_note=row.notes,
    )


def in_effect(key: str, as_of: date) -> bool:
    return LAW_RULES[key].effective_date <= as_of


def seed_law_freshness(db: Session) -> None:
    from app.provenance import sha256_text

    if db.query(LawFreshness).count() > 0:
        return
    captured = "2026-11-29T00:00:00+00:00"
    from datetime import datetime

    captured_dt = datetime(2026, 11, 29, tzinfo=UTC)
    for rule in LAW_RULES.values():
        db.add(
            LawFreshness(
                rule_key=rule.key,
                section=rule.section,
                source_url=rule.url,
                effective_date=rule.effective_date,
                effective_date_precision="day",
                quote_exact=rule.exact_quote,
                source_sha256=sha256_text(rule.exact_quote),
                verification="snapshot",
                captured_at=captured_dt,
                checked_at=captured_dt,
                bill=rule.bill,
                chapter=rule.chapter,
                notes=f"Captured {captured}; not real-time. Diff on each scheduled check.",
            )
        )
    db.commit()
