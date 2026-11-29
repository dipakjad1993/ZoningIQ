from __future__ import annotations

from app.law_registry import citation_for
from app.models import Jurisdiction, Parcel
from app.provenance import make_citation
from app.schemas import AnalysisRequest, Citation, StrResult, StrRule

GUIDELINES = (
    "https://planning.lacity.gov/odocument/"
    "9930e549-5f65-45d8-a0e1-986d7ea7c75a/Home_Sharing_Administrative_Guidelines_2026.pdf"
)
OVERVIEW = "https://planning.lacity.gov/node/133665"
REQUIREMENTS = "https://planning.lacity.gov/node/133666"
FAQ = "https://planning.lacity.gov/node/134625"
CHECKED_AT = "2026-11-29T00:00:00+00:00"

LA_RULES: tuple[tuple[str, str, str, str], ...] = (
    (
        "Definition of short-term rental",
        "A Short-Term Rental is a Rental Unit rented in whole or in part to any person(s) "
        "for transient use of 30 consecutive days or less.",
        GUIDELINES,
        "LAMC § 12.22 A.32; Home-Sharing Administrative Guidelines (rev. 2026-09-28)",
    ),
    (
        "Primary residence required",
        "Primary Residence - The sole residence where the Host lives for more than six "
        "months of the calendar year and from which the Host conducts Home-Sharing.",
        GUIDELINES,
        "LAMC § 12.22 A.32; Home-Sharing Administrative Guidelines (rev. 2026-09-28)",
    ),
    (
        "One registration per home",
        "Each Primary Residence may be associated with only one Home-Sharing Registration.",
        GUIDELINES,
        "LAMC § 12.22 A.32(c)(2)",
    ),
    (
        "Regular registration day cap",
        "Regular Home-Sharing Registration - Allows Hosts to Home-Share their Primary "
        "Residence for up to 120 days in a calendar year.",
        GUIDELINES,
        "LAMC § 12.22 A.32(d)(3)",
    ),
    (
        "Extended registration eligibility",
        "Extended Home-Sharing allows hosts to Home-Share all or a portion of their "
        "primary residence for more than 120 days in the calendar year after their "
        "residence has been registered for Regular Home-Sharing for at least six months, "
        "or after they have hosted for at least 60 days.",
        REQUIREMENTS,
        "LAMC § 12.22 A.32(h)(1)",
    ),
    (
        "Restricted housing ineligible",
        "Dwelling units subject to the Rent Stabilization Ordinance, an affordability "
        "covenant, or low-income restrictions are not eligible for Home-Sharing.",
        REQUIREMENTS,
        "LAMC § 12.22 A.32(c)(2)",
    ),
    (
        "ADU used for home-sharing",
        "An accessory dwelling unit with a complete building permit application "
        "submitted on or after January 1, 2017 cannot be used for Home-Sharing unless "
        "it is the host's Primary Residence.",
        GUIDELINES,
        "LAMC § 12.22 A.32(d)(4)",
    ),
    (
        "Registration displayed",
        "The City-issued registration number must be displayed on all Home-Sharing "
        "advertisements and listings.",
        OVERVIEW,
        "LAMC § 12.22 A.32",
    ),
    (
        "Long-term rentals",
        "Rentals for longer than 30 consecutive days are considered long-term rentals "
        "and are not subject to the Home-Sharing Ordinance.",
        FAQ,
        "LAMC § 12.22 A.32",
    ),
)


def _citation(requirement: str, detail: str, url: str) -> Citation:
    return make_citation(
        label=f"LA home-sharing: {requirement}",
        section=detail,
        source_url=url,
        effective_date="2026-09-28",
        verification="snapshot",
        role="ordinance",
        quote=detail,
        quote_exact=detail,
        captured_at=CHECKED_AT,
        checked_at=CHECKED_AT,
        freshness_note="Captured from Los Angeles City Planning; not real-time. Re-check HARP and LADBS before relying.",
    )


def build(
    request: AnalysisRequest,
    jurisdiction: Jurisdiction | None,
    parcel: Parcel | None,
    db=None,
    as_of: str | None = None,
) -> StrResult:
    result = StrResult()
    name = (jurisdiction.name if jurisdiction else "").strip().lower()
    if name != "los angeles":
        result.note = (
            "No authoritative short-term-rental rule module is loaded for this "
            "jurisdiction. The use matrix entry is indicative only; confirm with the city."
        )
        return result
    result.jurisdiction = jurisdiction.name if jurisdiction else "Los Angeles"
    result.status = "conditional"
    result.note = (
        "Los Angeles permits home-sharing only as a conditional use of a host's primary "
        "residence with a city registration. Renting a newly built ADU on Airbnb is "
        "generally not permitted unless that ADU is the host's primary residence."
    )
    for requirement, detail, url, section in LA_RULES:
        result.rules.append(
            StrRule(
                requirement=requirement,
                detail=detail,
                source_url=url,
                verification="snapshot",
                effective_date="2026-09-28",
            )
        )
        result.citations.append(_citation(requirement, section, url))
    state_citation = citation_for(db, "ministerial")
    result.citations.append(state_citation)
    return result


def assess_claim(result: StrResult, text: str) -> tuple[str, str] | None:
    lower = text.lower()
    mentions_str = any(
        phrase in lower
        for phrase in (
            "airbnb",
            "short-term",
            "short term",
            "str ",
            "vrbo",
            "rent it",
            "rental income",
            "rent out",
        )
    )
    if not mentions_str:
        return None
    if result.status == "unknown":
        return (
            "Cannot verify",
            "No authoritative short-term-rental rule module is loaded for this jurisdiction.",
        )
    adu_claim = any(phrase in lower for phrase in ("adu", "accessory dwelling", "jadu"))
    if adu_claim:
        rule = next((item for item in result.rules if item.requirement == "ADU used for home-sharing"), None)
        return (
            "Contradicted as stated",
            (
                "LA home-sharing is limited to a host's primary residence. "
                + (rule.detail if rule else "")
                + " Verify the host's primary residence and registration before counting rental income."
            ),
        )
    return (
        "Supported with conditions",
        (
            "Home-sharing is conditional in Los Angeles: primary residence, one "
            "registration, 120-day regular cap, no rent-restricted units, registration "
            "number on listings, and transient occupancy tax."
        ),
    )
