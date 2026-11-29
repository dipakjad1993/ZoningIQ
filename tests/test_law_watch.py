from __future__ import annotations

from app.db import SessionLocal
from app.jobs.law_watch import freshness_report, refresh, unresolved_changes
from app.law_registry import LAW_RULES
from app.models import LawChangeEvent, LawFreshness
from app.provenance import sha256_text


def test_refresh_without_network_stamps_checked_at():
    with SessionLocal() as db:
        events = refresh(db, allow_network=False)
        assert events
        assert all(item["status"] in {"unchanged", "changed"} for item in events)
        report = {item["rule_key"]: item for item in freshness_report(db)}
        assert report["setback_ft"]["checked_at"]


def test_hash_change_downgrades_verification_and_logs_event():
    with SessionLocal() as db:
        row = db.query(LawFreshness).filter(LawFreshness.rule_key == "height").first()
        row.verification = "verified"
        row.source_sha256 = sha256_text("different captured text")
        db.commit()
        refresh(db, allow_network=False)
        db.refresh(row)
        assert row.verification == "stale_pending_review"
        assert row.notes and "differed" in row.notes
        events = unresolved_changes(db)
        assert any(item["rule_key"] == "height" for item in events)
        row.source_sha256 = sha256_text(LAW_RULES["height"].exact_quote)
        db.commit()


def test_resolved_event_can_be_cleared():
    with SessionLocal() as db:
        event = db.query(LawChangeEvent).first()
        if event is None:
            return
        event.resolved = 1
        db.commit()
        assert all(item["rule_key"] != event.rule_key for item in unresolved_changes(db))
