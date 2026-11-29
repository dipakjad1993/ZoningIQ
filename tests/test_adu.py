from __future__ import annotations

from app.data.seed import seed_if_empty
from app.db import SessionLocal
from app.engines.adu import build
from app.models import Jurisdiction, Parcel, ZoneDistrict
from app.schemas import AnalysisRequest, ScopeInput


def setup():
    db = SessionLocal()
    seed_if_empty(db)
    jurisdiction = db.query(Jurisdiction).filter(Jurisdiction.name == "Los Angeles").first()
    zone = (
        db.query(ZoneDistrict)
        .filter(ZoneDistrict.jurisdiction_id == jurisdiction.id, ZoneDistrict.code == "R1")
        .first()
    )
    parcel = db.query(Parcel).filter(Parcel.apn == "DEMO-LA-001").first()
    return db, jurisdiction, zone, parcel


def req(**scope):
    return AnalysisRequest(
        city="Los Angeles",
        state="CA",
        apn="DEMO-LA-001",
        intended_use="ADU",
        proposed_scope=ScopeInput(**scope),
    )


def test_detached_adu_within_state_cap():
    db, j, z, p = setup()
    result = build(
        db,
        req(
            proposed_structure="detached_adu",
            proposed_sf=900,
            side_setback_ft=4,
            rear_setback_ft=4,
            height_ft=16,
        ),
        j,
        z,
        p,
    )
    assert result.eligible is True
    assert any(c.rule == "Detached ADU size" and c.passed for c in result.checks)
    db.close()


def test_detached_adu_over_state_cap_fails():
    db, j, z, p = setup()
    result = build(
        db,
        req(
            proposed_structure="detached_adu",
            proposed_sf=1400,
            side_setback_ft=4,
            rear_setback_ft=4,
            height_ft=16,
        ),
        j,
        z,
        p,
    )
    assert result.eligible is False
    size = next(c for c in result.checks if c.rule == "Detached ADU size")
    assert not size.passed
    assert size.citation.verification == "snapshot"
    assert size.citation.checked_at
    assert size.citation.quote_exact
    db.close()


def test_attached_adu_over_half_primary_fails():
    db, j, z, p = setup()
    result = build(
        db,
        req(
            proposed_structure="attached_adu",
            proposed_sf=1000,
            existing_primary_sf=1600,
            side_setback_ft=4,
            rear_setback_ft=4,
            height_ft=20,
        ),
        j,
        z,
        p,
    )
    assert result.eligible is False
    db.close()


def test_non_adu_intent_is_not_marked_eligible():
    db, j, z, p = setup()
    request = AnalysisRequest(city="Los Angeles", state="CA", intended_use="Duplex")
    result = build(db, request, j, z, p)
    assert result.eligible is None
    db.close()
