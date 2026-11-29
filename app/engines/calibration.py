from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import CalibrationObservation
from app.schemas import CalibrationResult

MIN_CALIBRATION_CASES = 10


def report(db: Session, jurisdiction_id: int | None = None) -> CalibrationResult:
    query = db.query(CalibrationObservation)
    if jurisdiction_id is not None:
        query = query.filter(CalibrationObservation.jurisdiction_id == jurisdiction_id)
    rows = query.all()
    if len(rows) < MIN_CALIBRATION_CASES:
        return CalibrationResult(
            calibrated=False,
            held_out_cases=len(rows),
            note=(
                f"Calibration requires at least {MIN_CALIBRATION_CASES} held-out, "
                "sourced observations. All bands remain heuristic and uncalibrated; "
                "do not interpret them as probabilities."
            ),
        )
    if any(
        not (0 <= row.band_low <= row.band_high <= 100)
        or not (0 <= row.actual <= 100)
        or not (0 <= row.point_estimate <= 100)
        for row in rows
    ):
        return CalibrationResult(
            calibrated=False,
            held_out_cases=len(rows),
            note="Held-out observations contain out-of-range values; calibration rejected.",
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
