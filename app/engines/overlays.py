from __future__ import annotations

from typing import Any

from app.engines.utils import as_float
from app.law_registry import citation_for
from app.models import Parcel, ZoneDistrict
from app.schemas import AnalysisRequest, OverlayResult


def build(
    request: AnalysisRequest,
    zone: ZoneDistrict | None,
    parcel: Parcel | None,
    *,
    db: Any = None,
) -> OverlayResult:
    result = OverlayResult()
    scope = request.proposed_scope
    flags: dict[str, Any] = {
        "Historic district": bool(parcel.in_historic_district) if parcel else False,
        "Coastal zone": bool(parcel.in_coastal_zone) if parcel else False,
        "Floodplain": bool(parcel.in_floodplain) if parcel else False,
        "Wildfire hazard zone": bool(parcel.in_wildfire_zone) if parcel else False,
        "Watershed overlay": bool(parcel.in_watershed) if parcel else False,
        "Easement or restriction": bool(parcel.has_easement) if parcel else False,
    }
    airport_limit = as_float(parcel.airport_height_limit_ft) if parcel else None
    if airport_limit is not None:
        flags["Airport height limit"] = airport_limit
    proposed_height = as_float(scope.height_ft) if scope else None
    if proposed_height is None and scope and scope.stories:
        proposed_height = scope.stories * 10.0

    for name, active in flags.items():
        if not active:
            continue
        item: dict[str, Any] = {
            "overlay": name,
            "status": "flagged",
            "verification": "illustrative"
            if parcel and parcel.verification == "illustrative"
            else "snapshot",
            "note": (
                "Overlay flag is present in the demonstration parcel record. Confirm "
                "the authoritative overlay map before relying on this."
            ),
        }
        if name == "Airport height limit" and proposed_height is not None:
            item["conflict"] = proposed_height > float(active)
            item["limit_ft"] = float(active)
            item["note"] = "Compare the proposed height to the airport surfaces limit."
        result.overlays.append(item)

    if any(item.get("conflict") for item in result.overlays):
        result.binding_overlay = "Airport height limit"
    elif result.overlays:
        result.binding_overlay = result.overlays[0]["overlay"]
    result.note = (
        "Overlay screening only. A flagged overlay requires review of the adopted "
        "overlay ordinance; this engine does not simulate its findings requirements."
    )
    if zone and "coastal" in (zone.description or "").lower():
        cit = citation_for(None, "setback_ft")
        result.citations.append(cit)
    return result
