from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from app.engines.utils import normalize_use
from app.models import Jurisdiction, OrdinanceChange, ZoneDistrict
from app.provenance import make_citation
from app.schemas import AnalysisRequest, ChangeItem, ChangeWatcherResult


def build(
    db: Session,
    request: AnalysisRequest,
    jurisdiction: Jurisdiction | None,
    zone: ZoneDistrict | None,
    *,
    as_of: str | None = None,
) -> ChangeWatcherResult:
    result = ChangeWatcherResult()
    if not jurisdiction:
        return result

    as_of = as_of or request.as_of
    as_of_date = date.fromisoformat(as_of) if as_of else date.today()
    wanted = normalize_use(request.intended_use)
    changes = db.query(OrdinanceChange).filter(OrdinanceChange.jurisdiction_id == jurisdiction.id).all()
    for change in changes:
        zones = change.affects_zones or []
        uses = [normalize_use(item) for item in (change.affects_uses or [])]
        zone_match = bool(zone and (zone.code in zones or "*" in zones))
        use_match = wanted in uses or "*" in uses
        if not (zone_match or use_match):
            continue
        reasons = []
        if zone_match:
            reasons.append(f"affects district {zone.code if zone else '*'}")
        if use_match:
            reasons.append(f"affects {wanted.replace('_', ' ')}")
        in_effect = bool(change.effective_on is not None and change.effective_on <= as_of_date)
        citation = make_citation(
            label=f"Ordinance watch: {change.title}",
            source_url=change.source_url,
            effective_date=change.effective_on or change.changed_on,
            verification=change.verification,  # type: ignore[arg-type]
            quote=change.summary,
            quote_exact=change.summary,
            role="ordinance",
            source_sha256=change.source_sha256,
            captured_at=(change.captured_at.isoformat() if change.captured_at else None),
            checked_at=change.checked_at.isoformat() if change.checked_at else None,
        )
        result.changes.append(
            ChangeItem(
                title=change.title,
                bill_number=change.bill_number,
                chapter=change.chapter,
                status=change.status,
                changed_on=(change.changed_on.isoformat() if change.changed_on else None),
                effective_on=(change.effective_on.isoformat() if change.effective_on else None),
                summary=change.summary,
                relevance="; ".join(reasons) or "general",
                source_url=change.source_url,
                verification=change.verification,  # type: ignore[arg-type]
                in_effect_on_as_of=in_effect,
                citation=citation,
            )
        )
        result.citations.append(citation)
    result.flagged_count = len(result.changes)
    result.future_effective_count = sum(1 for item in result.changes if not item.in_effect_on_as_of)
    return result
