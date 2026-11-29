from __future__ import annotations

import json
import logging
import queue
import threading
from contextlib import asynccontextmanager
from typing import Any

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import (
    HTMLResponse,
    JSONResponse,
    PlainTextResponse,
    RedirectResponse,
    StreamingResponse,
)
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import __version__
from app.config import ROOT, settings
from app.data.seed import seed_if_empty
from app.db import SessionLocal, get_db, init_db
from app.engines.calibration import report as calibration_report
from app.engines.report import (
    render_docs,
    render_health,
    render_jurisdiction_detail,
    render_jurisdictions,
    render_law_changes,
    render_method,
)
from app.jobs.law_watch import freshness_report, refresh, resolve_change, unresolved_changes
from app.models import (
    Analysis,
    ApiKey,
    AuditLog,
    BatchJob,
    FactAtom,
    IdempotencyRecord,
    VerificationQueue,
    Watchlist,
)
from app.provenance import sha256_text, utcnow
from app.schemas import AnalysisRequest, AnalysisResult
from app.security import (
    audit,
    authenticate,
    issue_api_key,
    record_audit,
    revoke_api_key,
    security_middleware,
    validate_webhook_url,
)
from app.seo import canonical_path, canonical_url, entity_record, json_ld_script, robots_txt, sitemap_xml
from app.services.analysis import AddressMismatchError, report_html, run, web_html

logger = logging.getLogger(__name__)


class BatchRequest(BaseModel):
    analyses: list[AnalysisRequest] = Field(default_factory=list, max_length=100)


class WatchlistCreate(BaseModel):
    owner: str = Field(min_length=1, max_length=160)
    name: str = Field(min_length=1, max_length=160)
    webhook_url: str | None = None
    email: str | None = Field(default=None, max_length=200)
    jurisdiction_id: int | None = None
    zone_code: str | None = Field(default=None, max_length=40)
    intended_use: str | None = Field(default=None, max_length=120)
    apn: str | None = Field(default=None, max_length=48)


class ReviewDecision(BaseModel):
    decision: str = Field(min_length=1, max_length=48)
    reviewer: str = Field(min_length=1, max_length=120)
    notes: str | None = None


class LawRefreshRequest(BaseModel):
    allow_network: bool = True


class KeyIssueRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    rate_limit: int = Field(default=60, ge=1, le=10000)
    scopes: list[str] = Field(default_factory=lambda: ["analyze", "read"])
    expires_in_days: int | None = Field(default=None, ge=1, le=3650)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    init_db()
    with SessionLocal() as db:
        if settings.seed_on_startup:
            seed_if_empty(db)
        if settings.bootstrap_api_key:
            digest = sha256_text(settings.bootstrap_api_key)
            existing = db.query(ApiKey).filter(ApiKey.key_hash == digest).first()
            if existing is None:
                db.add(
                    ApiKey(
                        name="bootstrap-admin",
                        key_hash=digest,
                        active=1,
                        rate_limit_per_minute=settings.rate_limit_per_minute,
                        scopes=["admin", "analyze", "read", "review", "keys", "watch", "jobs"],
                    )
                )
                db.commit()
    yield


app = FastAPI(
    title="ZoningIQ",
    version=__version__,
    description=(
        "Parcel-level zoning and entitlement feasibility with captured, verifiable "
        "provenance. Not real-time; not legal advice."
    ),
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url=None,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["X-API-Key", "X-Request-ID", "Idempotency-Key", "Content-Type"],
)
app.middleware("http")(security_middleware)
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


def _auth(
    request: Request,
    db: Session,
    x_api_key: str | None,
    x_request_id: str | None,
    required_scope: str | None = None,
):
    caller = authenticate(
        db,
        x_api_key,
        x_request_id or "internal",
        client_ip=request.client.host if request.client else None,
        required_scope=required_scope,
    )
    request.state.principal = caller
    return caller


def principal(
    request: Request,
    db: Session = Depends(get_db),
    x_api_key: str | None = Header(default=None),
    x_request_id: str | None = Header(default=None),
) -> str:
    return _auth(request, db, x_api_key, x_request_id).name


def scoped(scope: str):
    def dependency(
        request: Request,
        db: Session = Depends(get_db),
        x_api_key: str | None = Header(default=None),
        x_request_id: str | None = Header(default=None),
    ) -> str:
        return _auth(request, db, x_api_key, x_request_id, scope).name

    return dependency


admin = scoped("admin")
reader = scoped("read")
reviewer = scoped("review")
keys_manager = scoped("keys")
job_runner = scoped("jobs")
watch_manager = scoped("watch")
analyzer = scoped("analyze")


def _caller(request: Request):
    value = getattr(request.state, "principal", None)
    return value


def _audit(request: Request, event: str, detail: dict[str, Any]) -> str:
    from app.security import audit as write_audit

    return write_audit(request, event, detail)


@app.get("/", include_in_schema=False)
def index() -> Any:
    return HTMLResponse((ROOT / "static" / "index.html").read_text(encoding="utf-8"))


@app.get("/console", include_in_schema=False)
def console() -> Any:
    return HTMLResponse((ROOT / "static" / "console.html").read_text(encoding="utf-8"))


@app.get("/robots.txt", include_in_schema=False)
def robots() -> PlainTextResponse:
    return PlainTextResponse(robots_txt())


@app.get("/sitemap.xml", include_in_schema=False)
def sitemap(db: Session = Depends(get_db)) -> PlainTextResponse:
    return PlainTextResponse(sitemap_xml(db), media_type="application/xml")


def _health_payload(db: Session) -> dict[str, Any]:
    freshness = freshness_report(db)
    return {
        "status": "ok",
        "version": __version__,
        "live_geocoding": settings.geocode_enabled,
        "law_freshness": {
            "rules": len(freshness),
            "stale": sum(1 for item in freshness if item["is_stale"]),
            "real_time": False,
            "claim": "captured snapshots with checked_at; never real-time",
        },
    }


@app.get("/api/health")
def health(db: Session = Depends(get_db)) -> dict[str, Any]:
    return _health_payload(db)


@app.get("/health", response_class=HTMLResponse, include_in_schema=False)
def health_page(request: Request, db: Session = Depends(get_db)) -> str:
    return render_health(
        _health_payload(db),
        freshness_report(db),
        getattr(request.state, "csp_nonce", ""),
    )


@app.get("/method", response_class=HTMLResponse, include_in_schema=False)
def method_page(request: Request) -> str:
    return render_method(getattr(request.state, "csp_nonce", ""))


@app.get("/docs", response_class=HTMLResponse, include_in_schema=False)
def docs_page(request: Request) -> str:
    return render_docs(getattr(request.state, "csp_nonce", ""))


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
    _: str = Depends(job_runner),
) -> dict[str, Any]:
    events = refresh(db, allow_network=payload.allow_network)
    _audit(request, "law.refresh", {"events": len(events)})
    return {"events": events}


@app.get("/api/law/changelog")
def law_changelog(db: Session = Depends(get_db)) -> dict[str, Any]:
    return {"changes": unresolved_changes(db)}


@app.get("/law/changes", response_class=HTMLResponse)
def law_changes_page(request: Request, db: Session = Depends(get_db)) -> str:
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
    structured = json_ld_script(
        {
            "@context": "https://schema.org",
            "@type": "Dataset",
            "name": "ZoningIQ California ADU law change register",
            "description": "Captured law changes with effective dates and checked_at timestamps.",
            "url": f"{settings.public_base_url.rstrip('/')}/law/changes",
            "dateModified": next((item["checked_at"] for item in rules if item["checked_at"]), None),
        },
        nonce=getattr(request.state, "csp_nonce", ""),
    )
    return render_law_changes(
        changes,
        rules,
        structured,
        getattr(request.state, "csp_nonce", ""),
        f"{settings.public_base_url.rstrip('/')}/law/changes",
    )


def _load_result(analysis_id: int, db: Session, request: Request | None = None) -> AnalysisResult:
    from app.security import Principal

    record = db.query(Analysis).filter(Analysis.id == analysis_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Analysis not found")
    if request is not None:
        caller = _caller(request)
        is_admin = isinstance(caller, Principal) and caller.has("admin")
        if not is_admin and record.created_by not in (None, "anonymous", getattr(caller, "name", None)):
            raise HTTPException(status_code=404, detail="Analysis not found")
    payload = dict(record.result_json)
    payload["id"] = record.id
    return AnalysisResult(**payload)


@app.get("/api/timeline/{analysis_id}")
def parcel_timeline(
    analysis_id: int,
    request: Request,
    db: Session = Depends(get_db),
    _: str = Depends(reader),
) -> dict[str, Any]:
    result = _load_result(analysis_id, db, request)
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


def _jurisdiction_rows(db: Session) -> list[dict[str, Any]]:
    from app.models import Jurisdiction, ZoneDistrict

    rows = db.query(Jurisdiction).order_by(Jurisdiction.name).all()
    output = []
    for row in rows:
        zones = db.query(ZoneDistrict).filter(ZoneDistrict.jurisdiction_id == row.id).all()
        output.append(
            {
                "id": row.id,
                "name": row.name,
                "slug": row.slug,
                "state": row.state,
                "verification": row.verification,
                "entity": entity_record(row),
                "zones": [zone.code for zone in zones],
                "code_effective_date": (
                    row.code_effective_date.isoformat() if row.code_effective_date else None
                ),
                "checked_at": row.checked_at.isoformat() if row.checked_at else None,
            }
        )
    return output


def _jurisdiction_detail(slug: str, db: Session) -> dict[str, Any]:
    from app.models import Jurisdiction, OrdinanceChange, ZoneDistrict

    row = db.query(Jurisdiction).filter(Jurisdiction.slug == slug).first()
    if not row:
        raise HTTPException(status_code=404, detail="Jurisdiction not found")
    zones = db.query(ZoneDistrict).filter(ZoneDistrict.jurisdiction_id == row.id).all()
    return {
        **entity_record(row),
        "zones": [
            {
                "code": zone.code,
                "name": zone.name,
                "max_far": zone.max_far,
                "max_height_ft": zone.max_height_ft,
                "max_lot_coverage_pct": zone.max_lot_coverage_pct,
                "front_setback_ft": zone.front_setback_ft,
                "side_setback_ft": zone.side_setback_ft,
                "rear_setback_ft": zone.rear_setback_ft,
                "code_section": zone.code_section,
                "source_url": zone.source_url,
                "effective_date": zone.effective_date.isoformat() if zone.effective_date else None,
                "verification": zone.verification,
            }
            for zone in zones
        ],
        "law_changes": [
            {
                "title": change.title,
                "bill_number": change.bill_number,
                "effective_on": change.effective_on.isoformat() if change.effective_on else None,
                "source_url": change.source_url,
                "verification": change.verification,
            }
            for change in db.query(OrdinanceChange).filter(OrdinanceChange.jurisdiction_id == row.id).all()
        ],
    }


@app.get("/jurisdictions", response_class=HTMLResponse, include_in_schema=False)
def jurisdictions_page(request: Request, db: Session = Depends(get_db)) -> str:
    rows = _jurisdiction_rows(db)
    structured = json_ld_script(
        {
            "@context": "https://schema.org",
            "@type": "Dataset",
            "name": "ZoningIQ jurisdiction coverage register",
            "description": "Captured jurisdictions with code effective dates and checked_at timestamps.",
            "url": f"{settings.public_base_url.rstrip('/')}/jurisdictions",
        },
        nonce=getattr(request.state, "csp_nonce", ""),
    )
    return render_jurisdictions(rows, getattr(request.state, "csp_nonce", ""), structured)


@app.get("/jurisdictions/{slug}", response_class=HTMLResponse, include_in_schema=False)
def jurisdiction_page(slug: str, request: Request, db: Session = Depends(get_db)) -> str:
    detail = _jurisdiction_detail(slug, db)
    checked_at = next(
        (row["checked_at"] for row in _jurisdiction_rows(db) if row["slug"] == detail["slug"]),
        None,
    )
    return render_jurisdiction_detail(
        detail,
        detail["zones"],
        detail["law_changes"],
        checked_at,
        getattr(request.state, "csp_nonce", ""),
    )


@app.get("/api/jurisdictions")
def jurisdictions(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    return _jurisdiction_rows(db)


@app.get("/api/jurisdictions/{slug}")
def jurisdiction_detail(slug: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    return _jurisdiction_detail(slug, db)


@app.post("/api/analyze", response_model=AnalysisResult)
def analyze(
    payload: AnalysisRequest,
    request: Request,
    db: Session = Depends(get_db),
    caller: str = Depends(analyzer),
    idempotency_key: str | None = Header(default=None),
) -> AnalysisResult:
    request_hash = sha256_text(payload.model_dump_json())
    if idempotency_key:
        existing = db.query(IdempotencyRecord).filter(IdempotencyRecord.key == idempotency_key).first()
        if existing:
            if existing.request_sha256 != request_hash:
                raise HTTPException(
                    status_code=409, detail="Idempotency key was used with a different request body"
                )
            record = db.query(Analysis).filter(Analysis.id == existing.analysis_id).first()
            if record:
                stored = dict(record.result_json)
                stored["id"] = record.id
                return AnalysisResult(**stored)
            raise HTTPException(status_code=409, detail="Idempotency key conflicts with a missing record")

    try:
        result = run(
            db,
            payload,
            principal=caller,
            request_id=getattr(request.state, "request_id", None),
        )
    except AddressMismatchError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if idempotency_key:
        db.add(
            IdempotencyRecord(
                key=idempotency_key,
                analysis_id=result.id or 0,
                request_sha256=request_hash,
                principal=caller,
            )
        )
        db.commit()
    _audit(request, "analysis.created", {"id": result.id, "score": result.scoring.score})
    return result


@app.post("/api/analyze/stream")
def analyze_stream(
    payload: AnalysisRequest,
    request: Request,
    db: Session = Depends(get_db),
    caller: str = Depends(analyzer),
):
    events: queue.Queue[dict[str, Any]] = queue.Queue()

    def emit(event: str, **data: Any) -> None:
        events.put({"event": event, **data})

    def progress(state: str, name: str, ms: float | None) -> None:
        emit("stage", state=state, name=name, ms=ms)

    def work() -> None:
        try:
            with SessionLocal() as worker_db:
                result = run(
                    worker_db,
                    payload,
                    principal=caller,
                    request_id=getattr(request.state, "request_id", None),
                    progress=progress,
                )
                audit(request, "analysis.stream_created", {"id": result.id, "score": result.scoring.score})
                emit("result", result=json.loads(result.model_dump_json()))
        except Exception as exc:
            logger.warning("Streaming analysis failed: %s: %s", type(exc).__name__, exc)
            emit("error", detail=str(exc)[:300] or type(exc).__name__)
        finally:
            emit("end")

    threading.Thread(target=work, daemon=True, name="zoningiq-stream").start()

    def generator():
        while True:
            try:
                event = events.get(timeout=120)
            except queue.Empty:
                yield 'event: error\ndata: {"detail":"Analysis timed out"}\n\n'
                return
            kind = event.pop("event")
            data = json.dumps(event)
            yield f"event: {kind}\ndata: {data}\n\n"
            if kind == "end":
                return

    return StreamingResponse(
        generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
    )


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
                record_audit(
                    db,
                    "analysis.batch_created",
                    principal=caller,
                    detail={"job_id": job_id, "index": index, "score": result.scoring.score},
                    analysis_id=result.id,
                )
            except Exception as exc:
                logger.warning("Batch analysis %s:%s failed: %s", job_id, index, type(exc).__name__)
                errors.append(f"{index}: analysis could not be completed ({type(exc).__name__})")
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
    caller: str = Depends(analyzer),
) -> dict[str, Any]:
    job = BatchJob(status="queued", total=len(payload.analyses), principal=caller)
    db.add(job)
    db.commit()
    db.refresh(job)
    background_tasks.add_task(_process_batch, job.id, payload.analyses, caller)
    return {"job_id": job.id, "status": "queued", "total": job.total}


@app.get("/api/analyze/batch/{job_id}")
def batch_status(
    job_id: int,
    request: Request,
    db: Session = Depends(get_db),
    _: str = Depends(reader),
) -> dict[str, Any]:
    from app.security import Principal

    job = db.query(BatchJob).filter(BatchJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Batch job not found")
    caller = _caller(request)
    is_admin = isinstance(caller, Principal) and caller.has("admin")
    if not is_admin and job.principal not in (None, "anonymous", getattr(caller, "name", None)):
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


@app.get("/api/analysis/{analysis_id}", response_model=AnalysisResult)
def get_analysis(
    analysis_id: int,
    request: Request,
    db: Session = Depends(get_db),
    _: str = Depends(reader),
) -> AnalysisResult:
    return _load_result(analysis_id, db, request)


@app.get("/api/report/{analysis_id}", response_class=HTMLResponse)
def get_report(
    analysis_id: int,
    request: Request,
    db: Session = Depends(get_db),
    _: str = Depends(reader),
) -> str:
    return report_html(_load_result(analysis_id, db, request), getattr(request.state, "csp_nonce", ""))


@app.get("/analysis/{slug}", response_class=HTMLResponse)
def get_web_report(slug: str, request: Request, db: Session = Depends(get_db)) -> Any:
    tail = slug.rsplit("-", 1)[-1]
    if not tail.isdigit():
        raise HTTPException(status_code=404, detail="Analysis not found")
    result = _load_result(int(tail), db, None)
    expected = canonical_path(result).removeprefix("/analysis/")
    if slug != expected:
        return RedirectResponse(url=f"/{expected}", status_code=301)
    return web_html(result, canonical_url(result), getattr(request.state, "csp_nonce", ""))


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
    limit: int = 100, db: Session = Depends(get_db), _: str = Depends(admin)
) -> list[dict[str, Any]]:
    rows = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(max(1, min(limit, 1000))).all()
    return [
        {
            "id": row.id,
            "event": row.event,
            "request_id": row.request_id,
            "principal": row.principal,
            "analysis_id": row.analysis_id,
            "created_at": row.created_at.isoformat(),
            "detail": row.detail_json,
            "entry_hash": row.entry_hash,
            "prev_hash": row.prev_hash,
        }
        for row in rows
    ]


@app.get("/api/audit/export")
def audit_export(db: Session = Depends(get_db), _: str = Depends(admin)) -> JSONResponse:
    rows = audit_log(limit=1000, db=db)
    return JSONResponse(
        content=rows,
        headers={"Content-Disposition": "attachment; filename=zoningiq-audit.json"},
    )


@app.post("/api/keys")
def create_key(
    payload: KeyIssueRequest, db: Session = Depends(get_db), _: str = Depends(keys_manager)
) -> dict[str, Any]:
    key_id, raw = issue_api_key(db, payload.name, payload.rate_limit, payload.scopes, payload.expires_in_days)
    return {"id": key_id, "key": raw, "note": "Store this key securely; it is not shown again."}


@app.get("/api/keys")
def list_keys(db: Session = Depends(get_db), _: str = Depends(keys_manager)) -> list[dict[str, Any]]:
    return [
        {
            "id": row.id,
            "name": row.name,
            "active": bool(row.active),
            "scopes": row.scopes,
            "rate_limit_per_minute": row.rate_limit_per_minute,
            "expires_at": row.expires_at.isoformat() if row.expires_at else None,
            "revoked_at": row.revoked_at.isoformat() if row.revoked_at else None,
        }
        for row in db.query(ApiKey).order_by(ApiKey.id).all()
    ]


@app.delete("/api/keys/{key_id}")
def delete_key(key_id: int, db: Session = Depends(get_db), _: str = Depends(keys_manager)) -> dict[str, Any]:
    if not revoke_api_key(db, key_id):
        raise HTTPException(status_code=404, detail="API key not found")
    return {"id": key_id, "active": False}


@app.get("/api/verification-queue")
def verification_queue(db: Session = Depends(get_db), _: str = Depends(reviewer)) -> list[dict[str, Any]]:
    rows = db.query(VerificationQueue).filter(VerificationQueue.status == "pending").all()
    return [
        {
            "id": row.id,
            "analysis_id": row.analysis_id,
            "jurisdiction_id": row.jurisdiction_id,
            "zone_code": row.zone_code,
            "rule_key": row.rule_key,
            "law_change_event_id": row.law_change_event_id,
            "status": row.status,
        }
        for row in rows
    ]


@app.post("/api/verification-queue/{item_id}/review")
def review_item(
    item_id: int,
    decision: ReviewDecision,
    db: Session = Depends(get_db),
    _: str = Depends(reviewer),
) -> dict[str, Any]:
    item = db.query(VerificationQueue).filter(VerificationQueue.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Queue item not found")
    if item.rule_key and item.law_change_event_id:
        try:
            return {
                "id": item_id,
                **resolve_change(db, item_id, decision.reviewer, decision.decision, decision.notes),
            }
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    item.status = "reviewed"
    item.decision = decision.decision
    item.reviewer = decision.reviewer
    item.notes = decision.notes
    item.decided_at = utcnow()
    db.commit()
    return {"id": item.id, "status": item.status, "decision": item.decision}


@app.post("/api/watchlists")
def create_watchlist(
    payload: WatchlistCreate,
    db: Session = Depends(get_db),
    caller: str = Depends(watch_manager),
) -> dict[str, Any]:
    from app.models import WatchTarget

    url = validate_webhook_url(payload.webhook_url)
    row = Watchlist(owner=caller, name=payload.name, webhook_url=url, email=payload.email)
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
    request: Request,
    db: Session = Depends(get_db),
    caller: str = Depends(analyzer),
) -> dict[str, Any]:
    if tool == "law_freshness":
        return {"rules": freshness_report(db)}
    if tool in {"zone_lookup", "feasibility"}:
        analysis_request = AnalysisRequest(**payload)
        try:
            result = run(db, analysis_request, principal=caller)
        except AddressMismatchError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        _audit(request, "mcp.analysis", {"tool": tool, "id": result.id, "score": result.scoring.score})
        if tool == "zone_lookup":
            return result.code_resolver.model_dump()
        return result.model_dump()
    raise HTTPException(status_code=404, detail="Unknown MCP tool")
