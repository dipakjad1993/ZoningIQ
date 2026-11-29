from __future__ import annotations

from sqlalchemy.orm import Session

from app.engines.utils import normalize_use
from app.models import Jurisdiction, UseRule, ZoneDistrict
from app.provenance import citation_from_row
from app.schemas import AnalysisRequest, UseMatrixResult, UseMatrixRow


def build(
    db: Session,
    request: AnalysisRequest,
    jurisdiction: Jurisdiction | None,
    zone: ZoneDistrict | None,
) -> UseMatrixResult:
    result = UseMatrixResult()
    if not jurisdiction or not zone:
        result.rows.append(
            UseMatrixRow(
                use=normalize_use(request.intended_use),
                status="unknown",
                note="No jurisdiction/zone resolved.",
            )
        )
        return result

    wanted = normalize_use(request.intended_use)
    rules = (
        db.query(UseRule)
        .filter(
            UseRule.jurisdiction_id == jurisdiction.id,
            UseRule.zone_code == zone.code,
        )
        .all()
    )
    seen: set[str] = set()
    for rule in rules:
        key = normalize_use(rule.use_name)
        seen.add(key)
        citation = citation_from_row(rule, "Use rule", "ordinance")
        result.rows.append(
            UseMatrixRow(
                use=rule.use_name,
                status=rule.status,  # type: ignore[arg-type]
                code_section=rule.code_section,
                note=rule.notes,
                citation=citation,
            )
        )
        result.citations.append(citation)

    for status, uses in (
        ("permitted", zone.permitted_uses),
        ("conditional", zone.conditional_uses),
        ("prohibited", zone.prohibited_uses),
    ):
        for use in uses or []:
            if normalize_use(use) in seen:
                continue
            seen.add(normalize_use(use))
            citation = citation_from_row(zone, "Zoning district use schedule", "ordinance")
            row = UseMatrixRow(
                use=use,
                status=status,  # type: ignore[arg-type]
                code_section=zone.code_section,
                citation=citation,
            )
            result.rows.append(row)
            result.citations.append(citation)

    match = next((row for row in result.rows if normalize_use(row.use) == wanted), None)
    if match:
        result.intended_use_status = match.status
    else:
        result.rows.insert(
            0,
            UseMatrixRow(
                use=request.intended_use,
                status="unknown",
                note="No use rule found for this district; do not infer permission.",
            ),
        )
    return result
