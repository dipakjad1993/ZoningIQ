from __future__ import annotations

from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.law_registry import LAW_RULES, seed_law_freshness
from app.models import LawChangeEvent, LawFreshness, SourceSnapshot, Watchlist, WatchTarget
from app.provenance import sha256_text, utcnow


def fetch_source(url: str) -> tuple[str, str, int]:
    response = httpx.get(
        url,
        timeout=settings.request_timeout_s,
        headers={"User-Agent": "ZoningIQ/2.0 (law freshness verification)"},
        follow_redirects=True,
    )
    response.raise_for_status()
    return sha256_text(response.text), response.text, response.status_code


def refresh(db: Session, allow_network: bool = True) -> list[dict[str, Any]]:
    seed_law_freshness(db)
    events: list[dict[str, Any]] = []
    for key, rule in LAW_RULES.items():
        row = db.query(LawFreshness).filter(LawFreshness.rule_key == key).first()
        if row is None:
            continue
        try:
            if allow_network:
                new_sha, raw, status = fetch_source(rule.url)
                db.add(
                    SourceSnapshot(
                        source_url=rule.url,
                        rule_key=key,
                        content_sha256=new_sha,
                        raw_text=raw,
                        http_status=status,
                    )
                )
            else:
                new_sha, status = sha256_text(rule.exact_quote), 200
            changed = row.source_sha256 is not None and new_sha != row.source_sha256
            if changed:
                db.add(
                    LawChangeEvent(
                        rule_key=key,
                        old_sha256=row.source_sha256,
                        new_sha256=new_sha,
                        notes="Source text changed; verification downgraded pending human review.",
                    )
                )
                row.verification = "stale_pending_review"
                row.notes = (
                    "Source text differed from the captured snapshot. "
                    "Human re-verification required before this rule can be marked verified."
                )
                events.append(
                    {
                        "rule_key": key,
                        "section": row.section,
                        "status": "changed",
                        "old_sha256": row.source_sha256,
                        "new_sha256": new_sha,
                    }
                )
            else:
                row.source_sha256 = row.source_sha256 or new_sha
                events.append({"rule_key": key, "section": row.section, "status": "unchanged"})
            row.checked_at = utcnow()
            if row.captured_at is None:
                row.captured_at = row.checked_at
        except Exception as exc:
            row.checked_at = utcnow()
            row.notes = f"Freshness check failed: {type(exc).__name__}: {exc}"
            events.append({"rule_key": key, "section": row.section, "status": "fetch_failed"})
    db.commit()
    dispatch_alerts(db, events)
    return events


def dispatch_alerts(db: Session, events: list[dict[str, Any]]) -> int:
    changed = [e for e in events if e.get("status") == "changed"]
    if not changed:
        return 0
    sent = 0
    targets = db.query(WatchTarget).all()
    for target in targets:
        watchlist = db.query(Watchlist).filter(Watchlist.id == target.watchlist_id).first()
        if watchlist is None or not watchlist.webhook_url:
            continue
        if not watchlist.webhook_url.lower().startswith("https://"):
            continue
        payload = {
            "watchlist": watchlist.name,
            "target": {
                "jurisdiction_id": target.jurisdiction_id,
                "zone_code": target.zone_code,
                "intended_use": target.intended_use,
                "apn": target.apn,
            },
            "changes": changed,
        }
        try:
            httpx.post(watchlist.webhook_url, json=payload, timeout=settings.request_timeout_s)
            sent += 1
        except Exception:
            continue
    return sent


def freshness_report(db: Session) -> list[dict[str, Any]]:
    seed_law_freshness(db)
    rows = db.query(LawFreshness).order_by(LawFreshness.section).all()
    return [
        {
            "rule_key": row.rule_key,
            "section": row.section,
            "verification": row.verification,
            "captured_at": row.captured_at.isoformat() if row.captured_at else None,
            "checked_at": row.checked_at.isoformat() if row.checked_at else None,
            "source_sha256": row.source_sha256,
            "source_url": row.source_url,
            "note": row.notes,
        }
        for row in rows
    ]


def unresolved_changes(db: Session) -> list[dict[str, Any]]:
    rows = (
        db.query(LawChangeEvent)
        .filter(LawChangeEvent.resolved == 0)
        .order_by(LawChangeEvent.detected_at.desc())
        .all()
    )
    return [
        {
            "id": row.id,
            "rule_key": row.rule_key,
            "old_sha256": row.old_sha256,
            "new_sha256": row.new_sha256,
            "detected_at": row.detected_at.isoformat(),
            "notes": row.notes,
        }
        for row in rows
    ]
