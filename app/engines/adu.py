from __future__ import annotations

from sqlalchemy.orm import Session

from app.engines.utils import as_float, citation_from_row, normalize_use
from app.models import AduRule, Jurisdiction, Parcel, ZoneDistrict
from app.providers.base import citation
from app.schemas import AduCheck, AduResult, AnalysisRequest

LEGI = "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml"

STATE_RULES = {
    "detached_max_sf": citation(
        "CA Gov. Code § 66314(d)(5) - detached ADU maximum",
        "Gov. Code § 66314(d)(5)",
        f"{LEGI}?lawCode=GOV&sectionNum=66314",
        "2026-01-01",
        "verified",
        "The total floor area for a detached accessory dwelling unit shall not exceed 1,200 square feet.",
    ),
    "local_min_sf": citation(
        "CA Gov. Code § 66321(b)(2) - local minimum size floor",
        "Gov. Code § 66321(b)(2)",
        f"{LEGI}?lawCode=GOV&sectionNum=66321",
        "2026-01-01",
        "verified",
        "A local agency shall not establish a maximum below 850 sf, or 1,000 sf for more than one bedroom.",
    ),
    "attached_max_pct": citation(
        "CA Gov. Code § 66314(d)(4) - attached ADU maximum",
        "Gov. Code § 66314(d)(4)",
        f"{LEGI}?lawCode=GOV&sectionNum=66314",
        "2026-01-01",
        "verified",
        "If there is an existing primary dwelling, the total floor area of an attached ADU shall not exceed 50 percent of the existing primary dwelling.",
    ),
    "setback_ft": citation(
        "CA Gov. Code § 66314(d)(7) - side/rear setback cap",
        "Gov. Code § 66314(d)(7)",
        f"{LEGI}?lawCode=GOV&sectionNum=66314",
        "2026-01-01",
        "verified",
        "A setback of no more than four feet from the side and rear lot lines shall be required for a new detached ADU; no setback for conversions in place.",
    ),
    "height": citation(
        "CA Gov. Code § 66321(b)(4) - height floors",
        "Gov. Code § 66321(b)(4)",
        f"{LEGI}?lawCode=GOV&sectionNum=66321",
        "2026-01-01",
        "verified",
        "At least 16 ft detached; 18 ft near a major transit stop or on multifamily; up to 25 ft attached (or lower local primary-dwelling limit).",
    ),
    "ministerial": citation(
        "CA Gov. Code § 66323 - ministerial approval paths",
        "Gov. Code § 66323",
        f"{LEGI}?lawCode=GOV&sectionNum=66323",
        "2026-01-01",
        "verified",
        "Ministerial approval required for qualifying conversions, one new detached ADU with four-foot setbacks, and multifamily ADUs.",
    ),
    "owner_occupancy": citation(
        "CA Gov. Code § 66315 - no owner-occupancy requirement",
        "Gov. Code § 66315",
        f"{LEGI}?lawCode=GOV&sectionNum=66315",
        "2024-03-25",
        "verified",
        "No additional standards, including an owner-occupant requirement, except that a 30-day minimum rental term may be required.",
    ),
    "nonconforming": citation(
        "CA Gov. Code § 66323(c) - nonconforming conditions",
        "Gov. Code § 66323(c)",
        f"{LEGI}?lawCode=GOV&sectionNum=66323",
        "2026-01-01",
        "verified",
        "A local agency shall not require correction of nonconforming zoning conditions as a condition of ministerial ADU approval.",
    ),
    "sprinklers": citation(
        "CA Gov. Code § 66314(d)(12), § 66323(d) - fire sprinklers",
        "Gov. Code § 66314(d)(12)",
        f"{LEGI}?lawCode=GOV&sectionNum=66314",
        "2026-01-01",
        "verified",
        "Fire sprinklers shall not be required in an ADU if they are not required for the primary residence.",
    ),
    "parking": citation(
        "CA Gov. Code § 66314(d)(10) - parking limits",
        "Gov. Code § 66314(d)(10)",
        f"{LEGI}?lawCode=GOV&sectionNum=66314",
        "2026-01-01",
        "verified",
        "Parking shall not exceed one space per ADU or per bedroom, whichever is less; tandem and setback parking must be allowed.",
    ),
}

KILLERS = [
    ("Local owner-occupancy or 'live here' condition", "owner_occupancy"),
    ("Minimum lot size requirement", "detached_max_sf"),
    ("Side/rear setback demanded above 4 feet for a new detached ADU", "setback_ft"),
    ("Attached ADU larger than 50% of the primary dwelling", "attached_max_pct"),
    ("Detached ADU larger than 1,200 sf without local authority", "detached_max_sf"),
    ("Local cap below 850 sf (1,000 sf for 2+ bedrooms)", "local_min_sf"),
    ("Fire sprinklers required when the primary has none", "sprinklers"),
    ("Requirement to cure nonconforming conditions before ministerial approval", "nonconforming"),
    ("Requiring more than one parking space or banning tandem/setback parking", "parking"),
]


def build(
    db: Session,
    request: AnalysisRequest,
    jurisdiction: Jurisdiction | None,
    zone: ZoneDistrict | None,
    parcel: Parcel | None,
) -> AduResult:
    result = AduResult()
    use = normalize_use(request.intended_use)
    scope = request.proposed_scope

    local_rules: list[AduRule] = []
    if jurisdiction:
        local_rules = (
            db.query(AduRule)
            .filter(
                AduRule.jurisdiction_id == jurisdiction.id,
                AduRule.state_override == 0,
            )
            .all()
        )
        for rule in local_rules:
            result.citations.append(citation_from_row(rule, "Local ADU amendment"))

    def add(rule: str, requirement: str, observed: str, passed: bool, cit, detail=None):
        result.checks.append(
            AduCheck(
                rule=rule,
                requirement=requirement,
                observed=observed,
                passed=passed,
                detail=detail,
                citation=cit,
            )
        )
        result.citations.append(cit)

    if use not in {"accessory_dwelling_unit", "junior_accessory_dwelling_unit", "adu"}:
        add(
            "Applicability",
            "ADU analysis applies to ADU/JADU intents",
            request.intended_use,
            False,
            STATE_RULES["ministerial"],
            "Run an ADU or JADU intent to activate the full state-law checklist.",
        )
        result.eligible = None
        result.application_killers = [item[0] for item in KILLERS]
        return result

    proposed_sf = as_float(scope.proposed_sf) if scope else None
    primary_sf = (
        as_float(scope.existing_primary_sf) if scope else None
    ) or (as_float(parcel.existing_primary_sf) if parcel else None)
    structure = scope.proposed_structure if scope else "detached_adu"

    if structure in {"detached_adu", "accessory_structure"}:
        cap = 1200.0
        local = next((r for r in local_rules if r.rule_key == "detached_max_sf"), None)
        if local and isinstance(local.value_json.get("max_sf"), (int, float)):
            cap = float(local.value_json["max_sf"])
        observed = f"{proposed_sf:g} sf" if proposed_sf else "not supplied"
        add(
            "Detached ADU size",
            f"≤ {cap:g} sf (state law ceiling 1,200 sf)",
            observed,
            proposed_sf is not None and proposed_sf <= cap,
            local and citation_from_row(local, "Local detached ADU cap") or STATE_RULES["detached_max_sf"],
            "Local ordinances may set 850 sf (1,000 sf for 2+ bedrooms) as a local maximum, but not lower.",
        )
    elif structure == "attached_adu":
        limit = primary_sf * 0.5 if primary_sf else None
        observed = (
            f"{proposed_sf:g} sf vs primary {primary_sf:g} sf"
            if proposed_sf and primary_sf
            else "primary dwelling area not supplied"
        )
        add(
            "Attached ADU size",
            f"≤ 50% of primary ({limit:g} sf)" if limit else "≤ 50% of primary (primary unknown)",
            observed,
            bool(proposed_sf and limit and proposed_sf <= limit),
            STATE_RULES["attached_max_pct"],
        )
    else:
        add(
            "Structure type",
            "Detached or attached ADU",
            structure,
            False,
            STATE_RULES["ministerial"],
            "Select a detached or attached ADU scope for a size test.",
        )

    side = as_float(scope.side_setback_ft) if scope else None
    rear = as_float(scope.rear_setback_ft) if scope else None
    worst = max([v for v in (side, rear) if v is not None], default=None)
    add(
        "Side/rear setback",
        "≤ 4 ft for new detached ADU; 0 ft for conversions in place",
        f"side {side:g} ft, rear {rear:g} ft" if side is not None and rear is not None else "not supplied",
        worst is not None and worst <= 4.0,
        STATE_RULES["setback_ft"],
    )

    transit = as_float(parcel.transit_distance_miles) if parcel else None
    near_transit = transit is not None and transit <= 0.5
    height_floor = 18.0 if near_transit else 16.0
    proposed_height = as_float(scope.height_ft) if scope else None
    district_height = zone.max_height_ft if zone else None
    add(
        "Height",
        f"local ordinance must allow at least {height_floor:g} ft detached"
        + (" (major transit stop within 0.5 mi)" if near_transit else ""),
        (
            f"district limit {district_height:g} ft; proposed {proposed_height:g} ft"
            if district_height is not None and proposed_height is not None
            else "district or proposed height not supplied"
        ),
        district_height is not None and district_height >= height_floor,
        STATE_RULES["height"],
        "This tests the local ceiling against the statutory floor; a shorter proposal is still lawful.",
    )

    add(
        "Ministerial pathway",
        "Qualifying ADUs must be approved ministerially",
        "conversion / new detached / multifamily",
        True,
        STATE_RULES["ministerial"],
    )
    add(
        "Owner occupancy",
        "No owner-occupancy requirement may be imposed",
        "state law prohibits",
        True,
        STATE_RULES["owner_occupancy"],
    )

    if jurisdiction and jurisdiction.verification == "illustrative":
        result.pathway = "Illustrative local overlay - verify with the city before relying"
    else:
        result.pathway = "State-law floor applied; local ordinance must be verified"

    hard_fails = [c for c in result.checks if not c.passed and c.rule != "Applicability"]
    result.eligible = False if hard_fails else None if not (proposed_sf or side or rear) else True
    result.application_killers = [item[0] for item in KILLERS]
    return result
