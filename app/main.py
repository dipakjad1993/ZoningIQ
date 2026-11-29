from __future__ import annotations

import json
from contextlib import asynccontextmanager
from datetime import UTC
from typing import Any

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import __version__
from app.config import ROOT, settings
from app.data.seed import seed_if_empty
from app.db import SessionLocal, get_db, init_db
from app.engines.calibration import report as calibration_report
from app.engines.report import render_law_changes
from app.jobs.law_watch import freshness_report, refresh, unresolved_changes
from app.models import (
    Analysis,
    AuditLog,
    BatchJob,
    FactAtom,
    IdempotencyRecord,
    VerificationQueue,
    Watchlist,
    WatchTarget,
)
from app.provenance import sha256_text
from app.schemas import AnalysisRequest, AnalysisResult
from app.security import (
    authenticate,
    issue_api_key,
    security_middleware,
    validate_webhook_url,
)
from app.seo import canonical_url, entity_record
from app.services.analysis import report_html, run, web_html


class BatchRequest(BaseModel):
    analyses: list[AnalysisRequest] = Field(default_factory=list, max_length=100)


class WatchlistCreate(BaseModel):
    owner: str
    name: str
    webhook_url: str | None = None
    email: str | None = None
    jurisdiction_id: int | None = None
    zone_code: str | None = None
    intended_use: str | None = None
    apn: str | None = None


class ReviewDecision(BaseModel):
    decision: str
    reviewer: str
    notes: str | None = None


class LawRefreshRequest(BaseModel):
    allow_network: bool = True


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    with SessionLocal() as db:
        seed_if_empty(db)
    yield


app = FastAPI(
    title="ZoningIQ",
    version=__version__,
    description=(
        "Parcel-level zoning and entitlement feasibility with captured, verifiable "
        "provenance. Not real-time; not legal advice."
    ),
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["GET", "POST"],
    allow_headers=["X-API-Key", "X-Request-ID", "Idempotency-Key", "Content-Type"],
)
app.middleware("http")(security_middleware)
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


def principal(
    request: Request,
    db: Session = Depends(get_db),
    x_api_key: str | None = Header(default=None),
    x_request_id: str | None = Header(default=None),
) -> str:
    name = authenticate(db, x_api_key, x_request_id or "internal")
    request.state.principal = name
    return name


def _audit(request: Request, event: str, detail: dict[str, Any]) -> None:
    with SessionLocal() as db:
        db.add(
            AuditLog(
                event=event,
                request_id=getattr(request.state, "request_id", None),
                principal=getattr(request.state, "principal", "anonymous"),
                detail_json=detail,
            )
        )
        db.commit()


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(ROOT / "static" / "index.html")


@app.get("/api/health")
def health(db: Session = Depends(get_db)) -> dict[str, Any]:
    freshness = freshness_report(db)
    stale = sum(1 for item in freshness if item["verification"] == "stale_pending_review")
    return {
        "status": "ok",
        "version": __version__,
        "database": settings.database_url,
        "live_geocoding": settings.geocode_enabled,
        "law_freshness": {
            "rules": len(freshness),
            "stale": stale,
            "real_time": False,
            "claim": "captured snapshots with checked_at; never real-time",
        },
    }


@app.get("/api/health/law-freshness")
def law_freshness(db: Session = Depends(get_db)) -> dict[str, Any]:
    return {
        "real_time": False,
        "max_age_days": settings.law_freshness_max_age_days,
        "rules": freshness_report(db),
        "unresolved_changes": unresolved_changes(db),
    }


@app.post("/api/jobs/law-refresh")
def law_refresh(
    payload: LawRefreshRequest,
    request: Request,
    db: Session = Depends(get_db),
    _: str = Depends(principal),
) -> dict[str, Any]:
    events = refresh(db, allow_network=payload.allow_network)
    _audit(request, "law.refresh", {"events": len(events)})
    return {"events": events}


@app.get("/api/law/changelog")
def law_changelog(db: Session = Depends(get_db)) -> dict[str, Any]:
    return {"changes": unresolved_changes(db)}


@app.get("/law/changes", response_class=HTMLResponse)
def law_changes_page(db: Session = Depends(get_db)) -> str:
    from app.models import OrdinanceChange

    rows = db.query(OrdinanceChange).order_by(OrdinanceChange.effective_on).all()
    changes = [
        {
            "title": row.title,
            "bill_number": row.bill_number,
            "chapter": row.chapter,
            "status": row.status,
            "effective_on": row.effective_on.isoformat() if row.effective_on else None,
            "checked_at": row.checked_at.isoformat() if row.checked_at else None,
            "summary": row.summary,
            "source_url": row.source_url,
        }
        for row in rows
    ]
    rules = freshness_report(db)
    structured = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "Dataset",
            "name": "ZoningIQ California ADU law change register",
            "description": "Captured law changes with effective dates and checked_at timestamps.",
            "dateModified": rules[0]["checked_at"] if rules else None,
        },
        ensure_ascii=False,
    )
    return render_law_changes(changes, rules, structured)


@app.get("/api/timeline/{analysis_id}")
def parcel_timeline(analysis_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    result = _load_result(analysis_id, db)
    jurisdiction_id = result.code_resolver.jurisdiction_id
    apn = result.request.apn
    events: list[dict[str, Any]] = []
    if jurisdiction_id:
        from app.models import OrdinanceChange

        for row in db.query(OrdinanceChange).filter(OrdinanceChange.jurisdiction_id == jurisdiction_id).all():
            events.append(
                {
                    "type": "ordinance",
                    "date": row.effective_on.isoformat() if row.effective_on else None,
                    "label": row.title,
                    "verification": row.verification,
                }
            )
    if apn:
        from app.models import Parcel

        parcel = db.query(Parcel).filter(Parcel.apn == apn).first()
        if parcel:
            for permit in parcel.permits:
                events.append(
                    {
                        "type": "permit",
                        "date": (
                            permit.closed_date.isoformat()
                            if permit.closed_date
                            else permit.issued_date.isoformat()
                            if permit.issued_date
                            else None
                        ),
                        "label": f"{permit.permit_number}: {permit.permit_type}",
                        "verification": permit.verification,
                    }
                )
    events.sort(key=lambda item: item["date"] or "")
    return {"analysis_id": analysis_id, "as_of": result.as_of, "events": events}


@app.get("/api/jurisdictions")
def jurisdictions(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    from app.models import Jurisdiction, ZoneDistrict

    rows = db.query(Jurisdiction).order_by(Jurisdiction.name).all()
    output = []
    for row in rows:
        zones = db.query(ZoneDistrict).filter(ZoneDistrict.jurisdiction_id == row.id).all()
        entity = entity_record(row)
        output.append(
            {
                "id": row.id,
                "name": row.name,
                "slug": row.slug,
                "state": row.state,
                "verification": row.verification,
                "entity": entity,
                "zones": [zone.code for zone in zones],
                "code_effective_date": (
                    row.code_effective_date.isoformat() if row.code_effective_date else None
                ),
                "checked_at": row.checked_at.isoformat() if row.checked_at else None,
            }
        )
    return output


@app.post("/api/analyze", response_model=AnalysisResult)
def analyze(
    payload: AnalysisRequest,
    request: Request,
    db: Session = Depends(get_db),
    caller: str = Depends(principal),
    idempotency_key: str | None = Header(default=None),
) -> AnalysisResult:
    if idempotency_key:
        existing = db.query(IdempotencyRecord).filter(IdempotencyRecord.key == idempotency_key).first()
        if existing:
            record = db.query(Analysis).filter(Analysis.id == existing.analysis_id).first()
            if record:
                stored = dict(record.result_json)
                stored["id"] = record.id
                return AnalysisResult(**stored)
            raise HTTPException(status_code=409, detail="Idempotency key conflicts with a missing record")
    result = run(
        db,
        payload,
        principal=caller,
        request_id=getattr(request.state, "request_id", None),
    )
    if idempotency_key:
        db.add(
            IdempotencyRecord(
                key=idempotency_key,
                analysis_id=result.id or 0,
                request_sha256=sha256_text(payload.model_dump_json()),
            )
        )
        db.commit()
    _audit(request, "analysis.created", {"id": result.id, "score": result.scoring.score})
    return result


def _process_batch(job_id: int, requests: list[AnalysisRequest], caller: str) -> None:
    with SessionLocal() as db:
        job = db.query(BatchJob).filter_by(id=job_id).first()
        if job is None:
            return
        job.status = "running"
        db.commit()
        ids: list[int] = []
        errors: list[str] = []
        for index, item in enumerate(requests):
            try:
                result = run(db, item, principal=caller)
                ids.append(result.id or 0)
            except Exception as exc:
                errors.append(f"{index}: {type(exc).__name__}: {exc}")
        job.analysis_ids = ids
        job.errors_json = errors
        job.completed = len(ids)
        job.failed = len(errors)
        job.status = "completed" if not errors else "completed_with_errors"
        db.commit()


@app.post("/api/analyze/batch")
def analyze_batch(
    payload: BatchRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    caller: str = Depends(principal),
) -> dict[str, Any]:
    from app.models import BatchJob

    job = BatchJob(
        status="queued",
        total=len(payload.analyses),
        principal=caller,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    background_tasks.add_task(_process_batch, job.id, payload.analyses, caller)
    return {"job_id": job.id, "status": "queued", "total": job.total}


@app.get("/api/analyze/batch/{job_id}")
def batch_status(job_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    from app.models import BatchJob

    job = db.query(BatchJob).filter(BatchJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Batch job not found")
    return {
        "id": job.id,
        "status": job.status,
        "total": job.total,
        "completed": job.completed,
        "failed": job.failed,
        "analysis_ids": job.analysis_ids,
        "errors": job.errors_json,
    }


def _load_result(analysis_id: int, db: Session) -> AnalysisResult:
    record = db.query(Analysis).filter(Analysis.id == analysis_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Analysis not found")
    payload = dict(record.result_json)
    payload["id"] = record.id
    return AnalysisResult(**payload)


@app.get("/api/analysis/{analysis_id}", response_model=AnalysisResult)
def get_analysis(analysis_id: int, db: Session = Depends(get_db)) -> AnalysisResult:
    return _load_result(analysis_id, db)


@app.get("/api/report/{analysis_id}", response_class=HTMLResponse)
def get_report(analysis_id: int, db: Session = Depends(get_db)) -> str:
    return report_html(_load_result(analysis_id, db))


@app.get("/analysis/{slug}", response_class=HTMLResponse)
def get_web_report(slug: str, db: Session = Depends(get_db)) -> str:
    tail = slug.rsplit("-", 1)[-1]
    if not tail.isdigit():
        raise HTTPException(status_code=404, detail="Analysis not found")
    result = _load_result(int(tail), db)
    return web_html(result, canonical_url(result))


@app.get("/api/facts/{fact_id}")
def get_fact(fact_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    atom = db.query(FactAtom).filter(FactAtom.fact_id == fact_id).first()
    if not atom:
        raise HTTPException(status_code=404, detail="Fact not found")
    return {
        "@context": "https://schema.org",
        "@type": "DefinedTerm",
        "fact_id": atom.fact_id,
        "category": atom.category,
        "name": atom.label,
        "description": atom.value,
        "citation_id": atom.citation_id,
        "permanent_url": atom.permanent_url,
    }


@app.get("/api/calibration")
def calibration(jurisdiction_id: int | None = None, db: Session = Depends(get_db)) -> dict[str, Any]:
    return calibration_report(db, jurisdiction_id).model_dump()


@app.get("/api/audit")
def audit_log(
    limit: int = 100, db: Session = Depends(get_db), _: str = Depends(principal)
) -> list[dict[str, Any]]:
    rows = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(min(limit, 1000)).all()
    return [
        {
            "id": row.id,
            "event": row.event,
            "request_id": row.request_id,
            "principal": row.principal,
            "analysis_id": row.analysis_id,
            "created_at": row.created_at.isoformat(),
            "detail": row.detail_json,
        }
        for row in rows
    ]


@app.get("/api/audit/export")
def audit_export(db: Session = Depends(get_db), _: str = Depends(principal)) -> JSONResponse:
    rows = audit_log(limit=1000, db=db)
    return JSONResponse(
        content=rows,
        headers={"Content-Disposition": "attachment; filename=zoningiq-audit.json"},
    )


@app.post("/api/keys")
def create_key(
    name: str, rate_limit: int = 60, db: Session = Depends(get_db), _: str = Depends(principal)
) -> dict[str, Any]:
    key_id, raw = issue_api_key(db, name, rate_limit)
    return {"id": key_id, "key": raw, "note": "Store this key securely; it is not shown again."}


@app.get("/api/verification-queue")
def verification_queue(db: Session = Depends(get_db), _: str = Depends(principal)) -> list[dict[str, Any]]:
    rows = db.query(VerificationQueue).filter(VerificationQueue.status == "pending").all()
    return [
        {
            "id": row.id,
            "analysis_id": row.analysis_id,
            "jurisdiction_id": row.jurisdiction_id,
            "zone_code": row.zone_code,
            "status": row.status,
        }
        for row in rows
    ]


@app.post("/api/verification-queue/{item_id}/review")
def review_item(
    item_id: int,
    decision: ReviewDecision,
    db: Session = Depends(get_db),
    _: str = Depends(principal),
) -> dict[str, Any]:
    from datetime import datetime

    item = db.query(VerificationQueue).filter(VerificationQueue.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Queue item not found")
    item.status = "reviewed"
    item.decision = decision.decision
    item.reviewer = decision.reviewer
    item.notes = decision.notes
    item.decided_at = datetime.now(UTC)
    db.commit()
    return {"id": item.id, "status": item.status, "decision": item.decision}


@app.post("/api/watchlists")
def create_watchlist(
    payload: WatchlistCreate,
    db: Session = Depends(get_db),
    _: str = Depends(principal),
) -> dict[str, Any]:
    url = validate_webhook_url(payload.webhook_url)
    row = Watchlist(
        owner=payload.owner,
        name=payload.name,
        webhook_url=url,
        email=payload.email,
    )
    db.add(row)
    db.flush()
    db.add(
        WatchTarget(
            watchlist_id=row.id,
            jurisdiction_id=payload.jurisdiction_id,
            zone_code=payload.zone_code,
            intended_use=payload.intended_use,
            apn=payload.apn,
        )
    )
    db.commit()
    return {"id": row.id, "name": row.name, "webhook_url": url}


@app.get("/mcp/tools")
def mcp_tools() -> dict[str, Any]:
    return {
        "tools": [
            {
                "name": "zone_lookup",
                "description": "Resolve jurisdiction and zone for an address or APN.",
                "input": ["address", "city", "state", "apn"],
            },
            {
                "name": "feasibility",
                "description": "Run a full cited feasibility analysis.",
                "input": ["address", "city", "state", "intended_use", "proposed_scope"],
            },
            {
                "name": "law_freshness",
                "description": "List captured_at and checked_at for every statutory rule.",
                "input": [],
            },
        ]
    }


@app.post("/mcp/call/{tool}")
def mcp_call(
    tool: str,
    payload: dict[str, Any],
    db: Session = Depends(get_db),
    caller: str = Depends(principal),
) -> dict[str, Any]:
    if tool == "law_freshness":
        return {"rules": freshness_report(db)}
    if tool in {"zone_lookup", "feasibility"}:
        request = AnalysisRequest(**payload)
        result = run(db, request, principal=caller)
        if tool == "zone_lookup":
            return result.code_resolver.model_dump()
        return result.model_dump()
    raise HTTPException(status_code=404, detail="Unknown MCP tool")
