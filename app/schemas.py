from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Verdict = Literal["fits", "does_not_fit", "needs_variance", "unknown"]
Verification = Literal["verified", "snapshot", "live", "illustrative", "stale_pending_review", "superseded"]
CitationRole = Literal["statute", "ordinance", "parcel", "precedent", "permit", "geocoding", "note"]


def utcnow_iso() -> str:
    return datetime.now(UTC).isoformat()


def _safe_http_url(value: str | None) -> str | None:
    if not value:
        return None
    lowered = value.strip().lower()
    if not (lowered.startswith("https://") or lowered.startswith("http://")):
        return None
    return value


class Citation(BaseModel):
    model_config = ConfigDict(extra="allow")

    citation_id: str
    label: str
    section: str | None = None
    source_url: str | None = None
    effective_date: str | None = None
    effective_date_precision: Literal["day", "month", "year", "unknown"] = "day"
    verification: Verification = "illustrative"
    quote: str | None = None
    quote_exact: str | None = None
    role: CitationRole = "note"
    captured_at: str | None = None
    checked_at: str | None = None
    source_sha256: str | None = None
    superseded_by: str | None = None
    freshness_note: str | None = None

    @field_validator("source_url")
    @classmethod
    def only_http(cls, value: str | None) -> str | None:
        return _safe_http_url(value)


class ScopeInput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    proposed_sf: float | None = Field(default=None, ge=0)
    stories: float | None = Field(default=None, ge=0)
    height_ft: float | None = Field(default=None, ge=0)
    lot_area_sf: float | None = Field(default=None, ge=0)
    lot_width_ft: float | None = Field(default=None, ge=0)
    lot_depth_ft: float | None = Field(default=None, ge=0)
    front_setback_ft: float | None = Field(default=None, ge=0)
    side_setback_ft: float | None = Field(default=None, ge=0)
    rear_setback_ft: float | None = Field(default=None, ge=0)
    existing_primary_sf: float | None = Field(default=None, ge=0)
    total_floor_area_sf: float | None = Field(default=None, ge=0)
    footprint_sf: float | None = Field(default=None, ge=0)
    conversion_in_place: bool = False
    existing_units: int = Field(default=1, ge=0)
    num_detached_adus: int = Field(default=1, ge=0)
    num_converted_adus: int = Field(default=0, ge=0)
    num_jadus: int = Field(default=0, ge=0)
    bedrooms: int | None = Field(default=None, ge=0)
    prevailing_front_setback_ft: float | None = Field(default=None, ge=0)
    impact_fee_per_primary_sf: float | None = Field(default=None, ge=0)
    impact_fee_per_sf: float | None = Field(default=None, ge=0)
    proposed_structure: Literal[
        "detached_adu",
        "attached_adu",
        "addition",
        "duplex",
        "triplex",
        "accessory_structure",
        "home_office",
        "other",
    ] = "other"

    @model_validator(mode="after")
    def area_consistency(self) -> ScopeInput:
        if (
            self.total_floor_area_sf is not None
            and self.footprint_sf is not None
            and self.stories
            and self.stories > 0
        ):
            derived = self.footprint_sf * self.stories
            if abs(derived - self.total_floor_area_sf) > 1e-6:
                raise ValueError("footprint_sf x stories conflicts with total_floor_area_sf")
        return self


class AnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    address: str | None = None
    apn: str | None = None
    city: str | None = None
    state: str | None = None
    intended_use: str = "ADU"
    proposed_scope: ScopeInput | None = None
    agent_claims: str | None = None
    zone_code_override: str | None = None
    jurisdiction: str | None = None
    as_of: str | None = None

    @field_validator("as_of")
    @classmethod
    def valid_as_of(cls, value: str | None) -> str | None:
        if value is None:
            return None
        try:
            datetime.strptime(value, "%Y-%m-%d")
        except ValueError as exc:
            raise ValueError("as_of must be YYYY-MM-DD") from exc
        return value

    @field_validator("agent_claims")
    @classmethod
    def bounded_claims(cls, value: str | None) -> str | None:
        if value and len(value) > 8000:
            raise ValueError("agent_claims exceeds 8000 characters")
        return value


class CodeResolverResult(BaseModel):
    jurisdiction: str | None = None
    jurisdiction_id: int | None = None
    jurisdiction_slug: str | None = None
    zone_code: str | None = None
    zone_name: str | None = None
    zone_category: str | None = None
    ordinance_summary: str | None = None
    effective_date: str | None = None
    geocoding: dict[str, Any] = Field(default_factory=dict)
    parcel_match: dict[str, Any] = Field(default_factory=dict)
    data_gaps: list[str] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)


class UseMatrixRow(BaseModel):
    use: str
    status: Literal["permitted", "conditional", "prohibited", "unknown"]
    code_section: str | None = None
    note: str | None = None
    citation: Citation | None = None


class UseMatrixResult(BaseModel):
    rows: list[UseMatrixRow] = Field(default_factory=list)
    intended_use_status: str = "unknown"
    citations: list[Citation] = Field(default_factory=list)


class GeometryCheck(BaseModel):
    dimension: str
    limit: str
    proposed: str
    verdict: Verdict
    margin: str | None = None
    detail: str | None = None
    citation: Citation | None = None


class GeometryResult(BaseModel):
    overall: Verdict = "unknown"
    checks: list[GeometryCheck] = Field(default_factory=list)
    buildable_envelope: dict[str, Any] = Field(default_factory=dict)
    plain_language: str = ""
    citations: list[Citation] = Field(default_factory=list)


class AduCheck(BaseModel):
    rule: str
    requirement: str
    observed: str
    passed: bool
    detail: str | None = None
    citation: Citation | None = None


class AduResult(BaseModel):
    eligible: bool | None = None
    pathway: str | None = None
    checks: list[AduCheck] = Field(default_factory=list)
    application_killers: list[dict[str, str]] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)


class PrecedentCaseResult(BaseModel):
    case_number: str
    case_type: str
    requested_use: str
    outcome: str
    outcome_class: str = "other"
    decision_year: int | None = None
    summary: str | None = None
    similarity: float = 0.0
    source_url: str | None = None
    verification: Verification = "illustrative"


class PrecedentResult(BaseModel):
    approval_low: float | None = None
    approval_high: float | None = None
    point_estimate: float | None = None
    sample_size: int = 0
    approvals: int = 0
    method: str = ""
    method_version: str = "wilson-unweighted-v2"
    confidence_label: str = "insufficient data"
    cases: list[PrecedentCaseResult] = Field(default_factory=list)
    outcome_classes: dict[str, int] = Field(default_factory=dict)
    brief: str = ""
    citations: list[Citation] = Field(default_factory=list)


class PermitResult(BaseModel):
    permits: list[dict[str, Any]] = Field(default_factory=list)
    total: int = 0
    closed_out: int = 0
    open_or_unknown: int = 0
    note: str = ""
    citations: list[Citation] = Field(default_factory=list)


class ChangeItem(BaseModel):
    title: str
    bill_number: str | None = None
    chapter: str | None = None
    status: str
    changed_on: str | None = None
    effective_on: str | None = None
    summary: str | None = None
    relevance: str = ""
    source_url: str | None = None
    verification: Verification = "illustrative"
    in_effect_on_as_of: bool = False
    citation: Citation | None = None


class ChangeWatcherResult(BaseModel):
    changes: list[ChangeItem] = Field(default_factory=list)
    flagged_count: int = 0
    future_effective_count: int = 0
    citations: list[Citation] = Field(default_factory=list)


class ScoringComponent(BaseModel):
    name: str
    score: float
    weight: float
    note: str | None = None


class ScoringResult(BaseModel):
    score: float
    band_low: float
    band_high: float
    label: str
    components: list[ScoringComponent] = Field(default_factory=list)
    method: str = ""
    band_kind: str = "heuristic confidence band (not a calibrated probability)"


class ClaimCheck(BaseModel):
    claim: str
    assessment: str
    evidence: str | None = None
    citation_id: str | None = None


class OverlayResult(BaseModel):
    overlays: list[dict[str, Any]] = Field(default_factory=list)
    binding_overlay: str | None = None
    note: str = ""
    citations: list[Citation] = Field(default_factory=list)


class StrRule(BaseModel):
    requirement: str
    detail: str
    source_url: str | None = None
    verification: Verification = "snapshot"
    effective_date: str | None = None


class StrResult(BaseModel):
    jurisdiction: str | None = None
    status: Literal["permitted", "conditional", "prohibited", "unknown"] = "unknown"
    note: str = ""
    rules: list[StrRule] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)


class FeeResult(BaseModel):
    total_estimated_fees: float | None = None
    exempt_sf: float = 0.0
    chargeable_sf: float = 0.0
    method: str = ""
    note: str = ""
    citations: list[Citation] = Field(default_factory=list)


class AdUCombinationResult(BaseModel):
    configurations: list[dict[str, Any]] = Field(default_factory=list)
    max_units: int = 0
    note: str = ""
    citations: list[Citation] = Field(default_factory=list)


class CalibrationResult(BaseModel):
    calibrated: bool = False
    held_out_cases: int = 0
    coverage_at_90: float | None = None
    note: str = ""


class FreshnessItem(BaseModel):
    rule_key: str
    section: str
    verification: Verification
    captured_at: str | None = None
    checked_at: str | None = None
    source_sha256: str | None = None
    source_url: str | None = None
    note: str | None = None


class ProvenanceResult(BaseModel):
    citation_count: int = 0
    stale_count: int = 0
    illustrative_count: int = 0
    oldest_checked_at: str | None = None
    freshness: list[FreshnessItem] = Field(default_factory=list)


class AnalysisResult(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: int | None = None
    generated_at: str = Field(default_factory=utcnow_iso)
    as_of: str = ""
    version: str = "2.1.0"
    request: AnalysisRequest
    code_resolver: CodeResolverResult
    use_matrix: UseMatrixResult
    geometry: GeometryResult
    adu: AduResult
    precedent: PrecedentResult
    permit_history: PermitResult
    change_watcher: ChangeWatcherResult
    scoring: ScoringResult
    overlays: OverlayResult = Field(default_factory=OverlayResult)
    fees: FeeResult = Field(default_factory=FeeResult)
    adu_combinations: AdUCombinationResult = Field(default_factory=AdUCombinationResult)
    short_term_rental: StrResult = Field(default_factory=StrResult)
    calibration: CalibrationResult = Field(default_factory=CalibrationResult)
    provenance: ProvenanceResult = Field(default_factory=ProvenanceResult)
    timing: dict[str, float] = Field(default_factory=dict)
    claim_checks: list[ClaimCheck] = Field(default_factory=list)
    buildable_envelope_summary: str = ""
    variance_risk_brief: str = ""
    disclaimers: list[str] = Field(default_factory=list)
    sources: list[Citation] = Field(default_factory=list)
