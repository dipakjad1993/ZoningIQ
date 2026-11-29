from __future__ import annotations

import hashlib
import hmac
import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.engines.utils import normalize_use
from app.law_registry import LAW_RULES, seed_law_freshness
from app.models import (
    Jurisdiction,
    LawChangeEvent,
    LawFreshness,
    SourceSnapshot,
    VerificationQueue,
    Watchlist,
    WatchTarget,
)
from app.provenance import sha256_text, utcnow

logger = logging.getLogger(__name__)
MAX_SOURCE_CHARS = 2_000_000
_WHITESPACE = re.compile(r"\s+")


def _normalise(text: str) -> str:
    return _WHITESPACE.sub(" ", text.replace("\u00ad", "").replace("\xa0", " ")).strip()


def fetch_source(url: str) -> tuple[str, str, int]:
    response = httpx.get(
        url,
        timeout=settings.request_timeout_s,
        headers={"User-Agent": "ZoningIQ/2.0 (law freshness verification)"},
        follow_redirects=True,
    )
    response.raise_for_status()
    text = response.text[:MAX_SOURCE_CHARS]
    return sha256_text(text), text, response.status_code


def _fetch_all(rules: dict[str, Any]) -> tuple[dict[str, tuple[str, str, int]], dict[str, Exception]]:
    fetched: dict[str, tuple[str, str, int]] = {}
    failures: dict[str, Exception] = {}
    if not rules:
        return fetched, failures
    with ThreadPoolExecutor(max_workers=min(8, len(rules))) as pool:
        futures = {key: pool.submit(fetch_source, rule.url) for key, rule in rules.items()}
    for key, future in futures.items():
        try:
            fetched[key] = future.result()
        except Exception as exc:
            failures[key] = exc
    return fetched, failures


def _locate(raw_normalised: str, quote: str) -> tuple[int | None, int | None]:
    needle = _normalise(quote)
    start = raw_normalised.find(needle)
    if start < 0:
        return None, None
    return start, start + len(needle)


def _snapshot(db: Session, url: str, key: str, sha: str, raw: str, status: int) -> None:
    existing = (
        db.query(SourceSnapshot)
        .filter(SourceSnapshot.source_url == url, SourceSnapshot.content_sha256 == sha)
        .first()
    )
    if existing is None:
        db.add(
            SourceSnapshot(
                source_url=url,
                rule_key=key,
                content_sha256=sha,
                raw_text=raw[:MAX_SOURCE_CHARS],
                http_status=status,
            )
        )


def refresh(db: Session, allow_network: bool = True) -> list[dict[str, Any]]:
    seed_law_freshness(db)
    events: list[dict[str, Any]] = []
    fetched: dict[str, tuple[str, str, int]] = {}
    failures: dict[str, Exception] = {}
    if allow_network:
        fetched, failures = _fetch_all(LAW_RULES)
    for key, rule in LAW_RULES.items():
        row = db.query(LawFreshness).filter(LawFreshness.rule_key == key).first()
        if row is None:
            continue
        try:
            if key in failures:
                raise failures[key]
            raw_normalised: str | None = None
            new_quote: str | None = None
            start: int | None = None
            end: int | None = None
            old_sha: str | None = None
            status = 200
            if allow_network:
                new_sha, raw, status = fetched[key]
                raw_normalised = _normalise(raw)
                start, end = _locate(raw_normalised, rule.exact_quote)
                if start is not None and end is not None:
                    new_quote = raw_normalised[start:end]
                _snapshot(db, rule.url, key, new_sha, raw_normalised, status)
                if row.raw_sha256 is None:
                    row.raw_sha256 = new_sha
                    row.source_sha256 = new_sha
                    row.quote_sha256 = sha256_text(rule.exact_quote)
                    row.raw_text = raw_normalised
                    row.quote_start = start
                    row.quote_end = end
                    row.checked_at = utcnow()
                    if row.captured_at is None:
                        row.captured_at = row.checked_at
                    row.notes = (
                        "Baseline page capture established. Subsequent checks diff against "
                        "this SHA-256 and require human review on change."
                    )
                    events.append(
                        {
                            "rule_key": key,
                            "section": row.section,
                            "status": "baseline",
                            "new_sha256": new_sha,
                            "quote_located": start is not None,
                        }
                    )
                    continue
                changed = new_sha != row.raw_sha256
                old_sha = row.raw_sha256
            else:
                new_sha = sha256_text(rule.exact_quote)
                stored_quote_sha = row.quote_sha256 or (
                    sha256_text(row.quote_exact) if row.quote_exact else None
                )
                changed = stored_quote_sha is not None and new_sha != stored_quote_sha
                old_sha = stored_quote_sha or row.source_sha256
                new_quote = rule.exact_quote if changed else None

            if changed:
                duplicate = (
                    db.query(LawChangeEvent)
                    .filter(
                        LawChangeEvent.rule_key == key,
                        LawChangeEvent.new_sha256 == new_sha,
                        LawChangeEvent.resolved == 0,
                    )
                    .first()
                )
                if duplicate is None:
                    event = LawChangeEvent(
                        rule_key=key,
                        old_sha256=old_sha,
                        new_sha256=new_sha,
                        old_quote=row.quote_exact,
                        new_quote=new_quote,
                        notes=(
                            "Official source changed; verification downgraded pending human review."
                            if new_quote is not None
                            else "Official source changed and the captured passage could not be "
                            "relocated; human review required."
                        ),
                    )
                    db.add(event)
                    db.flush()
                    db.add(
                        VerificationQueue(
                            rule_key=key,
                            law_change_event_id=event.id,
                            status="pending",
                            notes=f"Review change to {rule.section}; decision required before reuse.",
                        )
                    )
                row.verification = "stale_pending_review"
                if raw_normalised is not None:
                    row.raw_sha256 = new_sha
                    row.source_sha256 = new_sha
                    row.raw_text = raw_normalised
                    row.quote_start = start
                    row.quote_end = end
                row.notes = (
                    "Source text differed from the captured snapshot. Human re-verification "
                    "required before this rule can be marked verified."
                )
                events.append(
                    {
                        "rule_key": key,
                        "section": row.section,
                        "status": "changed",
                        "old_sha256": old_sha,
                        "new_sha256": new_sha,
                        "quote_located": new_quote is not None,
                    }
                )
            else:
                row.source_sha256 = row.source_sha256 or new_sha
                if raw_normalised is not None:
                    row.raw_sha256 = new_sha
                    row.raw_text = raw_normalised
                    row.quote_start = start
                    row.quote_end = end
                events.append({"rule_key": key, "section": row.section, "status": "unchanged"})
            row.checked_at = utcnow()
            if row.captured_at is None:
                row.captured_at = row.checked_at
        except Exception as exc:
            logger.warning("Law freshness check failed for %s: %s", key, type(exc).__name__)
            row.checked_at = utcnow()
            row.notes = f"Freshness check failed: {type(exc).__name__}"
            events.append({"rule_key": key, "section": row.section, "status": "fetch_failed"})
    db.commit()
    dispatch_alerts(db, events)
    return events


def resolve_change(
    db: Session, item_id: int, reviewer: str, decision: str, notes: str | None = None
) -> dict[str, Any]:
    item = db.query(VerificationQueue).filter(VerificationQueue.id == item_id).first()
    if item is None or not item.rule_key or item.law_change_event_id is None:
        raise ValueError("Verification item not found or not a law change review")
    event = db.query(LawChangeEvent).filter(LawChangeEvent.id == item.law_change_event_id).first()
    row = db.query(LawFreshness).filter(LawFreshness.rule_key == item.rule_key).first()
    if event is None or row is None:
        raise ValueError("Associated law change or freshness record not found")

    accepted = decision.strip().lower() in {"accept", "approved", "verify", "verified"}
    now = utcnow()
    if accepted:
        new_quote = event.new_quote or row.quote_exact
        row.quote_exact = new_quote
        row.quote_sha256 = sha256_text(new_quote or "")
        row.verification = "verified"
        row.notes = notes or "Human reviewer accepted the captured passage as verbatim."
    else:
        row.verification = "snapshot"
        row.notes = notes or "Human reviewer rejected the change; prior passage retained."
    row.reviewed_at = now
    row.reviewed_by = reviewer
    row.review_decision = decision
    event.resolved = 1
    event.notes = f"{event.notes or ''} Resolved by {reviewer}: {decision}.".strip()
    item.status = "decided"
    item.decision = decision
    item.reviewer = reviewer
    item.decided_at = now
    item.notes = notes
    db.commit()
    return {
        "rule_key": item.rule_key,
        "decision": decision,
        "verification": row.verification,
        "resolved": event.id,
    }


def _target_matches(db: Session, target: Any, event: dict[str, Any]) -> bool:
    rule = LAW_RULES.get(event.get("rule_key", ""))
    if rule is None:
        return False
    if target.intended_use:
        wanted = normalize_use(target.intended_use)
        if wanted not in rule.affects_uses:
            return False
    if target.jurisdiction_id:
        jurisdiction = db.query(Jurisdiction).filter(Jurisdiction.id == target.jurisdiction_id).first()
        if jurisdiction is None or jurisdiction.state.upper() != "CA":
            return False
    event_zone = event.get("zone_code")
    if target.zone_code and event_zone and target.zone_code.upper() != str(event_zone).upper():
        return False
    event_apn = event.get("apn")
    return not (target.apn and event_apn and target.apn.upper() != str(event_apn).upper())


def _sign(payload: dict[str, Any]) -> str:
    body = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hmac.new(settings.webhook_signing_secret.encode(), body, hashlib.sha256).hexdigest()


def dispatch_alerts(db: Session, events: list[dict[str, Any]]) -> dict[str, Any]:
    changed = [item for item in events if item.get("status") == "changed"]
    if not changed:
        return {"sent": 0, "failed": []}
    from app.security import validate_webhook_url

    sent = 0
    failures: list[str] = []
    targets = db.query(WatchTarget).all()
    for target in targets:
        matching = [item for item in changed if _target_matches(db, target, item)]
        if not matching:
            continue
        watchlist = db.query(Watchlist).filter(Watchlist.id == target.watchlist_id).first()
        if watchlist is None or not watchlist.webhook_url:
            continue
        try:
            url = validate_webhook_url(watchlist.webhook_url)
            if url is None:
                continue
        except Exception as exc:
            failures.append(f"watchlist {watchlist.id}: {type(exc).__name__}")
            continue
        payload = {
            "watchlist": watchlist.name,
            "target": {
                "jurisdiction_id": target.jurisdiction_id,
                "zone_code": target.zone_code,
                "intended_use": target.intended_use,
                "apn": target.apn,
            },
            "changes": matching,
        }
        payload["signature"] = _sign(payload)
        try:
            response = httpx.post(url, json=payload, timeout=settings.request_timeout_s)
            if response.status_code >= 400:
                failures.append(f"watchlist {watchlist.id}: HTTP {response.status_code}")
            else:
                sent += 1
        except Exception as exc:
            failures.append(f"watchlist {watchlist.id}: {type(exc).__name__}")
    return {"sent": sent, "failed": failures}


def _is_stale(row: LawFreshness) -> bool:
    if row.verification == "stale_pending_review":
        return True
    checked = row.checked_at
    if checked is None:
        return True
    if checked.tzinfo is None:
        checked = checked.replace(tzinfo=UTC)
    age = (utcnow() - checked).total_seconds()
    return age > settings.law_freshness_max_age_days * 86400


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
            "reviewed_at": row.reviewed_at.isoformat() if row.reviewed_at else None,
            "reviewed_by": row.reviewed_by,
            "is_stale": _is_stale(row),
            "source_sha256": row.raw_sha256 or row.source_sha256,
            "quote_sha256": row.quote_sha256,
            "quote_start": row.quote_start,
            "quote_end": row.quote_end,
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
            "new_quote": row.new_quote,
            "detected_at": row.detected_at.isoformat(),
            "notes": row.notes,
        }
        for row in rows
    ]
