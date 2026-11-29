from __future__ import annotations

from datetime import UTC, date, datetime

from sqlalchemy import JSON, Date, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Jurisdiction(Base, TimestampMixin):
    __tablename__ = "jurisdictions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    slug: Mapped[str] = mapped_column(String(180), nullable=False, index=True, unique=True)
    state: Mapped[str] = mapped_column(String(2), nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(24), default="city", nullable=False)
    aliases: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    same_as_url: Mapped[str | None] = mapped_column(Text)
    code_source_url: Mapped[str | None] = mapped_column(Text)
    code_effective_date: Mapped[date | None] = mapped_column(Date)
    code_effective_date_precision: Mapped[str] = mapped_column(String(12), default="unknown", nullable=False)
    verification: Mapped[str] = mapped_column(String(28), default="illustrative", nullable=False)
    captured_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(Text)

    zones: Mapped[list[ZoneDistrict]] = relationship(back_populates="jurisdiction")


class ZoneDistrict(Base, TimestampMixin):
    __tablename__ = "zone_districts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    jurisdiction_id: Mapped[int] = mapped_column(ForeignKey("jurisdictions.id"), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(40), default="residential")
    description: Mapped[str | None] = mapped_column(Text)
    max_far: Mapped[float | None] = mapped_column(Float)
    max_height_ft: Mapped[float | None] = mapped_column(Float)
    max_lot_coverage_pct: Mapped[float | None] = mapped_column(Float)
    front_setback_ft: Mapped[float | None] = mapped_column(Float)
    side_setback_ft: Mapped[float | None] = mapped_column(Float)
    rear_setback_ft: Mapped[float | None] = mapped_column(Float)
    permitted_uses: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    conditional_uses: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    prohibited_uses: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    code_section: Mapped[str | None] = mapped_column(String(120))
    source_url: Mapped[str | None] = mapped_column(Text)
    effective_date: Mapped[date | None] = mapped_column(Date)
    effective_date_precision: Mapped[str] = mapped_column(String(12), default="unknown", nullable=False)
    verification: Mapped[str] = mapped_column(String(28), default="illustrative", nullable=False)
    captured_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    jurisdiction: Mapped[Jurisdiction] = relationship(back_populates="zones")


class Parcel(Base, TimestampMixin):
    __tablename__ = "parcels"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    apn: Mapped[str | None] = mapped_column(String(48), index=True)
    address: Mapped[str | None] = mapped_column(Text)
    city: Mapped[str | None] = mapped_column(String(120))
    state: Mapped[str | None] = mapped_column(String(2))
    jurisdiction_id: Mapped[int | None] = mapped_column(ForeignKey("jurisdictions.id"), index=True)
    zone_code: Mapped[str | None] = mapped_column(String(40))
    lot_area_sf: Mapped[float | None] = mapped_column(Float)
    lot_width_ft: Mapped[float | None] = mapped_column(Float)
    lot_depth_ft: Mapped[float | None] = mapped_column(Float)
    existing_primary_sf: Mapped[float | None] = mapped_column(Float)
    existing_units: Mapped[int] = mapped_column(Integer, default=1)
    transit_distance_miles: Mapped[float | None] = mapped_column(Float)
    in_historic_district: Mapped[int] = mapped_column(Integer, default=0)
    in_coastal_zone: Mapped[int] = mapped_column(Integer, default=0)
    in_floodplain: Mapped[int] = mapped_column(Integer, default=0)
    in_wildfire_zone: Mapped[int] = mapped_column(Integer, default=0)
    in_watershed: Mapped[int] = mapped_column(Integer, default=0)
    has_easement: Mapped[int] = mapped_column(Integer, default=0)
    airport_height_limit_ft: Mapped[float | None] = mapped_column(Float)
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)
    geometry: Mapped[dict | None] = mapped_column(JSON)
    source: Mapped[str | None] = mapped_column(String(120))
    source_url: Mapped[str | None] = mapped_column(Text)
    effective_date: Mapped[date | None] = mapped_column(Date)
    effective_date_precision: Mapped[str] = mapped_column(String(12), default="unknown", nullable=False)
    verification: Mapped[str] = mapped_column(String(28), default="illustrative", nullable=False)
    captured_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    permits: Mapped[list[PermitRecord]] = relationship(back_populates="parcel")


class UseRule(Base, TimestampMixin):
    __tablename__ = "use_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    jurisdiction_id: Mapped[int] = mapped_column(ForeignKey("jurisdictions.id"), nullable=False, index=True)
    zone_code: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    use_name: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    code_section: Mapped[str | None] = mapped_column(String(120))
    source_url: Mapped[str | None] = mapped_column(Text)
    effective_date: Mapped[date | None] = mapped_column(Date)
    effective_date_precision: Mapped[str] = mapped_column(String(12), default="unknown", nullable=False)
    verification: Mapped[str] = mapped_column(String(28), default="illustrative", nullable=False)
    captured_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(Text)


class AduRule(Base, TimestampMixin):
    __tablename__ = "adu_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    jurisdiction_id: Mapped[int] = mapped_column(ForeignKey("jurisdictions.id"), nullable=False, index=True)
    rule_key: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    value_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    state_override: Mapped[int] = mapped_column(Integer, default=1)
    code_section: Mapped[str | None] = mapped_column(String(120))
    source_url: Mapped[str | None] = mapped_column(Text)
    effective_date: Mapped[date | None] = mapped_column(Date)
    effective_date_precision: Mapped[str] = mapped_column(String(12), default="unknown", nullable=False)
    verification: Mapped[str] = mapped_column(String(28), default="verified", nullable=False)
    captured_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PrecedentCase(Base, TimestampMixin):
    __tablename__ = "precedent_cases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    jurisdiction_id: Mapped[int] = mapped_column(ForeignKey("jurisdictions.id"), nullable=False, index=True)
    case_number: Mapped[str] = mapped_column(String(80), nullable=False)
    case_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    requested_use: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    outcome: Mapped[str] = mapped_column(String(48), nullable=False)
    decision_year: Mapped[int | None] = mapped_column(Integer)
    key_factors: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    summary: Mapped[str | None] = mapped_column(Text)
    source_url: Mapped[str | None] = mapped_column(Text)
    verification: Mapped[str] = mapped_column(String(28), default="illustrative", nullable=False)
    captured_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PermitRecord(Base, TimestampMixin):
    __tablename__ = "permit_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    parcel_id: Mapped[int] = mapped_column(ForeignKey("parcels.id"), nullable=False, index=True)
    permit_number: Mapped[str] = mapped_column(String(80), nullable=False)
    permit_type: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(48), nullable=False)
    issued_date: Mapped[date | None] = mapped_column(Date)
    closed_date: Mapped[date | None] = mapped_column(Date)
    valuation: Mapped[float | None] = mapped_column(Float)
    source_url: Mapped[str | None] = mapped_column(Text)
    verification: Mapped[str] = mapped_column(String(28), default="illustrative", nullable=False)
    captured_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    parcel: Mapped[Parcel] = relationship(back_populates="permits")


class OrdinanceChange(Base, TimestampMixin):
    __tablename__ = "ordinance_changes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    jurisdiction_id: Mapped[int] = mapped_column(ForeignKey("jurisdictions.id"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    bill_number: Mapped[str | None] = mapped_column(String(40), index=True)
    chapter: Mapped[str | None] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    changed_on: Mapped[date | None] = mapped_column(Date)
    effective_on: Mapped[date | None] = mapped_column(Date)
    effective_on_precision: Mapped[str] = mapped_column(String(12), default="unknown", nullable=False)
    summary: Mapped[str | None] = mapped_column(Text)
    affects_zones: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    affects_uses: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    source_url: Mapped[str | None] = mapped_column(Text)
    source_sha256: Mapped[str | None] = mapped_column(String(64))
    verification: Mapped[str] = mapped_column(String(28), default="illustrative", nullable=False)
    captured_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Analysis(Base, TimestampMixin):
    __tablename__ = "analyses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str | None] = mapped_column(String(240), index=True)
    request_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    result_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    feasibility_score: Mapped[float | None] = mapped_column(Float)
    confidence_low: Mapped[float | None] = mapped_column(Float)
    confidence_high: Mapped[float | None] = mapped_column(Float)
    as_of: Mapped[str | None] = mapped_column(String(10))
    created_by: Mapped[str | None] = mapped_column(String(120), index=True)
    owner_key_id: Mapped[int | None] = mapped_column(Integer, index=True)


class SourceSnapshot(Base, TimestampMixin):
    __tablename__ = "source_snapshots"
    __table_args__ = (UniqueConstraint("source_url", "content_sha256", name="uq_snapshot_url_sha"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_url: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    rule_key: Mapped[str | None] = mapped_column(String(80), index=True)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    http_status: Mapped[int | None] = mapped_column(Integer)


class LawFreshness(Base, TimestampMixin):
    __tablename__ = "law_freshness"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    rule_key: Mapped[str] = mapped_column(String(80), nullable=False, index=True, unique=True)
    section: Mapped[str] = mapped_column(String(120), nullable=False)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    effective_date: Mapped[date | None] = mapped_column(Date)
    effective_date_precision: Mapped[str] = mapped_column(String(12), default="unknown", nullable=False)
    quote_exact: Mapped[str | None] = mapped_column(Text)
    source_sha256: Mapped[str | None] = mapped_column(String(64))
    quote_sha256: Mapped[str | None] = mapped_column(String(64), index=True)
    raw_sha256: Mapped[str | None] = mapped_column(String(64), index=True)
    raw_text: Mapped[str | None] = mapped_column(Text)
    quote_start: Mapped[int | None] = mapped_column(Integer)
    quote_end: Mapped[int | None] = mapped_column(Integer)
    verification: Mapped[str] = mapped_column(String(28), default="snapshot", nullable=False)
    captured_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviewed_by: Mapped[str | None] = mapped_column(String(120))
    review_decision: Mapped[str | None] = mapped_column(String(48))
    bill: Mapped[str | None] = mapped_column(String(40))
    chapter: Mapped[str | None] = mapped_column(String(80))
    notes: Mapped[str | None] = mapped_column(Text)


class LawChangeEvent(Base, TimestampMixin):
    __tablename__ = "law_change_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    rule_key: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    old_sha256: Mapped[str | None] = mapped_column(String(64))
    new_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    old_quote: Mapped[str | None] = mapped_column(Text)
    new_quote: Mapped[str | None] = mapped_column(Text)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    resolved: Mapped[int] = mapped_column(Integer, default=0)
    notes: Mapped[str | None] = mapped_column(Text)


class ApiKey(Base, TimestampMixin):
    __tablename__ = "api_keys"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    key_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    active: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    rate_limit_per_minute: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    scopes: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class IdempotencyRecord(Base, TimestampMixin):
    __tablename__ = "idempotency_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(160), nullable=False, unique=True, index=True)
    analysis_id: Mapped[int] = mapped_column(Integer, nullable=False)
    request_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    principal: Mapped[str | None] = mapped_column(String(120), index=True)


class GeocodeCache(Base, TimestampMixin):
    __tablename__ = "geocode_cache"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    cache_key: Mapped[str] = mapped_column(String(160), nullable=False, unique=True, index=True)
    payload_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class AuditLog(Base, TimestampMixin):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    event: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    request_id: Mapped[str | None] = mapped_column(String(64), index=True)
    principal: Mapped[str | None] = mapped_column(String(120))
    analysis_id: Mapped[int | None] = mapped_column(Integer, index=True)
    detail_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    prev_hash: Mapped[str | None] = mapped_column(String(64))
    entry_hash: Mapped[str | None] = mapped_column(String(64), index=True)


class VerificationQueue(Base, TimestampMixin):
    __tablename__ = "verification_queue"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    analysis_id: Mapped[int | None] = mapped_column(Integer, index=True)
    jurisdiction_id: Mapped[int | None] = mapped_column(Integer, index=True)
    zone_code: Mapped[str | None] = mapped_column(String(40))
    rule_key: Mapped[str | None] = mapped_column(String(80), index=True)
    law_change_event_id: Mapped[int | None] = mapped_column(Integer, index=True)
    status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False, index=True)
    reviewer: Mapped[str | None] = mapped_column(String(120))
    decision: Mapped[str | None] = mapped_column(String(48))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(Text)


class Watchlist(Base, TimestampMixin):
    __tablename__ = "watchlists"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    webhook_url: Mapped[str | None] = mapped_column(Text)
    email: Mapped[str | None] = mapped_column(String(200))


class WatchTarget(Base, TimestampMixin):
    __tablename__ = "watch_targets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    watchlist_id: Mapped[int] = mapped_column(ForeignKey("watchlists.id"), nullable=False, index=True)
    jurisdiction_id: Mapped[int | None] = mapped_column(Integer, index=True)
    zone_code: Mapped[str | None] = mapped_column(String(40))
    intended_use: Mapped[str | None] = mapped_column(String(120))
    apn: Mapped[str | None] = mapped_column(String(48))


class FactAtom(Base, TimestampMixin):
    __tablename__ = "fact_atoms"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fact_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    analysis_id: Mapped[int | None] = mapped_column(Integer, index=True)
    category: Mapped[str] = mapped_column(String(48), nullable=False)
    label: Mapped[str] = mapped_column(String(240), nullable=False)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    citation_id: Mapped[str | None] = mapped_column(String(64), index=True)
    permanent_url: Mapped[str | None] = mapped_column(Text)


class BatchJob(Base, TimestampMixin):
    __tablename__ = "batch_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    status: Mapped[str] = mapped_column(String(24), default="queued", nullable=False, index=True)
    total: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    analysis_ids: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    errors_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    principal: Mapped[str | None] = mapped_column(String(120))


class CalibrationObservation(Base, TimestampMixin):
    __tablename__ = "calibration_observations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    jurisdiction_id: Mapped[int | None] = mapped_column(Integer, index=True)
    outcome: Mapped[str] = mapped_column(String(48), nullable=False)
    band_low: Mapped[float] = mapped_column(Float, nullable=False)
    band_high: Mapped[float] = mapped_column(Float, nullable=False)
    point_estimate: Mapped[float] = mapped_column(Float, nullable=False)
    actual: Mapped[float] = mapped_column(Float, nullable=False)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
