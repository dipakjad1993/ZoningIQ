from __future__ import annotations

from typing import cast

from sqlalchemy.orm import Session

from app.engines.utils import norm
from app.geo import match_jurisdiction_by_norm, match_parcel_by_point
from app.models import Jurisdiction, Parcel, ZoneDistrict
from app.provenance import make_citation
from app.providers.geocoding import geocoder
from app.schemas import AnalysisRequest, CodeResolverResult, Verification


def match_jurisdiction(db: Session, request: AnalysisRequest, geocode: dict) -> Jurisdiction | None:
    candidates: list[str | None] = [
        request.jurisdiction,
        request.city,
        geocode.get("place"),
        geocode.get("county"),
    ]
    if request.state:
        jurisdictions = db.query(Jurisdiction).filter(Jurisdiction.state == request.state.upper()).all()
    else:
        jurisdictions = db.query(Jurisdiction).all()
    return match_jurisdiction_by_norm(candidates, jurisdictions)


def match_parcel(
    db: Session, jurisdiction: Jurisdiction, request: AnalysisRequest, geocode: dict
) -> tuple[Parcel | None, dict]:
    candidates = [request.apn, request.address]
    for candidate in candidates:
        key = norm(candidate)
        if not key:
            continue
        parcels = db.query(Parcel).filter(Parcel.jurisdiction_id == jurisdiction.id).all()
        for candidate_parcel in parcels:
            values = [candidate_parcel.apn, candidate_parcel.address]
            if any(key == norm(value) or key in norm(value) for value in values if value):
                return candidate_parcel, {
                    "method": "apn_or_address",
                    "confidence": 0.85,
                    "note": (
                        "String match. Confirm against the assessor parcel map; "
                        "common names can produce false positives."
                    ),
                }

    parcels = db.query(Parcel).filter(Parcel.jurisdiction_id == jurisdiction.id).all()
    matched, detail = match_parcel_by_point(parcels, geocode.get("latitude"), geocode.get("longitude"))
    parcel: Parcel | None = matched
    if parcel is not None:
        return parcel, detail
    return None, {
        "method": "none",
        "confidence": 0.0,
        "note": "No parcel matched by APN, address or geometry.",
    }


def resolve(
    db: Session, request: AnalysisRequest
) -> tuple[CodeResolverResult, Jurisdiction | None, ZoneDistrict | None, Parcel | None, dict]:
    geocode = geocoder.geocode(request.address, request.city, request.state, db=db)
    result = CodeResolverResult(geocoding=geocode)

    jurisdiction = match_jurisdiction(db, request, geocode)
    if not jurisdiction:
        result.data_gaps.append(
            "No supported jurisdiction matched this address. Zoning data is "
            "jurisdiction-specific; add a verified local provider for this place "
            "before relying on any output."
        )
        result.ordinance_summary = "Zoning not resolved. The tool never infers zoning from coordinates."
        return result, None, None, None, geocode

    result.jurisdiction = jurisdiction.name
    result.jurisdiction_id = jurisdiction.id
    result.jurisdiction_slug = jurisdiction.slug
    result.citations.append(
        make_citation(
            label=f"{jurisdiction.name} code source",
            section=jurisdiction.code_section if hasattr(jurisdiction, "code_section") else None,
            source_url=jurisdiction.code_source_url,
            effective_date=jurisdiction.code_effective_date,
            verification=cast(Verification, jurisdiction.verification),
            quote=jurisdiction.notes,
            role="ordinance",
            captured_at=jurisdiction.captured_at.isoformat() if jurisdiction.captured_at else None,
            checked_at=jurisdiction.checked_at.isoformat() if jurisdiction.checked_at else None,
        )
    )

    parcel, match_detail = match_parcel(db, jurisdiction, request, geocode)
    result.parcel_match = match_detail
    zone: ZoneDistrict | None = None
    if request.zone_code_override:
        zone = (
            db.query(ZoneDistrict)
            .filter(
                ZoneDistrict.jurisdiction_id == jurisdiction.id,
                ZoneDistrict.code == request.zone_code_override.upper(),
            )
            .first()
        )
        if not zone:
            result.data_gaps.append(
                f"Zone override {request.zone_code_override!r} is not in the {jurisdiction.name} dataset."
            )
    if zone is None and parcel and parcel.zone_code:
        zone = (
            db.query(ZoneDistrict)
            .filter(
                ZoneDistrict.jurisdiction_id == jurisdiction.id,
                ZoneDistrict.code == parcel.zone_code,
            )
            .first()
        )
    if zone is None:
        zones = db.query(ZoneDistrict).filter(ZoneDistrict.jurisdiction_id == jurisdiction.id).all()
        if len(zones) == 1:
            zone = zones[0]
            result.data_gaps.append(
                "Parcel-level zone was not verified; the jurisdiction's only "
                "loaded district was used as a baseline. Confirm with the local "
                "zoning map before relying on this."
            )
        elif len(zones) > 1:
            result.data_gaps.append(
                "Multiple districts exist in this jurisdiction and no parcel-level "
                "zone match was found. Supply zone_code_override or a seeded APN."
            )

    if not zone:
        result.data_gaps.append("No zoning district could be resolved.")
        return result, jurisdiction, None, parcel, geocode

    result.zone_code = zone.code
    result.zone_name = zone.name
    result.zone_category = zone.category
    result.effective_date = zone.effective_date.isoformat() if zone.effective_date else None
    result.ordinance_summary = zone.description or zone.name
    result.citations.append(
        make_citation(
            label=f"Zoning district {zone.code}",
            section=zone.code_section,
            source_url=zone.source_url,
            effective_date=zone.effective_date,
            verification=cast(Verification, zone.verification),
            role="ordinance",
            captured_at=zone.captured_at.isoformat() if zone.captured_at else None,
            checked_at=zone.checked_at.isoformat() if zone.checked_at else None,
        )
    )
    if parcel and parcel.effective_date:
        result.citations.append(
            make_citation(
                label=f"Parcel record {parcel.apn or parcel.address}",
                source_url=parcel.source_url,
                effective_date=parcel.effective_date,
                verification=cast(Verification, parcel.verification),
                role="parcel",
                captured_at=parcel.captured_at.isoformat() if parcel.captured_at else None,
                checked_at=parcel.checked_at.isoformat() if parcel.checked_at else None,
            )
        )
    if not geocode.get("ok"):
        result.data_gaps.append(
            f"Live geocoding unavailable ({geocode.get('error')}); jurisdiction "
            "resolution relied on the submitted city/state text only."
        )
    return result, jurisdiction, zone, parcel, geocode
