from __future__ import annotations

from app.db import SessionLocal
from app.engines import adu, geometry
from app.models import Jurisdiction, Parcel, ZoneDistrict
from app.schemas import AnalysisRequest, ScopeInput


def _context():
    db = SessionLocal()
    jurisdiction = db.query(Jurisdiction).filter(Jurisdiction.name == "Los Angeles").first()
    zone = (
        db.query(ZoneDistrict)
        .filter(ZoneDistrict.jurisdiction_id == jurisdiction.id, ZoneDistrict.code == "R1")
        .first()
    )
    parcel = db.query(Parcel).filter(Parcel.apn == "DEMO-LA-001").first()
    return db, jurisdiction, zone, parcel


def _request(**scope) -> AnalysisRequest:
    scope.setdefault("proposed_structure", "detached_adu")
    return AnalysisRequest(
        city="Los Angeles",
        state="CA",
        apn="DEMO-LA-001",
        intended_use=scope.pop("intended_use", "ADU"),
        as_of=scope.pop("as_of", "2026-11-29"),
        proposed_scope=ScopeInput(**scope),
    )


def test_jadu_500_sf_ceiling():
    db, j, z, p = _context()
    result = adu.build(
        db,
        _request(intended_use="JADU", proposed_sf=600, side_setback_ft=0, rear_setback_ft=0, height_ft=16),
        j,
        z,
        p,
    )
    check = next(c for c in result.checks if c.rule == "JADU size")
    assert not check.passed
    assert "66313" in check.citation.section
    assert "500" in check.requirement
    db.close()


def test_in_place_conversion_zero_setback():
    db, j, z, p = _context()
    result = adu.build(
        db,
        _request(
            proposed_sf=600, side_setback_ft=0, rear_setback_ft=0, height_ft=16, conversion_in_place=True
        ),
        j,
        z,
        p,
    )
    check = next(c for c in result.checks if c.rule == "Side/rear setback")
    assert check.passed
    assert "0 ft" in check.requirement
    db.close()


def test_attached_adu_uses_attached_height_floor():
    db, j, z, p = _context()
    result = adu.build(
        db,
        _request(
            intended_use="ADU",
            proposed_structure="attached_adu",
            proposed_sf=600,
            existing_primary_sf=1600,
            side_setback_ft=4,
            rear_setback_ft=4,
            height_ft=20,
        ),
        j,
        z,
        p,
    )
    check = next(c for c in result.checks if c.rule == "Height")
    assert "25 ft" in check.requirement
    db.close()


def test_multifamily_zone_uses_18_ft_height_floor():
    db, j, _, p = _context()
    zone = (
        db.query(ZoneDistrict).filter(ZoneDistrict.jurisdiction_id == j.id, ZoneDistrict.code == "R2").first()
    )
    result = adu.build(
        db,
        _request(proposed_sf=800, side_setback_ft=4, rear_setback_ft=4, height_ft=18),
        j,
        zone,
        p,
    )
    check = next(c for c in result.checks if c.rule == "Height")
    assert "18 ft" in check.requirement
    db.close()


def test_no_minimum_lot_size_check_cites_66314_b1():
    db, j, z, p = _context()
    result = adu.build(
        db,
        _request(proposed_sf=800, side_setback_ft=4, rear_setback_ft=4, height_ft=16),
        j,
        z,
        p,
    )
    check = next(c for c in result.checks if c.rule == "Minimum lot size")
    assert "66314(b)(1)" in check.citation.section
    db.close()


def test_ab956_two_detached_adus_active_in_2027():
    db, j, z, p = _context()
    result = adu.build(
        db,
        _request(
            as_of="2027-06-01",
            proposed_sf=900,
            num_detached_adus=2,
            side_setback_ft=4,
            rear_setback_ft=4,
            height_ft=16,
        ),
        j,
        z,
        p,
    )
    check = next(c for c in result.checks if c.rule == "AB 956 by-right count")
    assert check.passed
    assert "800" in check.requirement
    assert "local ordinance" in check.requirement
    db.close()


def test_ab956_not_active_before_2027():
    db, j, z, p = _context()
    result = adu.build(
        db,
        _request(
            as_of="2026-11-29",
            proposed_sf=900,
            num_detached_adus=2,
            side_setback_ft=4,
            rear_setback_ft=4,
            height_ft=16,
        ),
        j,
        z,
        p,
    )
    assert not any(c.rule == "AB 956 by-right count" for c in result.checks)
    db.close()


def test_killers_are_scoped_not_universal():
    db, j, z, p = _context()
    result = adu.build(
        db,
        _request(proposed_sf=900, side_setback_ft=4, rear_setback_ft=4, height_ft=16),
        j,
        z,
        p,
    )
    assessments = {item["assessment"] for item in result.application_killers}
    assert assessments == {"verify_with_city"}
    db.close()


def test_geometry_prohibited_use_reaches_does_not_fit():
    db, j, z, p = _context()
    result = geometry.evaluate(
        _request(
            lot_area_sf=10000,
            lot_width_ft=100,
            lot_depth_ft=100,
            proposed_sf=2000,
            height_ft=20,
            front_setback_ft=20,
            side_setback_ft=5,
            rear_setback_ft=15,
        ),
        z,
        p,
        use_status="prohibited",
        db=db,
    )
    assert result.overall == "does_not_fit"


def test_geometry_explicit_total_area_drives_far():
    db, j, z, p = _context()
    result = geometry.evaluate(
        _request(
            lot_area_sf=10000,
            lot_width_ft=100,
            lot_depth_ft=100,
            total_floor_area_sf=9000,
            footprint_sf=3000,
            stories=3,
            height_ft=30,
            front_setback_ft=20,
            side_setback_ft=5,
            rear_setback_ft=15,
        ),
        z,
        p,
        db=db,
    )
    far = next(c for c in result.checks if c.dimension.startswith("Floor-area"))
    assert far.proposed == "9000 sf"
    assert result.buildable_envelope["max_floor_area_sf"] == 4500.0
    assert result.buildable_envelope["area_basis"].startswith("explicit")


def test_scope_zero_is_not_replaced_by_parcel_value():
    db, j, z, p = _context()
    result = geometry.evaluate(
        _request(lot_area_sf=0, proposed_sf=100, stories=1, height_ft=10),
        z,
        p,
        db=db,
    )
    assert result.buildable_envelope["lot_area_sf"] == 0
