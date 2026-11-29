from __future__ import annotations

import math

from sqlalchemy.orm import Session

from app.engines.utils import normalize_use
from app.models import Jurisdiction, PrecedentCase, ZoneDistrict
from app.providers.base import citation
from app.schemas import AnalysisRequest, PrecedentCaseResult, PrecedentResult

Z = 1.645


def wilson(approvals: int, total: int) -> tuple[float, float, float]:
    if total <= 0:
        return 0.0, 0.0, 0.0
    p = approvals / total
    denom = 1 + Z * Z / total
    center = (p + Z * Z / (2 * total)) / denom
    half = (
        Z
        * math.sqrt(p * (1 - p) / total + Z * Z / (4 * total * total))
        / denom
    )
    return max(0.0, center - half), min(1.0, center + half), center


def build(
    db: Session,
    request: AnalysisRequest,
    jurisdiction: Jurisdiction | None,
    zone: ZoneDistrict | None,
) -> PrecedentResult:
    result = PrecedentResult()
    if not jurisdiction:
        result.brief = (
            "No jurisdiction resolved, so no local precedent search was possible. "
            "Approval probabilities are jurisdiction-specific and are never guessed."
        )
        return result

    wanted = normalize_use(request.intended_use)
    all_cases = (
        db.query(PrecedentCase)
        .filter(PrecedentCase.jurisdiction_id == jurisdiction.id)
        .all()
    )
    pool: list[tuple[PrecedentCase, float]] = []
    for case in all_cases:
        if normalize_use(case.requested_use) != wanted:
            continue
        similarity = 0.7
        factors = case.key_factors or {}
        if factors.get("zone") and factors.get("zone") == (zone.code if zone else None):
            similarity += 0.1
        if factors.get("intended_use") == wanted:
            similarity += 0.1
        if case.decision_year:
            similarity -= min(0.25, max(0, 2026 - case.decision_year) * 0.01)
        similarity = round(min(1.0, similarity), 3)
        pool.append((case, similarity))

    pool.sort(key=lambda pair: (-pair[1], -(pair[0].decision_year or 0)))
    selected = pool[:25]
    result.sample_size = len(selected)
    result.approvals = sum(
        1 for case, _ in selected if case.outcome.lower().startswith("approv")
    )
    low, high, center = wilson(result.approvals, result.sample_size)
    result.approval_low = round(low, 3)
    result.approval_high = round(high, 3)
    result.point_estimate = round(center, 3)
    result.method = (
        "Wilson score interval (90%) on approved / total similar local cases; "
        "cases weighted by use, district, and recency similarity."
    )
    if result.sample_size >= 20:
        result.confidence_label = "moderate"
    elif result.sample_size >= 8:
        result.confidence_label = "low-to-moderate"
    elif result.sample_size >= 3:
        result.confidence_label = "low"
    else:
        result.confidence_label = "insufficient data"

    for case, similarity in selected:
        result.cases.append(
            PrecedentCaseResult(
                case_number=case.case_number,
                case_type=case.case_type,
                requested_use=case.requested_use,
                outcome=case.outcome,
                decision_year=case.decision_year,
                summary=case.summary,
                similarity=similarity,
                source_url=case.source_url,
                verification=case.verification,  # type: ignore[arg-type]
            )
        )
        result.citations.append(
            citation(
                label=f"Precedent {case.case_number}",
                source_url=case.source_url,
                effective_date=str(case.decision_year) if case.decision_year else None,
                verification=case.verification,
                quote=case.summary,
            )
        )

    if result.sample_size == 0:
        result.brief = (
            f"No comparable {wanted.replace('_', ' ')} cases were found in the "
            f"{jurisdiction.name} dataset. No probability band is reported because "
            "fabricating one would be misleading. Configure a verified case feed "
            "for this jurisdiction to enable precedent analysis."
        )
    else:
        result.brief = (
            f"Based on {result.sample_size} similar {wanted.replace('_', ' ')} case(s) "
            f"in {jurisdiction.name} ({result.approvals} approved), the estimated "
            f"approval band is {low * 100:.0f}-{high * 100:.0f}% at 90% confidence "
            f"(point estimate {center * 100:.0f}%). Confidence: {result.confidence_label}. "
            "This is a statistical summary of past decisions, not a prediction of any "
            "specific outcome, and it inherits the verification status of its sources."
        )
    return result
