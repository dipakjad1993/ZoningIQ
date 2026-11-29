from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from app.engines.utils import as_float
from app.law_registry import citation_for, in_effect
from app.models import Parcel
from app.provenance import make_citation
from app.schemas import AnalysisRequest, FeeResult


def build(
    request: AnalysisRequest,
    parcel: Parcel | None,
    db: Session | None = None,
    as_of: str | None = None,
) -> FeeResult:
    result = FeeResult()
    scope = request.proposed_scope
    as_of_value = as_of or request.as_of
    as_of_date = date.fromisoformat(as_of_value) if as_of_value else date.today()
    rate = as_float(scope.impact_fee_per_primary_sf) if scope else None
    legacy_rate = as_float(scope.impact_fee_per_sf) if scope else None
    if rate is None and legacy_rate is not None:
        rate = legacy_rate
        result.note = (
            "Legacy impact_fee_per_sf is interpreted as a fee per square foot of the "
            "primary dwelling. Supply impact_fee_per_primary_sf explicitly to remove ambiguity. "
        )
    citation = citation_for(db, "impact_fee_exemption")
    result.citations.append(citation)

    if rate is None:
        result.note += (
            " No local fee rate supplied (impact_fee_per_primary_sf). Statutory "
            "exemptions are described but no dollar estimate is produced."
        )
        if in_effect("sb1117", as_of_date):
            result.citations.append(citation_for(db, "sb1117"))
        return result

    area = None
    if scope is not None:
        area = as_float(scope.total_floor_area_sf)
        if area is None:
            area = as_float(scope.proposed_sf)
    if area is None:
        result.note += " No ADU area supplied; fee estimate suppressed."
        return result

    adu_count = 0
    if scope is not None:
        adu_count = scope.num_detached_adus + scope.num_converted_adus
    elif parcel is not None:
        adu_count = max(0, (parcel.existing_units or 1) - 1)

    if area <= 750.0:
        result.exempt_sf = area
        result.chargeable_sf = 0.0
        result.method = (
            "Gov. Code section 66311.5(c)(1)(A): an ADU of 750 sf or less of interior "
            "livable space is exempt from impact fees."
        )
    elif in_effect("sb1117", as_of_date) and adu_count <= 2:
        result.exempt_sf = 750.0
        result.chargeable_sf = area - 750.0
        result.method = (
            "SB 1117 (Ch. 809, Stats. 2026), effective 1 January 2027: for up to two "
            "ADUs on a lot, the proportionate fee is calculated only on the area above "
            "750 sf of interior livable space."
        )
        result.citations.append(citation_for(db, "sb1117"))
    else:
        result.exempt_sf = 0.0
        result.chargeable_sf = area
        result.method = (
            "Full ADU area used. SB 1117's marginal basis is not in effect on this "
            "as-of date or the lot has more than two ADUs."
        )
        if adu_count > 2 and in_effect("sb1117", as_of_date):
            result.method += " See section 66311.5(c)(1)(C)."
            result.citations.append(citation_for(db, "sb1117_third"))
        else:
            result.citations.append(citation_for(db, "impact_fee_exemption"))

    primary_sf = as_float(scope.existing_primary_sf) if scope else None
    if primary_sf is None and parcel is not None:
        primary_sf = as_float(parcel.existing_primary_sf)
    if primary_sf is None or primary_sf <= 0:
        result.note += (
            " Primary-dwelling area is required to apply the statutory proportional "
            "fee formula, so no dollar estimate is produced."
        )
        return result

    proportion = result.chargeable_sf / primary_sf
    result.total_estimated_fees = round(rate * primary_sf * proportion, 2)
    result.method += (
        f" Fee = rate per primary sf ({rate:g}) x primary area ({primary_sf:g} sf) "
        f"x chargeable proportion ({proportion:.4f})."
    )
    result.citations.append(
        make_citation(
            label="Local impact-fee rate (user supplied)",
            section="Not independently verified",
            source_url=None,
            effective_date=as_of_date,
            verification="illustrative",
            role="note",
            freshness_note="The dollar rate is supplied by the caller and is not verified.",
        )
    )
    result.note += (
        " Illustrative estimate only. Utility connection and capacity charges are "
        "excluded by section 66311.5(c)(2); Quimby fees under section 66477 are included. "
        "Confirm the adopted city fee schedule before relying on this figure."
    )
    return result
