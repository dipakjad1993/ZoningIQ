from __future__ import annotations

from app.engines.utils import normalize_use
from app.provenance import verification_quality
from app.schemas import AnalysisResult, ScoringComponent, ScoringResult

USE_SCORE = {"permitted": 100.0, "conditional": 65.0, "prohibited": 10.0, "unknown": 40.0}
GEOMETRY_SCORE = {
    "fits": 100.0,
    "needs_variance": 55.0,
    "does_not_fit": 15.0,
    "unknown": 50.0,
}
AUTHORITATIVE_ROLES = {"statute", "ordinance"}
SPREAD_BASE = 6.0
SPREAD_VERIFICATION = 22.0
SPREAD_UNKNOWN_GEOMETRY = 10.0
SPREAD_NO_PRECEDENT = 8.0
SPREAD_PENDING_CHANGE = 6.0
MIN_PRECEDENT_CASES = 3
METHOD_VERSION = "weighted-screening-v3"


def score(result: AnalysisResult) -> ScoringResult:
    candidates: list[tuple[ScoringComponent, float]] = []

    use = USE_SCORE.get(result.use_matrix.intended_use_status, 40.0)
    candidates.append(
        (
            ScoringComponent(
                name="Use permission",
                score=use,
                weight=0.30,
                note=f"Intended use status: {result.use_matrix.intended_use_status}",
            ),
            0.30,
        )
    )

    geometry = GEOMETRY_SCORE.get(result.geometry.overall, 50.0)
    candidates.append(
        (
            ScoringComponent(
                name="Geometric feasibility",
                score=geometry,
                weight=0.30,
                note=f"Overall: {result.geometry.overall}",
            ),
            0.30,
        )
    )

    intent = normalize_use(result.request.intended_use)
    adu_intent = intent in {"accessory_dwelling_unit", "junior_accessory_dwelling_unit"}
    if adu_intent:
        adu = 90.0 if result.adu.eligible is True else 30.0 if result.adu.eligible is False else 50.0
        candidates.append(
            (
                ScoringComponent(
                    name="ADU eligibility (ADU intents only)",
                    score=adu,
                    weight=0.20,
                    note=(
                        "Applies only to ADU/JADU intents."
                        if result.adu.eligible is not None
                        else "No proposed scope; eligibility not tested."
                    ),
                ),
                0.20,
            )
        )

    if result.precedent.sample_size >= MIN_PRECEDENT_CASES and result.precedent.point_estimate is not None:
        precedent = result.precedent.point_estimate * 100
        candidates.append(
            (
                ScoringComponent(
                    name="Local precedent (citable cases only)",
                    score=round(precedent, 1),
                    weight=0.10,
                    note=(
                        f"n={result.precedent.sample_size}; {result.precedent.confidence_label}; "
                        "illustrative cases excluded"
                    ),
                ),
                0.10,
            )
        )

    data_quality, selected = verification_quality(result.sources, AUTHORITATIVE_ROLES)
    candidates.append(
        (
            ScoringComponent(
                name="Authoritative source verification",
                score=round(data_quality * 100, 1),
                weight=0.10,
                note=(
                    f"{len(selected)} statute/ordinance citation(s) counted; illustrative sources score zero"
                ),
            ),
            0.10,
        )
    )

    total_weight = sum(weight for _, weight in candidates) or 1.0
    components: list[ScoringComponent] = []
    for component, base_weight in candidates:
        component.weight = round(base_weight / total_weight, 4)
        components.append(component)

    total = sum(component.score * component.weight for component in components)
    spread = (
        SPREAD_BASE
        + (1 - data_quality) * SPREAD_VERIFICATION
        + (SPREAD_UNKNOWN_GEOMETRY if result.geometry.overall == "unknown" else 0.0)
        + (SPREAD_NO_PRECEDENT if result.precedent.sample_size < MIN_PRECEDENT_CASES else 0.0)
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
        band_kind="heuristic screening band (not a calibrated probability)",
        method=(
            f"{METHOD_VERSION}: weighted screening composite over use permission, "
            "geometry, ADU eligibility (ADU intents only), citable precedent and "
            "authoritative source verification. Weights are renormalised when a "
            "component does not apply. Illustrative precedent never contributes. "
            "The band widens with weaker sources, missing dimensions, thin citable "
            "precedent and future-effective code changes. Constants are not "
            "calibrated against held-out outcomes; this is not an approval probability."
        ),
    )
