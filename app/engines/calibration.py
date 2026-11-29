from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import CalibrationObservation
from app.schemas import CalibrationResult


def report(db: Session, jurisdiction_id: int | None = None) -> CalibrationResult:
    query = db.query(CalibrationObservation)
    if jurisdiction_id is not None:
        query = query.filter(CalibrationObservation.jurisdiction_id == jurisdiction_id)
    rows = query.all()
    if not rows:
        return CalibrationResult(
            calibrated=False,
            held_out_cases=0,
            note=(
                "No held-out observations are loaded. All bands are heuristic and "
                "uncalibrated; do not interpret them as probabilities."
            ),
        )
    covered = sum(1 for row in rows if row.band_low <= row.actual <= row.band_high)
    return CalibrationResult(
        calibrated=True,
        held_out_cases=len(rows),
        coverage_at_90=round(covered / len(rows), 3),
        note=(
            "Empirical coverage of the stated band on held-out observations. "
            "A calibrated 90% band should contain roughly 90% of outcomes. "
            "Interpret with the sample size shown."
        ),
    )
