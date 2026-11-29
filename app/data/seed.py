from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.law_registry import LAW_RULES, seed_law_freshness
from app.models import (
    AduRule,
    Jurisdiction,
    OrdinanceChange,
    Parcel,
    PermitRecord,
    PrecedentCase,
    UseRule,
    ZoneDistrict,
)
from app.provenance import sha256_text

HCD_FACT_SHEET = "https://www.hcd.ca.gov/sites/default/files/docs/planning-and-community/adu.pdf"
CA_ADU_CHAPTER = (
    "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=GOV&sectionNum=66314"
)
CAPTURED = datetime(2026, 11, 29, tzinfo=UTC)
EFFECTIVE = date(2026, 1, 1)

ZONE_SPECS: dict[str, dict[str, Any]] = {
    "R1": {
        "name": "Single-Family Residential",
        "category": "residential",
        "description": (
            "Illustrative low-density residential district for the seeded demo city. "
            "These numeric standards are NOT adopted code and must be replaced by a "
            "real jurisdiction adapter before any decision is made."
        ),
        "max_far": 0.45,
        "max_height_ft": 30.0,
        "max_lot_coverage_pct": 40.0,
        "front_setback_ft": 20.0,
        "side_setback_ft": 5.0,
        "rear_setback_ft": 15.0,
        "permitted_uses": ["single_family_dwelling", "accessory_dwelling_unit", "home_office"],
        "conditional_uses": ["duplex", "short_term_rental"],
        "prohibited_uses": ["triplex", "commercial", "industrial"],
        "code_section": "(illustrative local standard - not adopted code)",
    },
    "R2": {
        "name": "Multifamily Residential",
        "category": "residential_multifamily",
        "description": (
            "Illustrative multifamily district. Missing-middle and transit-oriented "
            "reforms may supersede these values; verify current adopted code."
        ),
        "max_far": 1.5,
        "max_height_ft": 45.0,
        "max_lot_coverage_pct": 50.0,
        "front_setback_ft": 15.0,
        "side_setback_ft": 5.0,
        "rear_setback_ft": 10.0,
        "permitted_uses": ["duplex", "triplex", "multifamily", "accessory_dwelling_unit"],
        "conditional_uses": ["short_term_rental", "home_office"],
        "prohibited_uses": ["industrial", "commercial"],
        "code_section": "(illustrative local standard - not adopted code)",
    },
}

CITIES: list[dict[str, Any]] = [
    {
        "name": "Los Angeles",
        "slug": "california-los-angeles",
        "aliases": ["los angeles", "la", "city of los angeles"],
        "same_as_url": "https://www.lacity.org/",
        "parcel_address": "200 N Spring St, Los Angeles, CA 90012",
        "apn": "DEMO-LA-001",
        "zone": "R1",
        "coords": (34.0522, -118.2437),
        "overlays": {"historic": 1, "coastal": 0, "floodplain": 0, "wildfire": 1},
    },
    {
        "name": "San Francisco",
        "slug": "california-san-francisco",
        "aliases": ["san francisco", "sf", "city and county of san francisco"],
        "same_as_url": "https://www.sf.gov/",
        "parcel_address": "1 Dr Carlton B Goodlett Pl, San Francisco, CA 94102",
        "apn": "DEMO-SF-001",
        "zone": "R2",
        "coords": (37.7793, -122.4193),
        "overlays": {"historic": 1, "coastal": 1, "floodplain": 0, "wildfire": 0},
    },
    {
        "name": "Oakland",
        "slug": "california-oakland",
        "aliases": ["oakland", "city of oakland"],
        "same_as_url": "https://www.oaklandca.gov/",
        "parcel_address": "1 Frank H Ogawa Plz, Oakland, CA 94612",
        "apn": "DEMO-OAK-001",
        "zone": "R1",
        "coords": (37.8044, -122.2712),
        "overlays": {"historic": 0, "coastal": 1, "floodplain": 1, "wildfire": 1},
    },
]

USES = ["accessory_dwelling_unit", "duplex", "triplex", "short_term_rental", "home_office", "addition"]
OUTCOMES = [
    "approved",
    "approved",
    "approved with conditions",
    "denied",
    "approved",
    "approved with conditions",
    "denied",
    "approved",
]
FACTORS = [
    "single-family lot, 5,200 sf, alley access",
    "corner lot, two street frontages",
    "within 0.5 mile of a major transit stop",
    "converted existing garage, no expansion",
    "historic district overlay",
    "nonconforming rear structure",
]


def _polygon(lat: float, lon: float, side: float = 0.0004) -> dict:
    return {
        "type": "Polygon",
        "coordinates": [
            [
                [lon - side, lat - side],
                [lon + side, lat - side],
                [lon + side, lat + side],
                [lon - side, lat + side],
                [lon - side, lat - side],
            ]
        ],
    }


def _real_bills() -> list[dict[str, Any]]:
    ab956 = LAW_RULES["ab956"]
    sb1117 = LAW_RULES["sb1117"]
    return [
        {
            "title": ab956.caption,
            "bill_number": "AB 956",
            "chapter": "Ch. 791, Stats. 2026",
            "status": "enacted",
            "changed_on": date(2026, 9, 29),
            "effective_on": date(2027, 1, 1),
            "summary": (
                "Amends Gov. Code section 66323(a)(2) to require ministerial approval "
                "of two detached new-construction ADUs on a single-family lot, each "
                "cappable at 800 square feet. Also widens Civil Code sections 714.3 "
                "and 4751 protections to lots zoned to allow single-family use. "
                "Signed 29 September 2026; effective 1 January 2027 under Gov. Code "
                "section 9600 (not an urgency measure)."
            ),
            "affects_zones": ["*"],
            "affects_uses": ["accessory_dwelling_unit", "junior_accessory_dwelling_unit"],
            "source_url": ab956.url,
            "source_sha256": sha256_text(ab956.exact_quote),
        },
        {
            "title": sb1117.caption,
            "bill_number": "SB 1117",
            "chapter": "Ch. 809, Stats. 2026",
            "status": "enacted",
            "changed_on": date(2026, 9, 29),
            "effective_on": date(2027, 1, 1),
            "summary": (
                "Amends Gov. Code section 66311.5(c): for a lot with no more than two "
                "ADUs, an impact fee on an ADU larger than 750 square feet is "
                "calculated only on the area above 750 square feet. Applies to "
                "charter cities. Signed 29 September 2026; effective 1 January 2027."
            ),
            "affects_zones": ["*"],
            "affects_uses": ["accessory_dwelling_unit"],
            "source_url": sb1117.url,
            "source_sha256": sha256_text(sb1117.exact_quote),
        },
    ]


def seed_if_empty(db: Session) -> None:
    if db.query(Jurisdiction).count() > 0:
        seed_law_freshness(db)
        return

    for city in CITIES:
        jurisdiction = Jurisdiction(
            name=city["name"],
            slug=city["slug"],
            state="CA",
            kind="city",
            aliases=city["aliases"],
            same_as_url=city["same_as_url"],
            code_source_url=CA_ADU_CHAPTER,
            code_effective_date=EFFECTIVE,
            code_effective_date_precision="day",
            verification="illustrative",
            captured_at=CAPTURED,
            checked_at=CAPTURED,
            notes=(
                "State ADU law citations are captured snapshots with a checked_at "
                "timestamp; the local dimensional and use standards here are "
                "illustrative demonstration values and are NOT adopted code."
            ),
        )
        db.add(jurisdiction)
        db.flush()

        for code, spec in ZONE_SPECS.items():
            adjusted = dict(spec)
            if city["name"] == "San Francisco" and code == "R1":
                adjusted["max_far"] = 0.5
                adjusted["front_setback_ft"] = 18.0
            if city["name"] == "Oakland" and code == "R2":
                adjusted["max_far"] = 1.25
                adjusted["rear_setback_ft"] = 12.0
            zone = ZoneDistrict(
                jurisdiction_id=jurisdiction.id,
                code=code,
                name=adjusted["name"],
                category=adjusted["category"],
                description=adjusted["description"],
                max_far=adjusted["max_far"],
                max_height_ft=adjusted["max_height_ft"],
                max_lot_coverage_pct=adjusted["max_lot_coverage_pct"],
                front_setback_ft=adjusted["front_setback_ft"],
                side_setback_ft=adjusted["side_setback_ft"],
                rear_setback_ft=adjusted["rear_setback_ft"],
                permitted_uses=adjusted["permitted_uses"],
                conditional_uses=adjusted["conditional_uses"],
                prohibited_uses=adjusted["prohibited_uses"],
                code_section=adjusted["code_section"],
                source_url=None,
                effective_date=EFFECTIVE,
                effective_date_precision="day",
                verification="illustrative",
                captured_at=CAPTURED,
                checked_at=CAPTURED,
            )
            db.add(zone)

            for use in USES:
                status = "permitted"
                if use in adjusted["conditional_uses"]:
                    status = "conditional"
                if use in adjusted["prohibited_uses"]:
                    status = "prohibited"
                db.add(
                    UseRule(
                        jurisdiction_id=jurisdiction.id,
                        zone_code=code,
                        use_name=use,
                        status=status,
                        code_section="(illustrative use table - not adopted code)",
                        source_url=None,
                        effective_date=EFFECTIVE,
                        effective_date_precision="day",
                        verification="illustrative",
                        captured_at=CAPTURED,
                        checked_at=CAPTURED,
                        notes="Demonstration value - confirm against adopted ordinance.",
                    )
                )

        for key in ("detached_max_sf", "owner_occupancy", "no_min_lot_size", "setback_ft", "height"):
            rule = LAW_RULES[key]
            db.add(
                AduRule(
                    jurisdiction_id=jurisdiction.id,
                    rule_key=key,
                    value_json={"snapshot": True, "section": rule.section},
                    state_override=1,
                    code_section=rule.section,
                    source_url=rule.url,
                    effective_date=rule.effective_date,
                    effective_date_precision="day",
                    verification="snapshot",
                    captured_at=CAPTURED,
                    checked_at=CAPTURED,
                )
            )

        lat, lon = city["coords"]
        parcel = Parcel(
            apn=city["apn"],
            address=city["parcel_address"],
            city=city["name"],
            state="CA",
            jurisdiction_id=jurisdiction.id,
            zone_code=city["zone"],
            lot_area_sf=5200.0,
            lot_width_ft=50.0,
            lot_depth_ft=104.0,
            existing_primary_sf=1600.0,
            existing_units=1,
            transit_distance_miles=0.4,
            in_historic_district=city["overlays"]["historic"],
            in_coastal_zone=city["overlays"]["coastal"],
            in_floodplain=city["overlays"]["floodplain"],
            in_wildfire_zone=city["overlays"]["wildfire"],
            in_watershed=0,
            has_easement=0,
            airport_height_limit_ft=None,
            latitude=lat,
            longitude=lon,
            geometry=_polygon(lat, lon),
            source="Illustrative demonstration parcel at a municipal office - not a real property",
            source_url=None,
            effective_date=EFFECTIVE,
            effective_date_precision="day",
            verification="illustrative",
            captured_at=CAPTURED,
            checked_at=CAPTURED,
        )
        db.add(parcel)
        db.flush()

        for idx, (permit_type, description, status, issued, closed) in enumerate(
            [
                (
                    "Building",
                    "Original single-family dwelling",
                    "Finaled",
                    date(1962, 4, 11),
                    date(1963, 2, 1),
                ),
                ("Electrical", "Service panel upgrade", "Closed", date(2004, 8, 19), date(2004, 9, 30)),
                ("Building", "Detached garage (no record of conversion)", "Issued", date(1978, 6, 2), None),
                ("Plumbing", "Water heater replacement", "Finaled", date(2019, 3, 14), date(2019, 3, 22)),
            ],
            start=1,
        ):
            db.add(
                PermitRecord(
                    parcel_id=parcel.id,
                    permit_number=f"DEMO-{city['apn'][-3:]}-{idx:03d}",
                    permit_type=permit_type,
                    description=description,
                    status=status,
                    issued_date=issued,
                    closed_date=closed,
                    valuation=12500.0 * idx,
                    source_url=None,
                    verification="illustrative",
                    captured_at=CAPTURED,
                    checked_at=CAPTURED,
                )
            )

        for idx in range(12):
            db.add(
                PrecedentCase(
                    jurisdiction_id=jurisdiction.id,
                    case_number=f"DEMO-{city['apn'][-3:]}-V{idx + 1:02d}",
                    case_type="variance" if idx % 3 else "entitlement",
                    requested_use="accessory_dwelling_unit",
                    outcome=OUTCOMES[idx % len(OUTCOMES)],
                    decision_year=2020 + (idx % 6),
                    key_factors={
                        "zone": city["zone"],
                        "intended_use": "accessory_dwelling_unit",
                        "context": FACTORS[idx % len(FACTORS)],
                    },
                    summary=(
                        f"Illustrative precedent #{idx + 1}: {OUTCOMES[idx % len(OUTCOMES)]} "
                        f"for an ADU on a {FACTORS[idx % len(FACTORS)]}. Not a real case."
                    ),
                    source_url=None,
                    verification="illustrative",
                    captured_at=CAPTURED,
                    checked_at=CAPTURED,
                )
            )

        for bill in _real_bills():
            db.add(
                OrdinanceChange(
                    jurisdiction_id=jurisdiction.id,
                    title=bill["title"],
                    bill_number=bill["bill_number"],
                    chapter=bill["chapter"],
                    status=bill["status"],
                    changed_on=bill["changed_on"],
                    effective_on=bill["effective_on"],
                    effective_on_precision="day",
                    summary=bill["summary"],
                    affects_zones=bill["affects_zones"],
                    affects_uses=bill["affects_uses"],
                    source_url=bill["source_url"],
                    source_sha256=bill["source_sha256"],
                    verification="snapshot",
                    captured_at=CAPTURED,
                    checked_at=CAPTURED,
                )
            )

    db.commit()
    seed_law_freshness(db)
