from __future__ import annotations

from sqlalchemy.orm import Session

from app.engines.utils import normalize_use
from app.models import Jurisdiction, OrdinanceChange, ZoneDistrict
from app.providers.base import citation
from app.schemas import AnalysisRequest, ChangeItem, ChangeWatcherResult


def build(
    db: Session,
    request: AnalysisRequest,
    jurisdiction: Jurisdiction | None,
    zone: ZoneDistrict | None,
) -> ChangeWatcherResult:
    result = ChangeWatcherResult()
    if not jurisdiction:
        return result

    wanted = normalize_use(request.intended_use)
    changes = (
        db.query(OrdinanceChange)
        .filter(OrdinanceChange.jurisdiction_id == jurisdiction.id)
        .all()
    )
    for change in changes:
        zones = change.affects_zones or []
        uses = [normalize_use(u) for u in (change.affects_uses or [])]
        zone_match = bool(zone and (zone.code in zones or "*" in zones))
        use_match = wanted in uses or "*" in uses
        if not (zone_match or use_match):
            continue
        reasons = []
        if zone_match:
            reasons.append(f"affects district {zone.code}")
        if use_match:
            reasons.append(f"affects {wanted.replace('_', ' ')}")
        result.changes.append(
            ChangeItem(
                title=change.title,
                status=change.status,
                changed_on=change.changed_on,
                effective_on=change.effective_on,
                summary=change.summary,
                relevance="; ".join(reasons) or "general",
                source_url=change.source_url,
                verification=change.verification,  # type: ignore[arg-type]
            )
        )
        result.citations.append(
            citation(
                label=f"Ordinance watch: {change.title}",
                source_url=change.source_url,
                effective_date=change.effective_on or change.changed_on,
                verification=change.verification,
                quote=change.summary,
            )
        )
    result.flagged_count = len(result.changes)
    return result
