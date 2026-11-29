from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class Jurisdiction(Base, TimestampMixin):
    __tablename__ = "jurisdictions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    state: Mapped[str] = mapped_column(String(2), nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(24), default="city", nullable=False)
    aliases: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    code_source_url: Mapped[str | None] = mapped_column(Text)
    code_effective_date: Mapped[str | None] = mapped_column(String(32))
    verification: Mapped[str] = mapped_column(
        String(24), default="illustrative", nullable=False
    )
    notes: Mapped[str | None] = mapped_column(Text)

    zones: Mapped[list[ZoneDistrict]] = relationship(back_populates="jurisdiction")


class ZoneDistrict(Base, TimestampMixin):
    __tablename__ = "zone_districts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    jurisdiction_id: Mapped[int] = mapped_column(
        ForeignKey("jurisdictions.id"), nullable=False, index=True
    )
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
    effective_date: Mapped[str | None] = mapped_column(String(32))
    verification: Mapped[str] = mapped_column(
        String(24), default="illustrative", nullable=False
    )

    jurisdiction: Mapped[Jurisdiction] = relationship(back_populates="zones")


class Parcel(Base, TimestampMixin):
    __tablename__ = "parcels"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    apn: Mapped[str | None] = mapped_column(String(48), index=True)
    address: Mapped[str | None] = mapped_column(Text)
    city: Mapped[str | None] = mapped_column(String(120))
    state: Mapped[str | None] = mapped_column(String(2))
    jurisdiction_id: Mapped[int | None] = mapped_column(
        ForeignKey("jurisdictions.id"), index=True
    )
    zone_code: Mapped[str | None] = mapped_column(String(40))
    lot_area_sf: Mapped[float | None] = mapped_column(Float)
    lot_width_ft: Mapped[float | None] = mapped_column(Float)
    lot_depth_ft: Mapped[float | None] = mapped_column(Float)
    existing_primary_sf: Mapped[float | None] = mapped_column(Float)
    existing_units: Mapped[int] = mapped_column(Integer, default=1)
    transit_distance_miles: Mapped[float | None] = mapped_column(Float)
    in_historic_district: Mapped[int] = mapped_column(Integer, default=0)
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)
    source: Mapped[str | None] = mapped_column(String(120))
    source_url: Mapped[str | None] = mapped_column(Text)
    effective_date: Mapped[str | None] = mapped_column(String(32))
    verification: Mapped[str] = mapped_column(
        String(24), default="illustrative", nullable=False
    )

    permits: Mapped[list[PermitRecord]] = relationship(back_populates="parcel")


class UseRule(Base, TimestampMixin):
    __tablename__ = "use_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    jurisdiction_id: Mapped[int] = mapped_column(
        ForeignKey("jurisdictions.id"), nullable=False, index=True
    )
    zone_code: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    use_name: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    code_section: Mapped[str | None] = mapped_column(String(120))
    source_url: Mapped[str | None] = mapped_column(Text)
    effective_date: Mapped[str | None] = mapped_column(String(32))
    verification: Mapped[str] = mapped_column(
        String(24), default="illustrative", nullable=False
    )
    notes: Mapped[str | None] = mapped_column(Text)


class AduRule(Base, TimestampMixin):
    __tablename__ = "adu_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    jurisdiction_id: Mapped[int] = mapped_column(
        ForeignKey("jurisdictions.id"), nullable=False, index=True
    )
    rule_key: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    value_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    state_override: Mapped[int] = mapped_column(Integer, default=1)
    code_section: Mapped[str | None] = mapped_column(String(120))
    source_url: Mapped[str | None] = mapped_column(Text)
    effective_date: Mapped[str | None] = mapped_column(String(32))
    verification: Mapped[str] = mapped_column(
        String(24), default="verified", nullable=False
    )


class PrecedentCase(Base, TimestampMixin):
    __tablename__ = "precedent_cases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    jurisdiction_id: Mapped[int] = mapped_column(
        ForeignKey("jurisdictions.id"), nullable=False, index=True
    )
    case_number: Mapped[str] = mapped_column(String(80), nullable=False)
    case_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    requested_use: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    outcome: Mapped[str] = mapped_column(String(48), nullable=False)
    decision_year: Mapped[int | None] = mapped_column(Integer)
    key_factors: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    summary: Mapped[str | None] = mapped_column(Text)
    source_url: Mapped[str | None] = mapped_column(Text)
    verification: Mapped[str] = mapped_column(
        String(24), default="illustrative", nullable=False
    )


class PermitRecord(Base, TimestampMixin):
    __tablename__ = "permit_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    parcel_id: Mapped[int] = mapped_column(
        ForeignKey("parcels.id"), nullable=False, index=True
    )
    permit_number: Mapped[str] = mapped_column(String(80), nullable=False)
    permit_type: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(48), nullable=False)
    issued_date: Mapped[str | None] = mapped_column(String(32))
    closed_date: Mapped[str | None] = mapped_column(String(32))
    valuation: Mapped[float | None] = mapped_column(Float)
    source_url: Mapped[str | None] = mapped_column(Text)
    verification: Mapped[str] = mapped_column(
        String(24), default="illustrative", nullable=False
    )

    parcel: Mapped[Parcel] = relationship(back_populates="permits")


class OrdinanceChange(Base, TimestampMixin):
    __tablename__ = "ordinance_changes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    jurisdiction_id: Mapped[int] = mapped_column(
        ForeignKey("jurisdictions.id"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    changed_on: Mapped[str | None] = mapped_column(String(32))
    effective_on: Mapped[str | None] = mapped_column(String(32))
    summary: Mapped[str | None] = mapped_column(Text)
    affects_zones: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    affects_uses: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    source_url: Mapped[str | None] = mapped_column(Text)
    verification: Mapped[str] = mapped_column(
        String(24), default="illustrative", nullable=False
    )


class Analysis(Base, TimestampMixin):
    __tablename__ = "analyses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    request_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    result_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    feasibility_score: Mapped[float | None] = mapped_column(Float)
    confidence_low: Mapped[float | None] = mapped_column(Float)
    confidence_high: Mapped[float | None] = mapped_column(Float)
