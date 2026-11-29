from __future__ import annotations

from sqlalchemy.orm import Session

from app.engines.utils import citation_from_row, norm
from app.models import Jurisdiction, Parcel, ZoneDistrict
from app.providers.base import citation
from app.providers.geocoding import geocoder
from app.schemas import AnalysisRequest, CodeResolverResult


def match_jurisdiction(
    db: Session, request: AnalysisRequest, geocode: dict
) -> Jurisdiction | None:
    candidates = [
        request.jurisdiction,
        request.city,
        geocode.get("place"),
        geocode.get("county"),
    ]
    if request.state:
        state = request.state.upper()
        jurisdictions = (
            db.query(Jurisdiction).filter(Jurisdiction.state == state).all()
        )
    else:
        jurisdictions = db.query(Jurisdiction).all()

    for candidate in candidates:
        key = norm(candidate)
        if not key:
            continue
        for jurisdiction in jurisdictions:
            names = [jurisdiction.name, *jurisdiction.aliases]
            if any(key == norm(name) or key in norm(name) for name in names):
                return jurisdiction
    return None


def match_parcel(
    db: Session, jurisdiction: Jurisdiction, request: AnalysisRequest
) -> Parcel | None:
    candidates = [request.apn, request.address]
    for candidate in candidates:
        key = norm(candidate)
        if not key:
            continue
        parcels = (
            db.query(Parcel).filter(Parcel.jurisdiction_id == jurisdiction.id).all()
        )
        for parcel in parcels:
            values = [parcel.apn, parcel.address]
            if any(key == norm(v) or key in norm(v) for v in values if v):
                return parcel
    return None


def resolve(
    db: Session, request: AnalysisRequest
) -> tuple[CodeResolverResult, Jurisdiction | None, ZoneDistrict | None, Parcel | None, dict]:
    geocode = geocoder.geocode(request.address, request.city, request.state)
    result = CodeResolverResult(geocoding=geocode)

    jurisdiction = match_jurisdiction(db, request, geocode)
    if not jurisdiction:
        result.data_gaps.append(
            "No supported jurisdiction matched this address. Zoning data is "
            "jurisdiction-specific; add a verified local provider for this place "
            "before relying on any output."
        )
        result.ordinance_summary = (
            "Zoning not resolved. The tool never guesses zoning from coordinates."
        )
        return result, None, None, None, geocode

    result.jurisdiction = jurisdiction.name
    result.jurisdiction_id = jurisdiction.id
    result.citations.append(
        citation(
            label=f"{jurisdiction.name} code source",
            source_url=jurisdiction.code_source_url,
            effective_date=jurisdiction.code_effective_date,
            verification=jurisdiction.verification,
            quote=jurisdiction.notes,
        )
    )

    parcel = match_parcel(db, jurisdiction, request)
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
                f"Zone override {request.zone_code_override!r} is not in the "
                f"{jurisdiction.name} dataset."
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
        zones = (
            db.query(ZoneDistrict)
            .filter(ZoneDistrict.jurisdiction_id == jurisdiction.id)
            .all()
        )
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
    result.effective_date = zone.effective_date
    result.ordinance_summary = zone.description or zone.name
    result.citations.append(citation_from_row(zone, f"Zoning district {zone.code}"))
    if parcel and parcel.effective_date:
        result.citations.append(
            citation(
                label=f"Parcel record {parcel.apn or parcel.address}",
                source_url=parcel.source_url,
                effective_date=parcel.effective_date,
                verification=parcel.verification,
            )
        )
    if not geocode.get("ok"):
        result.data_gaps.append(
            f"Live geocoding unavailable ({geocode.get('error')}); jurisdiction "
            "resolution relied on the submitted city/state text only."
        )
    return result, jurisdiction, zone, parcel, geocode
