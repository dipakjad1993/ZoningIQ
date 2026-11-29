from __future__ import annotations

from app.provenance import verification_quality
from app.schemas import AnalysisResult, ScoringComponent, ScoringResult

USE_SCORE = {"permitted": 100.0, "conditional": 65.0, "prohibited": 10.0, "unknown": 40.0}
GEOMETRY_SCORE = {
    "fits": 100.0,
    "needs_variance": 55.0,
    "does_not_fit": 15.0,
    "unknown": 50.0,
}
STATUTORY_ROLES = {"statute", "ordinance", "parcel", "geocoding", "permit", "note"}
SPREAD_BASE = 6.0
SPREAD_VERIFICATION = 22.0
SPREAD_UNKNOWN_GEOMETRY = 10.0
SPREAD_NO_PRECEDENT = 8.0
SPREAD_PENDING_CHANGE = 6.0


def score(result: AnalysisResult) -> ScoringResult:
    components: list[ScoringComponent] = []

    use = USE_SCORE.get(result.use_matrix.intended_use_status, 40.0)
    components.append(
        ScoringComponent(
            name="Use permission",
            score=use,
            weight=0.30,
            note=f"Intended use status: {result.use_matrix.intended_use_status}",
        )
    )

    geometry = GEOMETRY_SCORE.get(result.geometry.overall, 50.0)
    components.append(
        ScoringComponent(
            name="Geometric feasibility",
            score=geometry,
            weight=0.30,
            note=f"Overall: {result.geometry.overall}",
        )
    )

    adu = 90.0 if result.adu.eligible is True else 30.0 if result.adu.eligible is False else 50.0
    components.append(ScoringComponent(name="Use-specific eligibility", score=adu, weight=0.20))

    precedent = (result.precedent.point_estimate or 0.5) * 100 if result.precedent.sample_size else 50.0
    components.append(
        ScoringComponent(
            name="Local precedent",
            score=precedent,
            weight=0.10,
            note=(
                f"n={result.precedent.sample_size}; {result.precedent.confidence_label}; "
                "heuristic, not calibrated"
            ),
        )
    )

    data_quality, selected = verification_quality(result.sources, STATUTORY_ROLES)
    components.append(
        ScoringComponent(
            name="Source verification",
            score=round(data_quality * 100, 1),
            weight=0.10,
            note=(
                f"{len(selected)} authoritative source(s) counted; precedent citations "
                "excluded to prevent illustrative volume from dominating"
            ),
        )
    )

    total = sum(component.score * component.weight for component in components)
    spread = (
        SPREAD_BASE
        + (1 - data_quality) * SPREAD_VERIFICATION
        + (SPREAD_UNKNOWN_GEOMETRY if result.geometry.overall == "unknown" else 0.0)
        + (SPREAD_NO_PRECEDENT if not result.precedent.sample_size else 0.0)
        + (SPREAD_PENDING_CHANGE if result.change_watcher.future_effective_count else 0.0)
    )
    band_low = round(max(0.0, total - spread), 1)
    band_high = round(min(100.0, total + spread), 1)
    label = "strong" if total >= 80 else "moderate" if total >= 60 else "weak" if total >= 40 else "poor"
    return ScoringResult(
        score=round(total, 1),
        band_low=band_low,
        band_high=band_high,
        label=label,
        components=components,
        method=(
            "Heuristic weighted composite: use permission 30%, geometry 30%, "
            "use-specific eligibility 20%, local precedent 10%, authoritative source "
            "verification 10%. Precedent citations are excluded from the verification "
            "component. The band widens with weaker sources, missing dimensional data, "
            "thin precedent and future-effective code changes. Constants are not "
            "calibrated against held-out outcomes."
        ),
    )
