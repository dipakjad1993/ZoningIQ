from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from app import __version__
from app.config import ROOT, settings
from app.data.seed import seed_if_empty
from app.db import SessionLocal, get_db, init_db
from app.models import Analysis, Jurisdiction, ZoneDistrict
from app.schemas import AnalysisRequest, AnalysisResult
from app.services.analysis import report_html, run


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    with SessionLocal() as db:
        seed_if_empty(db)
    yield


app = FastAPI(
    title="ZoningIQ",
    version=__version__,
    description="Parcel-level zoning and entitlement feasibility checker.",
    lifespan=lifespan,
)
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(ROOT / "static" / "index.html")


@app.get("/api/health")
def health() -> dict[str, object]:
    return {
        "status": "ok",
        "version": __version__,
        "database": settings.database_url,
        "live_geocoding": settings.geocode_enabled,
    }


@app.get("/api/jurisdictions")
def jurisdictions(db: Session = Depends(get_db)) -> list[dict[str, object]]:
    rows = db.query(Jurisdiction).order_by(Jurisdiction.name).all()
    output = []
    for row in rows:
        zones = (
            db.query(ZoneDistrict)
            .filter(ZoneDistrict.jurisdiction_id == row.id)
            .all()
        )
        output.append(
            {
                "id": row.id,
                "name": row.name,
                "state": row.state,
                "verification": row.verification,
                "zones": [z.code for z in zones],
                "code_effective_date": row.code_effective_date,
            }
        )
    return output


@app.post("/api/analyze", response_model=AnalysisResult)
def analyze(request: AnalysisRequest, db: Session = Depends(get_db)) -> AnalysisResult:
    return run(db, request)


@app.get("/api/analysis/{analysis_id}", response_model=AnalysisResult)
def get_analysis(analysis_id: int, db: Session = Depends(get_db)) -> AnalysisResult:
    record = db.query(Analysis).filter(Analysis.id == analysis_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Analysis not found")
    payload = record.result_json
    payload["id"] = record.id
    return AnalysisResult(**payload)


@app.get("/api/report/{analysis_id}", response_class=HTMLResponse)
def get_report(analysis_id: int, db: Session = Depends(get_db)) -> str:
    payload = get_analysis(analysis_id, db)
    return report_html(payload)

