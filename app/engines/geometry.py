from __future__ import annotations

import math
from typing import Any

from sqlalchemy.orm import Session

from app.engines.utils import as_float
from app.law_registry import citation_for
from app.models import Parcel, ZoneDistrict
from app.provenance import citation_from_row
from app.schemas import (
    AnalysisRequest,
    Citation,
    GeometryCheck,
    GeometryResult,
    Verdict,
)


def _prefer(scope_value: Any, parcel_value: Any) -> Any:
    return scope_value if scope_value is not None else parcel_value


def _compare(
    dimension: str,
    limit: float | None,
    proposed: float | None,
    unit: str,
    rule: str,
    citation: Citation | None,
    note: str | None = None,
) -> GeometryCheck:
    if limit is None:
        return GeometryCheck(
            dimension=dimension,
            limit="not in dataset",
            proposed=f"{proposed:g} {unit}" if proposed is not None else "not supplied",
            verdict="unknown",
            detail=f"No authoritative {dimension.lower()} limit loaded for this district.",
            citation=citation,
        )
    if proposed is None:
        return GeometryCheck(
            dimension=dimension,
            limit=f"{limit:g} {unit}",
            proposed="not supplied",
            verdict="unknown",
            detail=f"Supply a proposed {dimension.lower()} to test feasibility.",
            citation=citation,
        )
    if rule == "min":
        passed = proposed + 1e-9 >= limit
        margin = proposed - limit
    else:
        passed = proposed <= limit + 1e-9
        margin = limit - proposed
    verdict: Verdict = "fits" if passed else "needs_variance"
    return GeometryCheck(
        dimension=dimension,
        limit=f"{limit:g} {unit}",
        proposed=f"{proposed:g} {unit}",
        verdict=verdict,
        margin=f"{margin:+g} {unit}",
        detail=note,
        citation=citation,
    )


def evaluate(
    request: AnalysisRequest,
    zone: ZoneDistrict | None,
    parcel: Parcel | None,
    *,
    use_status: str = "unknown",
    db: Session | None = None,
    as_of: str | None = None,
) -> GeometryResult:
    result = GeometryResult()
    if not zone:
        result.plain_language = (
            "No zoning district was resolved, so no geometric feasibility test "
            "could be run. The tool does not estimate limits it cannot cite."
        )
        return result

    as_of = as_of or request.as_of
    scope = request.proposed_scope
    zone_citation = citation_from_row(zone, f"{zone.code} development standards", "ordinance")
    result.citations.append(zone_citation)

    lot_area = _prefer(
        as_float(scope.lot_area_sf) if scope else None,
        as_float(parcel.lot_area_sf) if parcel else None,
    )
    width = _prefer(
        as_float(scope.lot_width_ft) if scope else None,
        as_float(parcel.lot_width_ft) if parcel else None,
    )
    depth = _prefer(
        as_float(scope.lot_depth_ft) if scope else None,
        as_float(parcel.lot_depth_ft) if parcel else None,
    )

    assumed_dimensions = False
    if width is None or depth is None:
        if lot_area and lot_area > 0:
            depth_ratio = 1.25
            width = math.sqrt(lot_area / depth_ratio)
            depth = lot_area / width
            assumed_dimensions = True
        else:
            width = depth = None

    proposed_sf = as_float(scope.proposed_sf) if scope else None
    explicit_total = as_float(scope.total_floor_area_sf) if scope else None
    explicit_footprint = as_float(scope.footprint_sf) if scope else None
    stories = as_float(scope.stories) if scope else None
    proposed_height = as_float(scope.height_ft) if scope else None
    height_assumed = False
    if proposed_height is None and stories is not None:
        proposed_height = stories * 10.0
        height_assumed = True

    total_floor_area: float | None
    if explicit_total is not None:
        total_floor_area = explicit_total
    elif explicit_footprint is not None and stories and stories > 0:
        total_floor_area = explicit_footprint * stories
    else:
        total_floor_area = proposed_sf

    proposed_footprint: float | None
    if explicit_footprint is not None:
        proposed_footprint = explicit_footprint
    elif proposed_sf is not None and stories and stories > 0:
        proposed_footprint = proposed_sf / stories
    else:
        proposed_footprint = proposed_sf

    envelope: dict[str, Any] = {
        "lot_area_sf": lot_area,
        "lot_width_ft": round(width, 1) if width else None,
        "lot_depth_ft": round(depth, 1) if depth else None,
        "dimensions_assumed": assumed_dimensions,
        "area_basis": (
            "explicit total/footprint fields"
            if explicit_total is not None or explicit_footprint is not None
            else "proposed_sf interpreted as total floor area"
        ),
        "height_assumed_from_stories": height_assumed,
        "assumption": (
            "Rectangular lot with depth = 1.25 x width; replace with surveyed "
            "dimensions for a defensible envelope."
            if assumed_dimensions
            else None
        ),
    }

    required = {
        "front": zone.front_setback_ft,
        "side": zone.side_setback_ft,
        "rear": zone.rear_setback_ft,
    }
    proposed_setbacks = {}
    if scope:
        proposed_setbacks = {
            "front": as_float(scope.front_setback_ft),
            "side": as_float(scope.side_setback_ft),
            "rear": as_float(scope.rear_setback_ft),
        }

    structure = scope.proposed_structure if scope else "other"
    conversion = bool(scope.conversion_in_place) if scope else False
    is_adu = (
        structure in {"detached_adu", "attached_adu"}
        or "dwelling_unit" in str(request.intended_use).lower()
        or request.intended_use.upper() in {"ADU", "JADU"}
    )
    adu_override = bool(is_adu and scope)

    setback_citation = citation_for(db, "setback_ft") if db else None
    if setback_citation is None:
        from app.law_registry import registry_citation

        setback_citation = registry_citation("setback_ft")
    result.citations.append(setback_citation)

    for side, label in (
        ("front", "Front setback"),
        ("side", "Side setback"),
        ("rear", "Rear setback"),
    ):
        limit = required[side]
        check_citation = zone_citation
        detail = "Proposed setback below the district minimum normally needs a variance."
        if adu_override and side in {"side", "rear"} and limit is not None:
            if conversion:
                limit = 0.0
                detail = (
                    "Gov. Code section 66314(d)(7) requires no setback for an in-place "
                    "conversion of an existing living area or accessory structure."
                )
            else:
                limit = min(limit, 4.0)
                detail = (
                    "Gov. Code section 66314(d)(7) caps side and rear setbacks at four "
                    "feet for an ADU that is not an in-place conversion; the district "
                    "standard cannot exceed it."
                )
            check_citation = setback_citation
        result.checks.append(
            _compare(
                label,
                limit,
                proposed_setbacks.get(side),
                "ft",
                "min",
                check_citation,
                detail,
            )
        )

    if width is not None and depth is not None:
        legal_side_limit = required["side"]
        legal_rear_limit = required["rear"]
        if adu_override:
            if conversion:
                legal_side_limit = 0.0
                legal_rear_limit = 0.0
            else:
                legal_side_limit = min(legal_side_limit or 4.0, 4.0)
                legal_rear_limit = min(legal_rear_limit or 4.0, 4.0)
        legal_side = max(legal_side_limit or 0, proposed_setbacks.get("side") or 0)
        legal_front = max(required["front"] or 0, proposed_setbacks.get("front") or 0)
        legal_rear = max(legal_rear_limit or 0, proposed_setbacks.get("rear") or 0)
        buildable_width = max(0.0, width - 2 * legal_side)
        buildable_depth = max(0.0, depth - legal_front - legal_rear)
        envelope["buildable_width_ft"] = round(buildable_width, 1)
        envelope["buildable_depth_ft"] = round(buildable_depth, 1)
        envelope["buildable_footprint_sf"] = round(buildable_width * buildable_depth, 1)
    else:
        envelope["buildable_footprint_sf"] = None

    max_far_area = lot_area * zone.max_far if lot_area and zone.max_far else None
    envelope["max_floor_area_sf"] = round(max_far_area, 1) if max_far_area else None
    result.checks.append(
        _compare(
            "Floor-area ratio (total floor area)",
            max_far_area,
            total_floor_area,
            "sf",
            "max",
            zone_citation,
            (f"FAR limit {zone.max_far:g} x {lot_area:g} sf lot" if zone.max_far and lot_area else None),
        )
    )

    max_coverage_sf = (
        lot_area * zone.max_lot_coverage_pct / 100 if lot_area and zone.max_lot_coverage_pct else None
    )
    envelope["max_coverage_sf"] = round(max_coverage_sf, 1) if max_coverage_sf else None
    result.checks.append(
        _compare(
            "Lot coverage (footprint)",
            max_coverage_sf,
            proposed_footprint,
            "sf",
            "max",
            zone_citation,
            (
                f"{zone.max_lot_coverage_pct:g}% of {lot_area:g} sf lot"
                if zone.max_lot_coverage_pct and lot_area
                else None
            ),
        )
    )

    envelope["max_height_ft"] = zone.max_height_ft
    envelope["max_stories"] = math.floor(zone.max_height_ft / 10) if zone.max_height_ft else None
    result.checks.append(
        _compare(
            "Height",
            zone.max_height_ft,
            proposed_height,
            "ft",
            "max",
            zone_citation,
            "10 ft per story assumed when stories are supplied without a height.",
        )
    )

    verdicts = [check.verdict for check in result.checks]
    if use_status == "prohibited":
        result.overall = "does_not_fit"
    elif "needs_variance" in verdicts:
        result.overall = "needs_variance"
    elif verdicts and all(v == "fits" for v in verdicts):
        result.overall = "fits"

    envelope_text = []
    if envelope.get("buildable_footprint_sf") is not None:
        envelope_text.append(
            f"the largest code-compliant footprint is about "
            f"{envelope['buildable_footprint_sf']:,.0f} sf "
            f"({envelope['buildable_width_ft']:,.0f} ft wide by "
            f"{envelope['buildable_depth_ft']:,.0f} ft deep) after required setbacks"
        )
    if max_far_area:
        envelope_text.append(f"floor area is capped near {max_far_area:,.0f} sf at the district FAR")
    if zone.max_height_ft:
        envelope_text.append(f"height is capped at {zone.max_height_ft:g} ft")
    if envelope.get("dimensions_assumed"):
        envelope_text.append("lot dimensions were estimated and should be surveyed")
    if as_of:
        envelope_text.append(f"evaluated as of {as_of}")

    result.buildable_envelope = envelope
    result.plain_language = (
        f"For {zone.code}, {'; '.join(envelope_text) or 'no dimensional limits were available'}. "
        f"Overall geometric result: {result.overall.replace('_', ' ')}."
    )
    return result
