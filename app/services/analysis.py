from __future__ import annotations

from sqlalchemy.orm import Session

from app import __version__
from app.engines import adu, change_watcher, code_resolver, geometry, permit_history, precedent, use_matrix
from app.engines.report import claim_checks, render_report, variance_brief
from app.engines.scoring import score
from app.models import Analysis
from app.schemas import AnalysisRequest, AnalysisResult, Citation, ClaimCheck, ScoringResult

DISCLAIMERS = [
    "ZoningIQ is a research aid, not legal advice and not a substitute for a "
    "current, certified zoning map, written opinion of counsel, or a formal "
    "determination from the local planning department.",
    "Every fact is labeled by verification status. 'Verified' means the citation "
    "was checked against the cited official source at build time; 'illustrative' "
    "means demonstration data that must not be relied on for a real decision.",
    "No tool can guarantee 100% accuracy: municipal codes change, GIS boundaries "
    "are approximations, and parcel records lag reality. Always re-check effective "
    "dates at the moment of filing.",
]


def _collect_sources(result: AnalysisResult) -> list[Citation]:
    seen: set[tuple[str, str | None, str | None]] = set()
    sources: list[Citation] = []
    sections = [
        result.code_resolver.citations,
        result.use_matrix.citations,
        result.geometry.citations,
        result.adu.citations,
        result.precedent.citations,
        result.permit_history.citations,
        result.change_watcher.citations,
    ]
    for group in sections:
        for citation in group:
            key = (citation.label, citation.source_url, citation.section)
            if key in seen:
                continue
            seen.add(key)
            sources.append(citation)
    return sources


def run(db: Session, request: AnalysisRequest) -> AnalysisResult:
    code, jurisdiction, zone, parcel, _geocode = code_resolver.resolve(db, request)
    uses = use_matrix.build(db, request, jurisdiction, zone)
    geom = geometry.evaluate(request, zone, parcel)
    adu_result = adu.build(db, request, jurisdiction, zone, parcel)
    precedent_result = precedent.build(db, request, jurisdiction, zone)
    permits = permit_history.build(db, parcel, request)
    changes = change_watcher.build(db, request, jurisdiction, zone)

    result = AnalysisResult(
        request=request,
        code_resolver=code,
        use_matrix=uses,
        geometry=geom,
        adu=adu_result,
        precedent=precedent_result,
        permit_history=permits,
        change_watcher=changes,
        scoring=ScoringResult(score=0.0, band_low=0.0, band_high=0.0, label="pending"),
        buildable_envelope_summary=geom.plain_language,
        disclaimers=DISCLAIMERS,
        version=__version__,
    )
    result.sources = _collect_sources(result)
    result.scoring = score(result)
    result.variance_risk_brief = variance_brief(result)
    result.claim_checks = [
        ClaimCheck(**item) for item in claim_checks(result)
    ]

    record = Analysis(
        request_json=request.model_dump(mode="json"),
        result_json=result.model_dump(mode="json"),
        feasibility_score=result.scoring.score,
        confidence_low=result.scoring.band_low,
        confidence_high=result.scoring.band_high,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    result.id = record.id
    return result


def report_html(result: AnalysisResult) -> str:
    return render_report(result)
