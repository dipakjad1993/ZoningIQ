from __future__ import annotations

import math
from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from app.engines.utils import normalize_use
from app.models import Jurisdiction, PrecedentCase, ZoneDistrict
from app.provenance import make_citation, utcnow_iso
from app.schemas import AnalysisRequest, PrecedentCaseResult, PrecedentResult

Z = 1.645
MAX_CASES = 25
MIN_CASES_FOR_BAND = 3
COUNTABLE_VERIFICATION = {"verified", "live", "snapshot"}
METHOD_VERSION = "wilson-verified-only-v3"
SIM_BASE = 0.7
SIM_ZONE_BONUS = 0.1
SIM_USE_BONUS = 0.1
SIM_DECAY_PER_YEAR = 0.01
SIM_DECAY_CAP = 0.25


def classify_outcome(outcome: str | None) -> str:
    text = (outcome or "").strip().lower()
    if text.startswith("approv"):
        return "approved"
    if text.startswith("deni"):
        return "denied"
    if "withdraw" in text:
        return "withdrawn"
    if "pending" in text or "continu" in text:
        return "pending"
    return "other"


def wilson(approvals: int, total: int) -> tuple[float, float, float]:
    if total <= 0:
        return 0.0, 0.0, 0.0
    p = approvals / total
    denom = 1 + Z * Z / total
    center = (p + Z * Z / (2 * total)) / denom
    half = Z * math.sqrt(p * (1 - p) / total + Z * Z / (4 * total * total)) / denom
    return max(0.0, center - half), min(1.0, center + half), center


def similarity(case: PrecedentCase, wanted: str, zone: ZoneDistrict | None, as_of_year: int) -> float:
    score = SIM_BASE
    factors: dict[str, Any] = case.key_factors or {}
    if factors.get("zone") and factors.get("zone") == (zone.code if zone else None):
        score += SIM_ZONE_BONUS
    if factors.get("intended_use") == wanted:
        score += SIM_USE_BONUS
    if case.decision_year:
        score -= min(SIM_DECAY_CAP, max(0, as_of_year - case.decision_year) * SIM_DECAY_PER_YEAR)
    return round(min(1.0, score), 3)


def build(
    db: Session,
    request: AnalysisRequest,
    jurisdiction: Jurisdiction | None,
    zone: ZoneDistrict | None,
    *,
    as_of: str | None = None,
) -> PrecedentResult:
    result = PrecedentResult(method_version=METHOD_VERSION)
    as_of = as_of or request.as_of
    as_of_year = date.fromisoformat(as_of).year if as_of else date.today().year
    if not jurisdiction:
        result.brief = (
            "No jurisdiction resolved, so no local precedent search was possible. "
            "Approval probabilities are jurisdiction-specific and are never guessed."
        )
        result.method = (
            f"Not run: no jurisdiction. Configured z={Z}, top_n={MAX_CASES}, "
            f"similarity_weighting=false, as_of_year={as_of_year}."
        )
        return result

    wanted = normalize_use(request.intended_use)
    all_cases = db.query(PrecedentCase).filter(PrecedentCase.jurisdiction_id == jurisdiction.id).all()
    pool: list[tuple[PrecedentCase, float]] = []
    excluded = 0
    for case in all_cases:
        if normalize_use(case.requested_use) != wanted:
            continue
        if case.verification not in COUNTABLE_VERIFICATION or not case.source_url:
            excluded += 1
            continue
        pool.append((case, similarity(case, wanted, zone, as_of_year)))

    pool.sort(key=lambda pair: (-pair[1], -(pair[0].decision_year or 0)))
    selected = pool[:MAX_CASES]
    result.sample_size = len(selected)
    classes: dict[str, int] = {}
    for case, _ in selected:
        label = classify_outcome(case.outcome)
        classes[label] = classes.get(label, 0) + 1
    result.outcome_classes = classes
    result.approvals = classes.get("approved", 0)
    low, high, _center = wilson(result.approvals, result.sample_size)
    result.approval_low = round(low, 3)
    result.approval_high = round(high, 3)
    result.point_estimate = round(result.approvals / result.sample_size, 3) if result.sample_size else None
    result.method = (
        f"Wilson score interval at 90% (z={Z}) on approved/total among the {MAX_CASES} "
        "most similar local cases. Cases are ranked and truncated by a similarity "
        "score (base 0.7, +0.1 same district, +0.1 same use, -0.01 per year up to "
        f"0.25; as_of_year={as_of_year}). Similarity does NOT weight the count: every "
        "selected case contributes exactly one trial. Outcomes beginning with "
        "'approv' (including 'approved with conditions') count as approvals; "
        "denied/withdrawn/pending/other do not. Illustrative cases and cases without "
        f"a source URL are excluded from the count ({excluded} excluded here). The point "
        "estimate is the raw approval rate; the band is a Wilson score interval. This "
        "is a heuristic band over self-selected historical cases, not a calibrated "
        "prediction."
    )
    if result.sample_size >= 20:
        result.confidence_label = "moderate"
    elif result.sample_size >= 8:
        result.confidence_label = "low-to-moderate"
    elif result.sample_size >= 3:
        result.confidence_label = "low"
    else:
        result.confidence_label = "insufficient data"

    for case, score in selected:
        result.cases.append(
            PrecedentCaseResult(
                case_number=case.case_number,
                case_type=case.case_type,
                requested_use=case.requested_use,
                outcome=case.outcome,
                outcome_class=classify_outcome(case.outcome),
                decision_year=case.decision_year,
                summary=case.summary,
                similarity=score,
                source_url=case.source_url,
                verification=case.verification,  # type: ignore[arg-type]
            )
        )
        result.citations.append(
            make_citation(
                label=f"Precedent {case.case_number}",
                source_url=case.source_url,
                effective_date=str(case.decision_year) if case.decision_year else None,
                verification=case.verification,  # type: ignore[arg-type]
                quote=case.summary,
                role="precedent",
                captured_at=(case.captured_at.isoformat() if case.captured_at else utcnow_iso()),
            )
        )

    if result.sample_size < MIN_CASES_FOR_BAND:
        result.approval_low = None
        result.approval_high = None
        result.point_estimate = None
        result.brief = (
            f"Only {result.sample_size} citable comparable case(s) were found in "
            f"{jurisdiction.name} ({excluded} excluded as illustrative or unsourced). "
            "No approval band is reported below three cases because fabricating one "
            "would be misleading. Configure a verified, sourced case feed for this "
            "jurisdiction to enable precedent analysis."
        )
    else:
        result.brief = (
            f"Based on {result.sample_size} citable similar {wanted.replace('_', ' ')} "
            f"case(s) in {jurisdiction.name} ({result.approvals} approved, including "
            f"conditional approvals), the Wilson band is {low * 100:.0f}-{high * 100:.0f}% "
            f"at 90% confidence (raw approval rate "
            f"{(result.point_estimate or 0) * 100:.0f}%). "
            f"Confidence: {result.confidence_label}. This is a heuristic summary of "
            "past decisions, not a prediction of any specific outcome."
        )
    return result
