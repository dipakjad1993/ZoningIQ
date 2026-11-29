from __future__ import annotations

import time
from collections.abc import Callable
from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from app import __version__
from app.engines import (
    adu,
    adu_combos,
    change_watcher,
    code_resolver,
    fees,
    geometry,
    overlays,
    permit_history,
    precedent,
    short_term_rental,
    use_matrix,
)
from app.engines.calibration import report as calibration_report
from app.engines.report import claim_checks, render_report, render_web_report, variance_brief
from app.engines.scoring import score
from app.engines.utils import slugify
from app.models import Analysis, FactAtom
from app.provenance import dedupe_citations, sha256_text
from app.schemas import (
    AnalysisRequest,
    AnalysisResult,
    ClaimCheck,
    ProvenanceResult,
    ScoringResult,
)


class AddressMismatchError(ValueError):
    def __init__(self, message: str, geocoding: dict[str, Any]) -> None:
        super().__init__(message)
        self.geocoding = geocoding


DISCLAIMERS = [
    "ZoningIQ is a research aid, not legal advice and not a substitute for a "
    "current, certified zoning map, written opinion of counsel, or a formal "
    "determination from the local planning department.",
    "Every fact is labeled with a verification class and a checked_at timestamp. "
    "'verified' means checked against the cited official source and still fresh; "
    "'snapshot' means captured at a recorded time; 'illustrative' means demonstration "
    "data that must not be relied on for a real decision.",
    "This tool does not claim real-time or 100% accuracy. Municipal codes change, "
    "GIS boundaries are approximations, and parcel records lag reality. Re-check "
    "effective dates at the moment of filing.",
    "The confidence band is heuristic and not calibrated against held-out outcomes "
    "unless a calibration report is present.",
]


def _collect_sources(result: AnalysisResult) -> list[Any]:
    sections = [
        result.code_resolver.citations,
        result.use_matrix.citations,
        result.geometry.citations,
        result.adu.citations,
        result.precedent.citations,
        result.permit_history.citations,
        result.change_watcher.citations,
        result.overlays.citations,
        result.fees.citations,
        result.adu_combinations.citations,
        result.short_term_rental.citations,
    ]
    flattened = [citation for group in sections for citation in group]
    return dedupe_citations(flattened)


def _provenance(result: AnalysisResult) -> ProvenanceResult:
    items = []
    seen: set[str] = set()
    for citation in result.sources:
        if citation.citation_id in seen:
            continue
        seen.add(citation.citation_id)
        items.append(
            {
                "rule_key": citation.section or citation.label,
                "section": citation.section or citation.label,
                "verification": citation.verification,
                "captured_at": citation.captured_at,
                "checked_at": citation.checked_at,
                "source_sha256": citation.source_sha256,
                "source_url": citation.source_url,
                "note": citation.freshness_note,
            }
        )
    checked = [item["checked_at"] for item in items if item["checked_at"]]
    return ProvenanceResult(
        citation_count=len(items),
        stale_count=sum(1 for item in items if item["verification"] == "stale_pending_review"),
        illustrative_count=sum(1 for item in items if item["verification"] == "illustrative"),
        oldest_checked_at=min(checked, key=lambda value: str(value)[:10]) if checked else None,
        freshness=items,
    )


def _fact_atoms(db: Session, result: AnalysisResult, analysis_id: int) -> None:
    candidates: list[tuple[str, str, str, str | None]] = []
    for citation in result.sources:
        if citation.section:
            candidates.append(
                (
                    "statute",
                    citation.label,
                    f"{citation.section}; effective {citation.effective_date or 'unknown'}; "
                    f"verification {citation.verification}",
                    citation.citation_id,
                )
            )
    for check in result.geometry.checks:
        candidates.append(
            ("geometry", check.dimension, f"{check.verdict} ({check.margin or 'no margin'})", None)
        )
    for adu_check in result.adu.checks:
        candidates.append(
            ("adu", adu_check.rule, f"{adu_check.requirement}; observed {adu_check.observed}", None)
        )
    for change in result.change_watcher.changes:
        candidates.append(
            (
                "code_change",
                change.title,
                f"{change.status}; effective {change.effective_on or 'unknown'}",
                change.citation.citation_id if change.citation else None,
            )
        )
    existing = {row.fact_id for row in db.query(FactAtom.fact_id).all()}
    for category, label, value, citation_id in candidates:
        fact_id = "fact_" + sha256_text(f"{category}|{label}|{value}")[:16]
        if fact_id in existing:
            continue
        existing.add(fact_id)
        db.add(
            FactAtom(
                fact_id=fact_id,
                analysis_id=analysis_id,
                category=category,
                label=label,
                value=value,
                citation_id=citation_id,
                permanent_url=f"/api/facts/{fact_id}",
            )
        )
    db.commit()


ProgressCallback = Callable[[str, str, float | None], None]


def run(
    db: Session,
    request: AnalysisRequest,
    *,
    principal: str | None = None,
    request_id: str | None = None,
    progress: ProgressCallback | None = None,
) -> AnalysisResult:
    started = time.perf_counter()
    timing: dict[str, float] = {}

    def timed(name: str, fn: Any, *args: Any, **kwargs: Any) -> Any:
        if progress:
            progress("start", name, None)
        begin = time.perf_counter()
        value = fn(*args, **kwargs)
        timing[name] = round((time.perf_counter() - begin) * 1000, 2)
        if progress:
            progress("done", name, timing[name])
        return value

    as_of = request.as_of or date.today().isoformat()
    code, jurisdiction, zone, parcel, _geocode = timed(
        "CodeResolver.resolve", code_resolver.resolve, db, request
    )
    if code.geocoding.get("address_mismatch"):
        raise AddressMismatchError(
            f"Geocoded address does not match the supplied address: {code.geocoding.get('error')}",
            code.geocoding,
        )
    uses = timed("UseMatrix.build", use_matrix.build, db, request, jurisdiction, zone)
    geom = timed(
        "Geometry.evaluate",
        geometry.evaluate,
        request,
        zone,
        parcel,
        use_status=uses.intended_use_status,
        db=db,
        as_of=as_of,
    )
    adu_result = timed("Adu.build", adu.build, db, request, jurisdiction, zone, parcel, as_of=as_of)
    precedent_result = timed("Precedent.build", precedent.build, db, request, jurisdiction, zone, as_of=as_of)
    permits = timed("PermitHistory.build", permit_history.build, db, parcel, request)
    changes = timed("ChangeWatcher.build", change_watcher.build, db, request, jurisdiction, zone, as_of=as_of)
    overlay_result = timed("Overlays.build", overlays.build, request, zone, parcel, db=db)
    fee_result = timed("Fees.build", fees.build, request, parcel, db=db, as_of=as_of)
    combo_result = timed("AdUCombinations.build", adu_combos.build, request, parcel, db=db, as_of=as_of)
    str_result = timed(
        "ShortTermRental.build", short_term_rental.build, request, jurisdiction, parcel, db, as_of
    )

    result = AnalysisResult(
        as_of=as_of,
        version=__version__,
        request=request,
        code_resolver=code,
        use_matrix=uses,
        geometry=geom,
        adu=adu_result,
        precedent=precedent_result,
        permit_history=permits,
        change_watcher=changes,
        scoring=ScoringResult(score=0.0, band_low=0.0, band_high=0.0, label="pending"),
        overlays=overlay_result,
        fees=fee_result,
        adu_combinations=combo_result,
        short_term_rental=str_result,
        buildable_envelope_summary=geom.plain_language,
        disclaimers=DISCLAIMERS,
    )
    result.sources = timed("_collect_sources", _collect_sources, result)
    result.scoring = timed("Scoring.score", score, result)
    result.variance_risk_brief = timed("Report.variance_brief", variance_brief, result)
    result.claim_checks = timed(
        "Report.claim_checks",
        lambda: [ClaimCheck(**item) for item in claim_checks(result)],
    )
    result.calibration = timed(
        "Calibration.report", calibration_report, db, jurisdiction.id if jurisdiction else None
    )
    result.provenance = timed("_provenance", _provenance, result)

    jurisdiction_slug = code.jurisdiction_slug or slugify(jurisdiction.name if jurisdiction else "unknown")
    zone_slug = slugify(zone.code if zone else "unknown")
    use_slug = slugify(request.intended_use)
    slug = f"{jurisdiction_slug}-{zone_slug}-{use_slug}"

    if progress:
        progress("start", "persistence", None)
    persist_begin = time.perf_counter()
    record = Analysis(
        request_json=request.model_dump(mode="json"),
        result_json=result.model_dump(mode="json"),
        feasibility_score=result.scoring.score,
        confidence_low=result.scoring.band_low,
        confidence_high=result.scoring.band_high,
        as_of=as_of,
        slug=slug,
        created_by=principal,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    result.id = record.id
    _fact_atoms(db, result, record.id)
    timing["persistence"] = round((time.perf_counter() - persist_begin) * 1000, 2)
    if progress:
        progress("done", "persistence", timing["persistence"])
    record.result_json = result.model_dump(mode="json")
    db.commit()
    timing["total"] = round((time.perf_counter() - started) * 1000, 2)
    result.timing = timing
    return result


def report_html(result: AnalysisResult, nonce: str = "") -> str:
    return render_report(result, nonce)


def web_html(result: AnalysisResult, canonical_url: str, nonce: str = "") -> str:
    return render_web_report(result, canonical_url, nonce)
