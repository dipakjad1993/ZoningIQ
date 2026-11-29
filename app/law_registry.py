from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, date, datetime

from sqlalchemy.orm import Session

from app.models import LawFreshness
from app.provenance import make_citation, sha256_text
from app.schemas import Citation, CitationRole, Verification

LEGI = "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml"
CAPTURED_AT = datetime(2026, 11, 29, tzinfo=UTC)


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
    source_kind: str = "code"
    affects_uses: tuple[str, ...] = field(default_factory=tuple)


# Every string below is a verbatim passage copied from the official source at
# CAPTURED_AT. Paraphrases are not permitted in this registry: the hash stored on
# a LawFreshness row is the hash of this passage and of the captured page bytes.
LAW_RULES: dict[str, LawRule] = {
    "jadu_max_sf": LawRule(
        key="jadu_max_sf",
        section="Gov. Code § 66313(d)",
        url=f"{LEGI}?lawCode=GOV&sectionNum=66313",
        effective_date=date(2026, 1, 1),
        exact_quote=(
            "“Junior accessory dwelling unit” means a unit that is no more than 500 "
            "square feet of interior livable space in size and contained entirely within "
            "a single-family residence. A junior accessory dwelling unit may include "
            "separate sanitation facilities, or may share sanitation facilities with the "
            "existing structure."
        ),
        caption="CA Gov. Code § 66313(d) - JADU maximum 500 sf",
        bill="SB 543",
        chapter="Stats. 2025, Ch. 520, Sec. 2",
        affects_uses=("junior_accessory_dwelling_unit",),
    ),
    "no_min_lot_size": LawRule(
        key="no_min_lot_size",
        section="Gov. Code § 66314(b)(1)",
        url=f"{LEGI}?lawCode=GOV&sectionNum=66314",
        effective_date=date(2026, 1, 1),
        exact_quote="These standards shall not include requirements on minimum lot size.",
        caption="CA Gov. Code § 66314(b)(1) - no minimum lot size",
        bill="AB 1170",
        chapter="Stats. 2025, Ch. 67, Sec. 109",
        affects_uses=("accessory_dwelling_unit", "junior_accessory_dwelling_unit"),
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
        chapter="Stats. 2025, Ch. 67, Sec. 109",
        affects_uses=("accessory_dwelling_unit",),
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
        chapter="Stats. 2025, Ch. 67, Sec. 109",
        affects_uses=("accessory_dwelling_unit",),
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
            "and a setback of no more than four feet from the side and rear lot lines "
            "shall be required for an accessory dwelling unit that is not converted "
            "from an existing structure or a new structure constructed in the same "
            "location and to the same dimensions as an existing structure."
        ),
        caption="CA Gov. Code § 66314(d)(7) - side/rear setback ceiling",
        bill="AB 1170",
        chapter="Stats. 2025, Ch. 67, Sec. 109",
        affects_uses=("accessory_dwelling_unit",),
    ),
    "parking": LawRule(
        key="parking",
        section="Gov. Code § 66314(d)(10)(A)",
        url=f"{LEGI}?lawCode=GOV&sectionNum=66314",
        effective_date=date(2026, 1, 1),
        exact_quote=(
            "Parking requirements for accessory dwelling units shall not exceed one "
            "parking space per accessory dwelling unit or per bedroom, whichever is less. "
            "These spaces may be provided as tandem parking on a driveway."
        ),
        caption="CA Gov. Code § 66314(d)(10) - parking limits",
        bill="AB 1170",
        chapter="Stats. 2025, Ch. 67, Sec. 109",
        affects_uses=("accessory_dwelling_unit",),
    ),
    "sprinklers": LawRule(
        key="sprinklers",
        section="Gov. Code § 66314(d)(12)",
        url=f"{LEGI}?lawCode=GOV&sectionNum=66314",
        effective_date=date(2026, 1, 1),
        exact_quote=(
            "Accessory dwelling units shall not be required to provide fire sprinklers "
            "if they are not required for the primary residence. The construction of an "
            "accessory dwelling unit shall not trigger a requirement for fire sprinklers "
            "to be installed in the existing primary dwelling."
        ),
        caption="CA Gov. Code § 66314(d)(12) - fire sprinklers",
        bill="AB 1170",
        chapter="Stats. 2025, Ch. 67, Sec. 109",
        affects_uses=("accessory_dwelling_unit",),
    ),
    "owner_occupancy": LawRule(
        key="owner_occupancy",
        section="Gov. Code § 66315",
        url=f"{LEGI}?lawCode=GOV&sectionNum=66315",
        effective_date=date(2024, 3, 25),
        exact_quote=(
            "Section 66314 establishes the maximum standards that a local agency shall "
            "use to evaluate a proposed accessory dwelling unit on a lot that includes a "
            "proposed or existing single-family dwelling. No additional standards, other "
            "than those provided in Section 66314, shall be used or imposed, including an "
            "owner-occupant requirement, except that a local agency may require that the "
            "property may be used for rentals of terms 30 days or longer."
        ),
        caption="CA Gov. Code § 66315 - no owner-occupancy requirement",
        bill="SB 477",
        chapter="Stats. 2024, Ch. 7, Sec. 20",
        affects_uses=("accessory_dwelling_unit",),
    ),
    "local_min_sf": LawRule(
        key="local_min_sf",
        section="Gov. Code § 66321(b)(2)",
        url=f"{LEGI}?lawCode=GOV&sectionNum=66321",
        effective_date=date(2026, 1, 1),
        exact_quote=(
            "A maximum square footage requirement for either an attached or detached "
            "accessory dwelling unit that is less than either of the following: "
            "(A) Eight hundred fifty square feet of interior livable space. "
            "(B) One thousand square feet of interior livable space for an accessory "
            "dwelling unit that provides more than one bedroom."
        ),
        caption="CA Gov. Code § 66321(b)(2) - local size floor",
        bill="SB 543",
        chapter="Stats. 2025, Ch. 520, Sec. 5",
        affects_uses=("accessory_dwelling_unit",),
    ),
    "height": LawRule(
        key="height",
        section="Gov. Code § 66321(b)(4)",
        url=f"{LEGI}?lawCode=GOV&sectionNum=66321",
        effective_date=date(2026, 1, 1),
        exact_quote=(
            "Any height limitation that does not allow at least the following, as applicable: "
            "(A) A height of 16 feet for a detached accessory dwelling unit on a lot with an "
            "existing or proposed single family or multifamily dwelling unit. "
            "(B) A height of 18 feet for a detached accessory dwelling unit on a lot with an "
            "existing or proposed single family or multifamily dwelling unit that is within "
            "one-half of one mile walking distance of a major transit stop or a high-quality "
            "transit corridor, as those terms are defined in Section 21155 of the Public "
            "Resources Code. A local agency shall also allow an additional two feet in "
            "height to accommodate a roof pitch on the accessory dwelling unit that is "
            "aligned with the roof pitch of the primary dwelling unit. "
            "(C) A height of 18 feet for a detached accessory dwelling unit on a lot with an "
            "existing or proposed multifamily, multistory dwelling. "
            "(D) A height of 25 feet or the height limitation in the local zoning ordinance "
            "that applies to the primary dwelling, whichever is lower, for an accessory "
            "dwelling unit that is attached to a primary dwelling. This subparagraph shall "
            "not require a local agency to allow an accessory dwelling unit to exceed two stories."
        ),
        caption="CA Gov. Code § 66321(b)(4) - height floors",
        bill="SB 543",
        chapter="Stats. 2025, Ch. 520, Sec. 5",
        affects_uses=("accessory_dwelling_unit",),
    ),
    "ministerial": LawRule(
        key="ministerial",
        section="Gov. Code § 66323(a)",
        url=f"{LEGI}?lawCode=GOV&sectionNum=66323",
        effective_date=date(2026, 1, 1),
        exact_quote=(
            "Notwithstanding Sections 66314 to 66322, inclusive, a local agency shall "
            "ministerially approve an application for a building permit within a "
            "residential or mixed-use zone to create any of the following units, or any "
            "combination of the following units:"
        ),
        caption="CA Gov. Code § 66323(a) - ministerial approval paths",
        bill="SB 543",
        chapter="Stats. 2025, Ch. 520, Sec. 6",
        affects_uses=("accessory_dwelling_unit", "junior_accessory_dwelling_unit"),
    ),
    "nonconforming": LawRule(
        key="nonconforming",
        section="Gov. Code § 66323(c)",
        url=f"{LEGI}?lawCode=GOV&sectionNum=66323",
        effective_date=date(2026, 1, 1),
        exact_quote=(
            "A local agency shall not require, as a condition for ministerial approval of "
            "a permit application for the creation of an accessory dwelling unit or a "
            "junior accessory dwelling unit, the correction of nonconforming zoning conditions."
        ),
        caption="CA Gov. Code § 66323(c) - nonconforming conditions",
        bill="SB 543",
        chapter="Stats. 2025, Ch. 520, Sec. 6",
        affects_uses=("accessory_dwelling_unit", "junior_accessory_dwelling_unit"),
    ),
    "impact_fee_exemption": LawRule(
        key="impact_fee_exemption",
        section="Gov. Code § 66311.5(c)(1)",
        url=f"{LEGI}?lawCode=GOV&sectionNum=66311.5",
        effective_date=date(2026, 1, 1),
        exact_quote=(
            "A local agency, special district, or water corporation shall not impose any "
            "impact fee upon the development of an accessory dwelling unit that has 750 "
            "square feet of interior livable space or less or a junior accessory dwelling "
            "unit that has 500 square feet of interior livable space or less. Any impact "
            "fees charged for an accessory dwelling unit that has more than 750 square "
            "feet of interior livable space shall be charged proportionately in relation "
            "to the square footage of the primary dwelling unit."
        ),
        caption="CA Gov. Code § 66311.5(c)(1) - impact fee exemption",
        bill="SB 543",
        chapter="Stats. 2025, Ch. 520, Sec. 7",
        affects_uses=("accessory_dwelling_unit", "junior_accessory_dwelling_unit"),
    ),
    "ab956": LawRule(
        key="ab956",
        section="Gov. Code § 66323(a)(2) (AB 956)",
        url="https://leginfo.legislature.ca.gov/faces/billTextClient.xhtml?bill_id=202520260AB956",
        effective_date=date(2027, 1, 1),
        exact_quote=(
            "Two detached, new construction, accessory dwelling units that do not exceed "
            "four-foot side and rear yard setbacks for a lot with a proposed or existing "
            "single-family dwelling. A local agency may impose the following conditions "
            "on a detached, new construction, accessory dwelling unit: "
            "(A) A total floor area limitation of not more than 800 square feet of livable space. "
            "(B) A height limitation as provided in subparagraph (A), (B), or (C) of "
            "paragraph (4) of subdivision (b) of Section 66321, as applicable."
        ),
        caption="AB 956 - two detached by-right ADUs",
        bill="AB 956",
        chapter="Ch. 791, Stats. 2026",
        source_kind="bill",
        affects_uses=("accessory_dwelling_unit",),
    ),
    "ab956_jadu": LawRule(
        key="ab956_jadu",
        section="Gov. Code § 66323(b) (AB 956)",
        url="https://leginfo.legislature.ca.gov/faces/billTextClient.xhtml?bill_id=202520260AB956",
        effective_date=date(2027, 1, 1),
        exact_quote=(
            "Notwithstanding subdivision (a), a local agency is not required to "
            "ministerially approve an application for a building permit to create a "
            "junior accessory dwelling unit on the same lot where two detached, new "
            "construction, accessory dwelling units have been constructed pursuant to "
            "paragraph (2) of subdivision (a)."
        ),
        caption="AB 956 - JADU not required with two detached ADUs",
        bill="AB 956",
        chapter="Ch. 791, Stats. 2026",
        source_kind="bill",
        affects_uses=("junior_accessory_dwelling_unit",),
    ),
    "ab956_civ": LawRule(
        key="ab956_civ",
        section="Civil Code §§ 714.3, 4751 (AB 956)",
        url="https://leginfo.legislature.ca.gov/faces/billTextClient.xhtml?bill_id=202520260AB956",
        effective_date=date(2027, 1, 1),
        exact_quote=(
            "Any covenant, restriction, or condition contained in any deed, contract, "
            "security instrument, or other instrument affecting the transfer or sale of "
            "any interest in real property that either effectively prohibits or "
            "unreasonably restricts the construction or use of an accessory dwelling unit "
            "or junior accessory dwelling unit on a lot zoned to allow single-family "
            "residential use that meets the requirements of Article 2 (commencing with "
            "Section 66314) of Chapter 13 or Article 3 (commencing with Section 66333) "
            "of Chapter 13 of Division 1 of Title 7 of the Government Code is void and "
            "unenforceable."
        ),
        caption="AB 956 - HOA and deed restrictions voided",
        bill="AB 956",
        chapter="Ch. 791, Stats. 2026",
        source_kind="bill",
        role="ordinance",
        affects_uses=("accessory_dwelling_unit", "junior_accessory_dwelling_unit"),
    ),
    "sb1117": LawRule(
        key="sb1117",
        section="Gov. Code § 66311.5(c)(1)(B) (SB 1117)",
        url="https://leginfo.legislature.ca.gov/faces/billTextClient.xhtml?bill_id=202520260SB1117",
        effective_date=date(2027, 1, 1),
        exact_quote=(
            "For up to two accessory dwelling units on a lot, any impact fees charged for "
            "an accessory dwelling unit that has more than 750 square feet of interior "
            "livable space shall be charged proportionately in relation to the square "
            "footage of the primary dwelling unit, and only on the area in excess of 750 "
            "square feet of interior livable space."
        ),
        caption="SB 1117 - marginal impact fees above 750 sf",
        bill="SB 1117",
        chapter="Ch. 809, Stats. 2026",
        source_kind="bill",
        affects_uses=("accessory_dwelling_unit",),
    ),
    "sb1117_third": LawRule(
        key="sb1117_third",
        section="Gov. Code § 66311.5(c)(1)(C) (SB 1117)",
        url="https://leginfo.legislature.ca.gov/faces/billTextClient.xhtml?bill_id=202520260SB1117",
        effective_date=date(2027, 1, 1),
        exact_quote=(
            "For properties with more than two accessory dwelling units on a lot, any "
            "impact fees charged for an accessory dwelling unit that has more than 750 "
            "square feet of interior livable space shall be charged proportionately in "
            "relation to the square footage of the primary dwelling unit."
        ),
        caption="SB 1117 - third and additional ADUs retain full proportional area",
        bill="SB 1117",
        chapter="Ch. 809, Stats. 2026",
        source_kind="bill",
        affects_uses=("accessory_dwelling_unit",),
    ),
}

SECTION_RENUMBERS: dict[str, tuple[date, str]] = {
    "nonconforming": (date(2027, 1, 1), "Gov. Code § 66323(d)"),
    "ministerial": (date(2027, 1, 1), "Gov. Code § 66323(a) (as amended by AB 956)"),
}


def section_for(key: str, as_of: date | None = None) -> str:
    rule = LAW_RULES[key]
    override = SECTION_RENUMBERS.get(key)
    if override and as_of is not None and as_of >= override[0]:
        return override[1]
    return rule.section


def registry_citation(key: str, label: str | None = None, as_of: date | None = None) -> Citation:
    rule = LAW_RULES[key]
    section = section_for(key, as_of)
    note = "Verbatim passage captured from the official source. Not real-time. Re-check before filing."
    if key in SECTION_RENUMBERS:
        change_date, new_section = SECTION_RENUMBERS[key]
        note = f"Renumbering warning: from {change_date.isoformat()} this provision is {new_section}. {note}"
    return make_citation(
        label=label or rule.caption,
        section=section,
        source_url=rule.url,
        effective_date=rule.effective_date,
        verification="snapshot",
        quote=rule.exact_quote,
        quote_exact=rule.exact_quote,
        role=rule.role,
        captured_at=CAPTURED_AT.isoformat(),
        checked_at=CAPTURED_AT.isoformat(),
        source_sha256=sha256_text(rule.exact_quote),
        freshness_note=note,
    )


def citation_for(
    db: Session | None, key: str, label: str | None = None, as_of: date | None = None
) -> Citation:
    row = db.query(LawFreshness).filter(LawFreshness.rule_key == key).first() if db else None
    if row is None:
        return registry_citation(key, label, as_of)
    rule = LAW_RULES.get(key)
    verification: Verification = row.verification  # type: ignore[assignment]
    section = section_for(key, as_of) if rule else (row.section or "")
    note = row.notes or ""
    if key in SECTION_RENUMBERS:
        change_date, new_section = SECTION_RENUMBERS[key]
        note = f"Renumbering warning: from {change_date.isoformat()} this provision is {new_section}. {note}"
    return make_citation(
        label=label or (rule.caption if rule else row.section or key),
        section=section,
        source_url=row.source_url,
        effective_date=row.effective_date,
        verification=verification,
        quote=row.quote_exact,
        quote_exact=row.quote_exact,
        role=rule.role if rule else "statute",
        captured_at=row.captured_at.isoformat() if row.captured_at else None,
        checked_at=row.checked_at.isoformat() if row.checked_at else None,
        source_sha256=row.raw_sha256 or row.source_sha256,
        freshness_note=note,
    )


def in_effect(key: str, as_of: date) -> bool:
    return LAW_RULES[key].effective_date <= as_of


def seed_law_freshness(db: Session) -> None:
    for rule in LAW_RULES.values():
        row = db.query(LawFreshness).filter(LawFreshness.rule_key == rule.key).first()
        if row is None:
            row = LawFreshness(
                rule_key=rule.key,
                section=rule.section,
                source_url=rule.url,
                effective_date=rule.effective_date,
                effective_date_precision="day",
                quote_exact=rule.exact_quote,
                quote_sha256=sha256_text(rule.exact_quote),
                source_sha256=sha256_text(rule.exact_quote),
                verification="snapshot",
                captured_at=CAPTURED_AT,
                checked_at=CAPTURED_AT,
                bill=rule.bill,
                chapter=rule.chapter,
                notes=(
                    f"Verbatim passage captured {CAPTURED_AT.isoformat()} from "
                    f"{rule.url}. Not real-time. Awaiting first page capture to "
                    "establish a comparable page hash."
                ),
            )
            db.add(row)
            continue
        if row.quote_sha256 is None:
            row.quote_sha256 = sha256_text(rule.exact_quote)
        if row.quote_exact is None:
            row.quote_exact = rule.exact_quote
    db.commit()
