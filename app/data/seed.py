from __future__ import annotations

from sqlalchemy.orm import Session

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

HCD_FACT_SHEET = "https://www.hcd.ca.gov/sites/default/files/docs/planning-and-community/adu.pdf"
CA_ADU_CHAPTER = (
    "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml"
    "?lawCode=GOV&sectionNum=66314"
)

ZONES = [
    {
        "code": "R1",
        "name": "Single-Family Residential (illustrative standard)",
        "category": "residential",
        "description": "Illustrative low-density residential district. Replace with the adopted ordinance text for the subject parcel before use.",
        "max_far": 0.45,
        "max_height_ft": 30.0,
        "max_lot_coverage_pct": 40.0,
        "front_setback_ft": 20.0,
        "side_setback_ft": 5.0,
        "rear_setback_ft": 15.0,
        "permitted_uses": ["single_family_dwelling", "accessory_dwelling_unit", "home_office"],
        "conditional_uses": ["duplex", "short_term_rental", "home_office"],
        "prohibited_uses": ["triplex", "commercial", "industrial"],
        "code_section": "(illustrative local standard)",
    },
    {
        "code": "R2",
        "name": "Multifamily Residential (illustrative standard)",
        "category": "residential",
        "description": "Illustrative multifamily district. Missing-middle reforms may supersede these values; verify current code.",
        "max_far": 1.5,
        "max_height_ft": 45.0,
        "max_lot_coverage_pct": 50.0,
        "front_setback_ft": 15.0,
        "side_setback_ft": 5.0,
        "rear_setback_ft": 10.0,
        "permitted_uses": ["duplex", "triplex", "multifamily", "accessory_dwelling_unit"],
        "conditional_uses": ["short_term_rental", "home_office"],
        "prohibited_uses": ["industrial", "commercial"],
        "code_section": "(illustrative local standard)",
    },
]

CITIES = [
    {"name": "Los Angeles", "aliases": ["los angeles", "la", "city of los angeles"], "parcel_address": "200 N Spring St, Los Angeles, CA 90012", "apn": "DEMO-LA-001", "zone": "R1"},
    {"name": "San Francisco", "aliases": ["san francisco", "sf", "city and county of san francisco"], "parcel_address": "1 Dr Carlton B Goodlett Pl, San Francisco, CA 94102", "apn": "DEMO-SF-001", "zone": "R2"},
    {"name": "Oakland", "aliases": ["oakland", "city of oakland"], "parcel_address": "1 Frank H Ogawa Plz, Oakland, CA 94612", "apn": "DEMO-OAK-001", "zone": "R1"},
]

USES = ["accessory_dwelling_unit", "duplex", "triplex", "short_term_rental", "home_office", "addition"]
OUTCOMES = ["approved", "approved", "approved with conditions", "denied", "approved", "approved with conditions", "denied", "approved"]
FACTORS = [
    "single-family lot, 5,200 sf, alley access",
    "corner lot, two street frontages",
    "within 0.5 mile of a major transit stop",
    "converted existing garage, no expansion",
    "historic district overlays",
    "nonconforming rear structure",
]


def seed_if_empty(db: Session) -> None:
    if db.query(Jurisdiction).count() > 0:
        return

    for city in CITIES:
        jurisdiction = Jurisdiction(
            name=city["name"],
            state="CA",
            kind="city",
            aliases=city["aliases"],
            code_source_url=CA_ADU_CHAPTER,
            code_effective_date="2026-01-01",
            verification="illustrative",
            notes=(
                "State ADU law citations are verified; the local dimensional and "
                "use standards in this demonstration dataset are illustrative and "
                "must be replaced with the adopted municipal code."
            ),
        )
        db.add(jurisdiction)
        db.flush()

        for spec in ZONES:
            zone = ZoneDistrict(
                jurisdiction_id=jurisdiction.id,
                code=spec["code"],
                name=spec["name"],
                category=spec["category"],
                description=spec["description"],
                max_far=spec["max_far"],
                max_height_ft=spec["max_height_ft"],
                max_lot_coverage_pct=spec["max_lot_coverage_pct"],
                front_setback_ft=spec["front_setback_ft"],
                side_setback_ft=spec["side_setback_ft"],
                rear_setback_ft=spec["rear_setback_ft"],
                permitted_uses=spec["permitted_uses"],
                conditional_uses=spec["conditional_uses"],
                prohibited_uses=spec["prohibited_uses"],
                code_section=spec["code_section"],
                source_url=None,
                effective_date="2026-01-01",
                verification="illustrative",
            )
            db.add(zone)

            for use in USES:
                status = "permitted"
                if use in spec["conditional_uses"]:
                    status = "conditional"
                if use in spec["prohibited_uses"]:
                    status = "prohibited"
                db.add(
                    UseRule(
                        jurisdiction_id=jurisdiction.id,
                        zone_code=spec["code"],
                        use_name=use,
                        status=status,
                        code_section="(illustrative use table)",
                        source_url=None,
                        effective_date="2026-01-01",
                        verification="illustrative",
                        notes="Demonstration value - confirm against adopted ordinance.",
                    )
                )

        db.add(
            AduRule(
                jurisdiction_id=jurisdiction.id,
                rule_key="detached_max_sf",
                value_json={"max_sf": 1200},
                state_override=1,
                code_section="Gov. Code § 66314(d)(5)",
                source_url=CA_ADU_CHAPTER,
                effective_date="2026-01-01",
                verification="verified",
            )
        )
        db.add(
            AduRule(
                jurisdiction_id=jurisdiction.id,
                rule_key="owner_occupancy",
                value_json={"prohibited": True},
                state_override=1,
                code_section="Gov. Code § 66315",
                source_url=HCD_FACT_SHEET,
                effective_date="2024-03-25",
                verification="verified",
            )
        )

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
            in_historic_district=0,
            source="Demonstration parcel record",
            source_url=None,
            effective_date="2026-01-01",
            verification="illustrative",
        )
        db.add(parcel)
        db.flush()

        for idx, (permit_type, description, status, issued, closed) in enumerate(
            [
                ("Building", "Original single-family dwelling", "Finaled", "1962-04-11", "1963-02-01"),
                ("Electrical", "Service panel upgrade", "Closed", "2004-08-19", "2004-09-30"),
                ("Building", "Detached garage (no record of conversion)", "Issued", "1978-06-02", None),
                ("Plumbing", "Water heater replacement", "Finaled", "2019-03-14", "2019-03-22"),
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
                        f"for an ADU on a {FACTORS[idx % len(FACTORS)]}."
                    ),
                    source_url=None,
                    verification="illustrative",
                )
            )

        db.add(
            OrdinanceChange(
                jurisdiction_id=jurisdiction.id,
                title="Illustrative missing-middle upzoning proposal",
                status="proposed",
                changed_on="2026-02-10",
                effective_on=None,
                summary=(
                    "Demonstration entry: proposal would raise FAR and allow triplexes "
                    "by right on residential lots. Replace with a verified ordinance "
                    "feed before relying on this watch item."
                ),
                affects_zones=[city["zone"], "*"],
                affects_uses=["accessory_dwelling_unit", "duplex", "triplex"],
                source_url=None,
                verification="illustrative",
            )
        )

    db.commit()
