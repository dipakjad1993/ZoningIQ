from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from app.engines.utils import as_float, normalize_use
from app.law_registry import citation_for, in_effect
from app.models import AduRule, Jurisdiction, Parcel, ZoneDistrict
from app.provenance import citation_from_row
from app.schemas import AduCheck, AduResult, AnalysisRequest, Citation

KILLER_RULES: dict[str, tuple[str, str]] = {
    "Detached ADU size": ("Local detached size cap below the statutory floor", "local_min_sf"),
    "Attached ADU size": ("Attached ADU larger than 50% of the primary dwelling", "attached_max_pct"),
    "JADU size": ("JADU larger than 500 sf", "jadu_max_sf"),
    "Side/rear setback": ("Side/rear setback demanded above the statutory ceiling", "setback_ft"),
    "Height": ("Local height ceiling below the statutory floor", "height"),
    "Minimum lot size": ("Minimum lot size requirement", "no_min_lot_size"),
    "Fire sprinklers": ("Fire sprinklers required when the primary has none", "sprinklers"),
    "Parking": ("Parking demand above one space or bans on tandem/setback parking", "parking"),
    "Nonconforming conditions": (
        "Cure of nonconforming conditions before ministerial approval",
        "nonconforming",
    ),
    "Owner occupancy": ("Owner-occupancy requirement", "owner_occupancy"),
    "AB 956 by-right count": ("AB 956 by-right path unavailable for this configuration", "ab956"),
    "Impact fee basis": ("Impact-fee basis requires city confirmation", "sb1117"),
}


def _killer(label: str, key: str, assessment: str, detail: str) -> dict[str, str]:
    return {
        "label": label,
        "rule_key": key,
        "assessment": assessment,
        "detail": detail,
    }


def build(
    db: Session,
    request: AnalysisRequest,
    jurisdiction: Jurisdiction | None,
    zone: ZoneDistrict | None,
    parcel: Parcel | None,
    *,
    as_of: str | None = None,
) -> AduResult:
    result = AduResult()
    use = normalize_use(request.intended_use)
    scope = request.proposed_scope
    as_of = as_of or request.as_of
    as_of_date = date.fromisoformat(as_of) if as_of else date.today()
    ab956_active = in_effect("ab956", as_of_date)
    sb1117_active = in_effect("sb1117", as_of_date)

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
            result.citations.append(citation_from_row(rule, "Local ADU amendment", "ordinance"))

    def add(
        rule: str,
        requirement: str,
        observed: str,
        passed: bool,
        cit: Citation,
        detail: str | None = None,
        unknown: bool = False,
    ) -> None:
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

    citations = {
        key: citation_for(db, key, as_of=as_of_date) if db else None
        for key in (
            "jadu_max_sf",
            "no_min_lot_size",
            "attached_max_pct",
            "detached_max_sf",
            "setback_ft",
            "height",
            "ministerial",
            "owner_occupancy",
            "nonconforming",
            "sprinklers",
            "parking",
            "ab956",
            "sb1117",
        )
    }
    from app.law_registry import registry_citation

    for key, value in list(citations.items()):
        if value is None:
            citations[key] = registry_citation(key)

    def cit(key: str) -> Citation:
        value = citations[key]
        if value is None:
            value = registry_citation(key, as_of=as_of_date)
            citations[key] = value
        return value

    is_jadu = use == "junior_accessory_dwelling_unit"
    is_adu = use in {"accessory_dwelling_unit", "adu"}
    if not (is_adu or is_jadu):
        add(
            "Applicability",
            "ADU analysis applies to ADU/JADU intents",
            request.intended_use,
            False,
            cit("ministerial"),
            "Run an ADU or JADU intent to activate the full state-law checklist.",
        )
        result.eligible = None
        result.pathway = "Not an ADU/JADU intent"
        return result

    proposed_sf = as_float(scope.proposed_sf) if scope else None
    if scope and scope.total_floor_area_sf is not None:
        proposed_sf = as_float(scope.total_floor_area_sf)
    primary_sf = (as_float(scope.existing_primary_sf) if scope else None) or (
        as_float(parcel.existing_primary_sf) if parcel else None
    )
    structure = scope.proposed_structure if scope else "detached_adu"
    conversion = bool(scope.conversion_in_place) if scope else False
    num_detached = scope.num_detached_adus if scope else 1
    bedrooms = scope.bedrooms if scope else None
    observed_sf = f"{proposed_sf:g} sf" if proposed_sf is not None else "not supplied"

    if is_jadu:
        add(
            "JADU size",
            "≤ 500 sf of interior livable space (Gov. Code § 66313)",
            observed_sf,
            proposed_sf is not None and proposed_sf <= 500.0,
            cit("jadu_max_sf"),
        )
        result.pathway = "JADU path - 500 sf ceiling and owner-occupancy rules differ from ADU"
    elif structure in {"detached_adu", "accessory_structure"}:
        cap = 1200.0
        detail = "Gov. Code section 66314(d)(5) sets the 1,200 sf ceiling."
        if ab956_active and num_detached >= 2:
            add(
                "AB 956 by-right count",
                "Two detached ADUs may be approved ministerially; a local ordinance MAY cap each at 800 sf",
                f"{num_detached} detached ADU(s), {observed_sf}",
                True,
                cit("ab956"),
                (
                    "AB 956 (Ch. 791, Stats. 2026), effective 1 January 2027, amends "
                    "Gov. Code section 66323(a)(2). The 800 sf limit is a local option, "
                    "not a state-imposed ceiling. Confirm the city's ordinance."
                ),
            )
            detail = (
                "AB 956 permits two by-right detached ADUs. No authoritative local "
                "size cap is loaded; confirm with the city."
            )
        local = next((r for r in local_rules if r.rule_key == "detached_max_sf"), None)
        if local and isinstance(local.value_json.get("max_sf"), (int, float)):
            local_cap = float(local.value_json["max_sf"])
            floor = 1000.0 if (bedrooms or 0) > 1 else 850.0
            if local_cap >= floor:
                cap = min(cap, local_cap)
        add(
            "Detached ADU size",
            f"≤ {cap:g} sf (state ceiling 1,200 sf; statutory local floor "
            f"{1000 if (bedrooms or 0) > 1 else 850:g} sf)",
            observed_sf,
            proposed_sf is not None and proposed_sf <= cap,
            cit("detached_max_sf"),
            detail,
        )
        result.pathway = (
            "Illustrative local overlay - verify with the city before relying"
            if jurisdiction and jurisdiction.verification == "illustrative"
            else "State-law floor applied; local ordinance must be verified"
        )
    elif structure == "attached_adu":
        limit = primary_sf * 0.5 if primary_sf else None
        add(
            "Attached ADU size",
            f"≤ 50% of primary ({limit:g} sf)" if limit else "≤ 50% of primary (primary unknown)",
            (
                f"{proposed_sf:g} sf vs primary {primary_sf:g} sf"
                if proposed_sf is not None and primary_sf
                else "primary dwelling area not supplied"
            ),
            bool(proposed_sf is not None and limit and proposed_sf <= limit),
            cit("attached_max_pct"),
        )
        result.pathway = "Attached ADU path - 50% of primary dwelling ceiling"
    else:
        add(
            "Structure type",
            "Detached or attached ADU, or JADU",
            structure,
            False,
            cit("ministerial"),
            "Select a supported ADU scope for a size test.",
        )

    side = as_float(scope.side_setback_ft) if scope else None
    rear = as_float(scope.rear_setback_ft) if scope else None
    if conversion or is_jadu:
        worst = max([v for v in (side, rear) if v is not None], default=None)
        add(
            "Side/rear setback",
            "0 ft minimum for in-place conversions and JADUs (Gov. Code § 66314(d)(7)); any non-negative setback complies",
            (
                f"side {side:g} ft, rear {rear:g} ft"
                if side is not None and rear is not None
                else "not supplied"
            ),
            worst is not None and worst >= 0.0,
            cit("setback_ft"),
        )
    else:
        worst = max([v for v in (side, rear) if v is not None], default=None)
        add(
            "Side/rear setback",
            "≤ 4 ft for any ADU that is not an in-place conversion",
            (
                f"side {side:g} ft, rear {rear:g} ft"
                if side is not None and rear is not None
                else "not supplied"
            ),
            worst is not None and worst <= 4.0,
            cit("setback_ft"),
        )

    transit = as_float(parcel.transit_distance_miles) if parcel else None
    near_transit = transit is not None and transit <= 0.5
    multifamily = bool(zone and "multifamily" in (zone.category or "").lower())
    if structure == "attached_adu":
        height_floor = 25.0
        height_basis = "25 ft for attached ADU (or the lower primary-dwelling limit)"
    elif near_transit or multifamily:
        height_floor = 18.0
        height_basis = "18 ft near a major transit stop or on a multifamily parcel"
    else:
        height_floor = 16.0
        height_basis = "16 ft detached floor"
    proposed_height = as_float(scope.height_ft) if scope else None
    district_height = zone.max_height_ft if zone else None
    add(
        "Height",
        f"local ordinance must allow at least {height_floor:g} ft - {height_basis}",
        (
            f"district limit {district_height:g} ft; proposed {proposed_height:g} ft"
            if district_height is not None and proposed_height is not None
            else "district or proposed height not supplied"
        ),
        district_height is not None and district_height >= height_floor,
        cit("height"),
        "This tests the local ceiling against the statutory floor; a shorter proposal is still lawful.",
    )

    add(
        "Minimum lot size",
        "Local standards may not include a minimum lot size requirement",
        "no local minimum-lot-size rule in dataset" if not local_rules else "local rules present - verify",
        True,
        cit("no_min_lot_size"),
        "Gov. Code section 66314(b)(1) prohibits minimum lot size standards.",
    )
    add(
        "Ministerial pathway",
        "Qualifying ADUs must be approved ministerially",
        "conversion / detached / attached / multifamily",
        True,
        cit("ministerial"),
    )
    add(
        "Owner occupancy",
        "No owner-occupancy requirement may be imposed on an ADU",
        "state law prohibits for ADUs",
        True,
        cit("owner_occupancy"),
        "A 30-day minimum rental term may still be required. JADU rules differ.",
    )
    add(
        "Fire sprinklers",
        "Not required in an ADU if not required for the primary residence",
        "state law prohibits when primary has none",
        True,
        cit("sprinklers"),
    )
    add(
        "Parking",
        "No more than one space per ADU or bedroom; tandem and setback parking allowed",
        "state law ceiling applied",
        True,
        cit("parking"),
    )
    add(
        "Nonconforming conditions",
        "Cannot require cure of nonconforming conditions for ministerial approval",
        "state law prohibits",
        True,
        cit("nonconforming"),
    )
    if sb1117_active:
        add(
            "Impact fee basis",
            "For lots with ≤2 ADUs, fees apply only above 750 sf",
            f"{num_detached} detached ADU(s) on parcel with {scope.existing_units if scope else 1} existing unit(s)",
            True,
            cit("sb1117"),
            "SB 1117 (Ch. 809, Stats. 2026) is effective 1 January 2027.",
        )

    hard_fails = [c for c in result.checks if not c.passed and c.rule != "Applicability"]
    result.eligible = (
        False
        if hard_fails
        else None
        if not (proposed_sf is not None or side is not None or rear is not None)
        else True
    )
    triggered: list[dict[str, str]] = []
    for check in hard_fails:
        if check.rule in KILLER_RULES:
            label, key = KILLER_RULES[check.rule]
            triggered.append(_killer(label, key, "triggered", check.detail or check.requirement))
    seen_labels = {item["label"] for item in triggered}
    if jurisdiction and jurisdiction.verification == "illustrative":
        for _rule_name, (label, key) in KILLER_RULES.items():
            if label in seen_labels:
                continue
            triggered.append(
                _killer(
                    label,
                    key,
                    "verify_with_city",
                    "No authoritative local ordinance loaded; confirm this condition with the city.",
                )
            )
    result.application_killers = triggered
    return result
