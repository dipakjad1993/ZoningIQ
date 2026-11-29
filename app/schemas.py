from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

Verdict = Literal["fits", "does_not_fit", "needs_variance", "unknown"]
Verification = Literal["verified", "snapshot", "illustrative", "live"]


class Citation(BaseModel):
    label: str
    section: str | None = None
    source_url: str | None = None
    effective_date: str | None = None
    verification: Verification = "illustrative"
    quote: str | None = None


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
    proposed_structure: Literal[
        "detached_adu", "attached_adu", "addition", "duplex", "triplex",
        "accessory_structure", "home_office", "other",
    ] = "other"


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


class CodeResolverResult(BaseModel):
    jurisdiction: str | None = None
    jurisdiction_id: int | None = None
    zone_code: str | None = None
    zone_name: str | None = None
    zone_category: str | None = None
    ordinance_summary: str | None = None
    effective_date: str | None = None
    geocoding: dict[str, Any] = Field(default_factory=dict)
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
    application_killers: list[str] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)


class PrecedentCaseResult(BaseModel):
    case_number: str
    case_type: str
    requested_use: str
    outcome: str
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
    confidence_label: str = "insufficient data"
    cases: list[PrecedentCaseResult] = Field(default_factory=list)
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
    status: str
    changed_on: str | None = None
    effective_on: str | None = None
    summary: str | None = None
    relevance: str = ""
    source_url: str | None = None
    verification: Verification = "illustrative"


class ChangeWatcherResult(BaseModel):
    changes: list[ChangeItem] = Field(default_factory=list)
    flagged_count: int = 0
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


class ClaimCheck(BaseModel):
    claim: str
    assessment: str
    evidence: str | None = None


class AnalysisResult(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: int | None = None
    generated_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    request: AnalysisRequest
    code_resolver: CodeResolverResult
    use_matrix: UseMatrixResult
    geometry: GeometryResult
    adu: AduResult
    precedent: PrecedentResult
    permit_history: PermitResult
    change_watcher: ChangeWatcherResult
    scoring: ScoringResult
    claim_checks: list[ClaimCheck] = Field(default_factory=list)
    buildable_envelope_summary: str = ""
    variance_risk_brief: str = ""
    disclaimers: list[str] = Field(default_factory=list)
    sources: list[Citation] = Field(default_factory=list)
