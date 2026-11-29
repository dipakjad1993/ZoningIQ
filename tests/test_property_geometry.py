from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from app.engines.precedent import classify_outcome, wilson


@given(
    approvals=st.integers(min_value=0, max_value=500),
    total=st.integers(min_value=1, max_value=500),
)
@settings(max_examples=120, deadline=None)
def test_wilson_bounds_and_bracketing(approvals, total):
    if approvals > total:
        return
    low, high, center = wilson(approvals, total)
    assert 0.0 <= low <= center <= high <= 1.0


@given(
    width=st.floats(min_value=20, max_value=500, allow_nan=False),
    depth=st.floats(min_value=20, max_value=500, allow_nan=False),
    side=st.floats(min_value=0, max_value=20, allow_nan=False),
    front=st.floats(min_value=0, max_value=30, allow_nan=False),
    rear=st.floats(min_value=0, max_value=30, allow_nan=False),
)
@settings(max_examples=120, deadline=None)
def test_envelope_never_exceeds_lot(width, depth, side, front, rear):
    from types import SimpleNamespace

    from app.engines.geometry import evaluate
    from app.schemas import AnalysisRequest, ScopeInput

    zone = SimpleNamespace(
        code="R1",
        name="T",
        max_far=1.0,
        max_height_ft=100.0,
        max_lot_coverage_pct=90.0,
        front_setback_ft=front,
        side_setback_ft=side,
        rear_setback_ft=rear,
        code_section="s",
        source_url=None,
        effective_date=None,
        verification="illustrative",
    )
    result = evaluate(
        AnalysisRequest(
            intended_use="duplex",
            proposed_scope=ScopeInput(
                lot_area_sf=width * depth,
                lot_width_ft=width,
                lot_depth_ft=depth,
                proposed_sf=100,
                stories=1,
                height_ft=10,
            ),
        ),
        zone,
        None,
    )
    envelope = result.buildable_envelope
    assert envelope["buildable_footprint_sf"] <= width * depth + 1.0
    assert envelope["buildable_width_ft"] >= 0
    assert envelope["buildable_depth_ft"] >= 0


@given(
    text=st.sampled_from(
        ["approved", "approved with conditions", "denied", "withdrawn", "pending", "appealed", None]
    )
)
def test_outcome_classification_is_total(text):
    assert classify_outcome(text) in {"approved", "denied", "withdrawn", "pending", "other"}
