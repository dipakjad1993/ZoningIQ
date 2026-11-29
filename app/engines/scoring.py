from __future__ import annotations

from app.schemas import (
    AnalysisResult,
    ScoringComponent,
    ScoringResult,
    Verification,
)

USE_SCORE = {"permitted": 100.0, "conditional": 65.0, "prohibited": 10.0, "unknown": 40.0}
GEOMETRY_SCORE = {
    "fits": 100.0,
    "needs_variance": 55.0,
    "does_not_fit": 15.0,
    "unknown": 50.0,
}
VERIFICATION_SCORE: dict[str, float] = {
    "verified": 1.0,
    "live": 1.0,
    "snapshot": 0.7,
    "illustrative": 0.5,
}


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
    components.append(
        ScoringComponent(name="Use-specific eligibility", score=adu, weight=0.20)
    )

    precedent = (
        (result.precedent.point_estimate or 0.5) * 100
        if result.precedent.sample_size
        else 50.0
    )
    components.append(
        ScoringComponent(
            name="Local precedent",
            score=precedent,
            weight=0.10,
            note=f"n={result.precedent.sample_size}; {result.precedent.confidence_label}",
        )
    )

    verifications: list[Verification] = [c.verification for c in result.sources]
    data_quality = (
        sum(VERIFICATION_SCORE.get(v, 0.5) for v in verifications) / len(verifications)
        if verifications
        else 0.5
    )
    components.append(
        ScoringComponent(
            name="Source verification",
            score=data_quality * 100,
            weight=0.10,
            note=f"{len(verifications)} cited source(s)",
        )
    )

    total = sum(c.score * c.weight for c in components)
    spread = (
        6
        + (1 - data_quality) * 22
        + (10 if result.geometry.overall == "unknown" else 0)
        + (8 if not result.precedent.sample_size else 0)
        + (6 if result.change_watcher.flagged_count else 0)
    )
    band_low = round(max(0.0, total - spread), 1)
    band_high = round(min(100.0, total + spread), 1)
    label = (
        "strong" if total >= 80 else "moderate" if total >= 60 else "weak" if total >= 40 else "poor"
    )
    return ScoringResult(
        score=round(total, 1),
        band_low=band_low,
        band_high=band_high,
        label=label,
        components=components,
        method=(
            "Weighted composite of use permission (30%), geometry (30%), "
            "use-specific eligibility (20%), local precedent (10%), and source "
            "verification (10%). The band widens with unverified sources, missing "
            "dimensional data, thin precedent samples, and pending code changes."
        ),
    )
