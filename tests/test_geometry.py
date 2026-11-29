from __future__ import annotations

from types import SimpleNamespace

from app.engines.geometry import evaluate
from app.schemas import AnalysisRequest, ScopeInput

ZONE = SimpleNamespace(
    code="R1",
    name="Test",
    max_far=1.0,
    max_height_ft=30.0,
    max_lot_coverage_pct=40.0,
    front_setback_ft=20.0,
    side_setback_ft=5.0,
    rear_setback_ft=15.0,
    code_section="R1-1",
    source_url=None,
    effective_date="2026-01-01",
    verification="illustrative",
)


def request(**scope) -> AnalysisRequest:
    return AnalysisRequest(
        address="1 Test St",
        city="Los Angeles",
        state="CA",
        intended_use="ADU",
        proposed_scope=ScopeInput(**scope),
    )


def test_all_fits():
    result = evaluate(
        request(
            lot_area_sf=10000,
            lot_width_ft=100,
            lot_depth_ft=100,
            proposed_sf=2000,
            stories=1,
            height_ft=20,
            front_setback_ft=20,
            side_setback_ft=5,
            rear_setback_ft=15,
        ),
        ZONE,
        None,
    )
    assert result.overall == "fits"
    assert result.buildable_envelope["setback_envelope_sf"] == 5850.0
    assert result.buildable_envelope["buildable_footprint_sf"] == 4000.0


def test_far_exceedance_needs_variance():
    result = evaluate(
        request(
            lot_area_sf=10000,
            lot_width_ft=100,
            lot_depth_ft=100,
            proposed_sf=12000,
            stories=1,
            height_ft=20,
            front_setback_ft=20,
            side_setback_ft=5,
            rear_setback_ft=15,
        ),
        ZONE,
        None,
    )
    assert result.overall == "needs_variance"
    far = next(c for c in result.checks if c.dimension.startswith("Floor-area"))
    assert far.verdict == "needs_variance"


def test_setback_below_minimum_needs_variance():
    result = evaluate(
        request(
            lot_area_sf=10000,
            lot_width_ft=100,
            lot_depth_ft=100,
            proposed_sf=2000,
            stories=1,
            height_ft=20,
            front_setback_ft=10,
            side_setback_ft=5,
            rear_setback_ft=15,
        ),
        ZONE,
        None,
    )
    front = next(c for c in result.checks if c.dimension == "Front setback")
    assert front.verdict == "needs_variance"
    assert front.margin.startswith("-")


def test_missing_inputs_are_unknown_not_fabricated():
    result = evaluate(request(), ZONE, None)
    assert result.overall == "unknown"
    assert any(c.verdict == "unknown" for c in result.checks)


def test_detached_adu_uses_state_four_foot_setback_override():
    result = evaluate(
        request(
            proposed_structure="detached_adu",
            lot_area_sf=10000,
            lot_width_ft=100,
            lot_depth_ft=100,
            proposed_sf=900,
            stories=1,
            height_ft=16,
            front_setback_ft=20,
            side_setback_ft=4,
            rear_setback_ft=4,
        ),
        ZONE,
        None,
    )
    side = next(c for c in result.checks if c.dimension == "Side setback")
    assert side.verdict == "fits"
    assert "66314" in side.citation.section
