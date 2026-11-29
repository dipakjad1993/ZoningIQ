from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from app.law_registry import citation_for, in_effect
from app.models import Parcel
from app.schemas import AdUCombinationResult, AnalysisRequest


def build(
    request: AnalysisRequest,
    parcel: Parcel | None,
    *,
    db: Session | None = None,
    as_of: str | None = None,
) -> AdUCombinationResult:
    result = AdUCombinationResult()
    as_of = as_of or request.as_of
    as_of_date = date.fromisoformat(as_of) if as_of else date.today()
    ab956_active = in_effect("ab956", as_of_date)
    scope = request.proposed_scope
    existing_units = scope.existing_units if scope else (parcel.existing_units if parcel else 1)

    config_a = {
        "name": "Converted ADU + JADU + one new detached ADU",
        "units": 3,
        "requires_jadu": True,
        "requires_conversion": True,
        "available": True,
    }
    config_b = {
        "name": "Converted ADU + two new detached ADUs",
        "units": 3,
        "requires_jadu": False,
        "requires_conversion": True,
        "available": ab956_active,
    }
    config_a["caveat"] = (
        "One converted ADU + one JADU + one detached new-construction ADU under "
        "section 66323(a)(1) and (a)(2). Verify the local ordinance and the "
        "optional 800 sf cap before relying on the by-right path."
    )
    config_b["caveat"] = (
        "Available from 1 January 2027 under AB 956. A city is not required to "
        "ministerially approve a JADU where two detached new-construction ADUs have "
        "been constructed; a local agency may cap each detached unit at 800 sf."
    )
    result.configurations = [config_a, config_b]
    result.max_units = 3
    result.note = (
        "Two maximum three-unit configurations are possible on a qualifying "
        "single-family lot. The two-detached configuration requires AB 956, effective "
        "1 January 2027. A local agency is not required to ministerially approve a "
        "JADU where two detached new-construction ADUs have been built."
    )
    result.citations.append(citation_for(db, "ministerial", as_of=as_of_date))
    if ab956_active:
        result.citations.append(citation_for(db, "ab956"))
        result.citations.append(citation_for(db, "ab956_jadu"))
        result.citations.append(citation_for(db, "ab956_civ"))
    if existing_units > 1:
        result.note += (
            " A parcel with existing multifamily dwellings is governed by the separate "
            "multifamily ADU rules, not these single-family configurations."
        )
    return result
