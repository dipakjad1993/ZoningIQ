from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from app.engines.utils import as_float
from app.law_registry import citation_for, in_effect
from app.models import Parcel
from app.schemas import AnalysisRequest, FeeResult


def build(
    request: AnalysisRequest,
    parcel: Parcel | None,
    *,
    db: Session | None = None,
    as_of: str | None = None,
) -> FeeResult:
    result = FeeResult()
    scope = request.proposed_scope
    as_of = as_of or request.as_of
    as_of_date = date.fromisoformat(as_of) if as_of else date.today()
    rate = as_float(scope.impact_fee_per_sf) if scope else None
    if rate is None:
        result.note = (
            "No local impact-fee rate supplied (impact_fee_per_sf). Statutory "
            "exemptions are described below but no dollar estimate is produced."
        )
        result.citations.append(citation_for(db, "impact_fee_exemption"))
        if in_effect("sb1117", as_of_date):
            result.citations.append(citation_for(db, "sb1117"))
        return result

    area = None
    if scope is not None:
        area = as_float(scope.total_floor_area_sf)
        if area is None:
            area = as_float(scope.proposed_sf)
    if area is None:
        result.note = "No ADU area supplied; fee estimate suppressed."
        return result

    if area <= 750.0:
        result.exempt_sf = area
        result.chargeable_sf = 0.0
        result.method = "Gov. Code § 66311.5(c): ADU ≤ 750 sf is exempt from impact fees."
        result.citations.append(citation_for(db, "impact_fee_exemption"))
    else:
        adu_count = (scope.num_detached_adus if scope else 1) + (scope.num_converted_adus if scope else 0)
        if in_effect("sb1117", as_of_date) and adu_count <= 2:
            result.exempt_sf = 750.0
            result.chargeable_sf = area - 750.0
            result.method = (
                "SB 1117 (Ch. 809, Stats. 2026), effective 1 January 2027: for lots "
                "with no more than two ADUs, impact fees apply only to area above 750 sf."
            )
            result.citations.append(citation_for(db, "sb1117"))
        else:
            result.exempt_sf = 0.0
            result.chargeable_sf = area
            result.method = (
                "Full proportional area used. SB 1117 marginal calculation is not in "
                f"effect on {as_of_date.isoformat()} or the lot has more than two ADUs."
            )
            result.citations.append(citation_for(db, "impact_fee_exemption"))
            if not in_effect("sb1117", as_of_date):
                result.citations.append(citation_for(db, "sb1117"))

    result.total_estimated_fees = round(rate * result.chargeable_sf, 2)
    result.note = (
        "Illustrative estimate using a user-supplied flat rate per square foot. "
        "Actual impact fees are jurisdiction-specific, may be based on the primary "
        "dwelling ratio, and exclude utility connection and capacity charges."
    )
    return result
