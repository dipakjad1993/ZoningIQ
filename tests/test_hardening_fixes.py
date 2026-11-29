from __future__ import annotations

from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.config import settings
from app.db import SessionLocal
from app.engines.code_resolver import match_parcel
from app.geo import match_jurisdiction_by_norm
from app.jobs.law_watch import _target_matches, dispatch_alerts, refresh, unresolved_changes
from app.main import app
from app.models import Analysis, AuditLog, Jurisdiction, LawFreshness, Watchlist, WatchTarget
from app.providers.geocoding import geocoder
from app.schemas import AnalysisRequest
from app.security import issue_api_key, record_audit
from app.seo import robots_txt

client = TestClient(app)

PAYLOAD = {
    "address": "200 N Spring St",
    "city": "Los Angeles",
    "state": "CA",
    "apn": "DEMO-LA-001",
    "intended_use": "ADU",
    "proposed_scope": {
        "proposed_structure": "detached_adu",
        "proposed_sf": 900,
        "side_setback_ft": 4,
        "rear_setback_ft": 4,
        "height_ft": 16,
    },
}


def test_audit_chain_links_successive_entries():
    with SessionLocal() as db:
        first = record_audit(db, "test.chain.first", request_id="chain-1", detail={"n": 1})
        second = record_audit(db, "test.chain.second", request_id="chain-1", detail={"n": 2})
        db.commit()
        rows = (
            db.query(AuditLog)
            .filter(AuditLog.event.in_(["test.chain.first", "test.chain.second"]))
            .order_by(AuditLog.id)
            .all()
        )
    assert [row.entry_hash for row in rows] == [first, second]
    assert rows[0].prev_hash == "0" * 64 or rows[0].prev_hash
    assert rows[1].prev_hash == first
    assert all(row.entry_hash and row.prev_hash for row in rows)


def test_analyze_writes_exactly_one_audit_entry():
    with SessionLocal() as db:
        before = db.query(AuditLog).filter(AuditLog.event == "analysis.created").count()
    response = client.post("/api/analyze", json=PAYLOAD)
    assert response.status_code == 200
    with SessionLocal() as db:
        after = db.query(AuditLog).filter(AuditLog.event == "analysis.created").count()
    assert after == before + 1


def test_owner_scoped_reads_enforced_when_keys_required(monkeypatch):
    monkeypatch.setattr(settings, "require_api_key", True)
    with SessionLocal() as db:
        _, key = issue_api_key(db, "owner", scopes=["analyze", "read"])
        _, other = issue_api_key(db, "other", scopes=["read"])
    response = client.post("/api/analyze", json=PAYLOAD, headers={"X-API-Key": key})
    assert response.status_code == 200
    analysis_id = response.json()["id"]
    assert client.get(f"/api/analysis/{analysis_id}").status_code == 401
    assert client.get(f"/api/analysis/{analysis_id}", headers={"X-API-Key": other}).status_code == 404
    assert client.get(f"/api/analysis/{analysis_id}", headers={"X-API-Key": key}).status_code == 200
    assert client.get(f"/api/timeline/{analysis_id}").status_code == 401
    slug = f"los-angeles-r1-adu-{analysis_id}"
    assert client.get(f"/analysis/{slug}").status_code == 200


def test_geocode_mismatch_rejects_before_persistence(monkeypatch):
    def mismatch(*args, **kwargs):
        return {
            "ok": False,
            "provider": "test",
            "query": None,
            "matched_address": "200 S SPRING ST",
            "latitude": None,
            "longitude": None,
            "geographies": {},
            "place": None,
            "county": None,
            "state": None,
            "cache_hit": False,
            "error": "Directional prefix mismatch: supplied north but geocoder returned south.",
            "address_mismatch": True,
        }

    monkeypatch.setattr(geocoder, "geocode", mismatch)
    with SessionLocal() as db:
        before = db.query(Analysis).count()
    response = client.post("/api/analyze", json=PAYLOAD)
    assert response.status_code == 422
    assert "Directional prefix mismatch" in response.json()["detail"]
    with SessionLocal() as db:
        assert db.query(Analysis).count() == before


def test_scoring_weights_renormalise_and_band_is_not_a_probability():
    full = client.post("/api/analyze", json=PAYLOAD).json()
    sparse = client.post(
        "/api/analyze",
        json={
            "address": "200 N Spring St",
            "city": "Los Angeles",
            "state": "CA",
            "apn": "DEMO-LA-001",
            "intended_use": "Duplex",
        },
    ).json()
    components = full["scoring"]["components"]
    assert abs(sum(component["weight"] for component in components) - 1.0) < 0.001
    assert "not a calibrated probability" in full["scoring"]["band_kind"]
    for result in (full, sparse):
        score = result["scoring"]["score"]
        low = result["scoring"]["band_low"]
        high = result["scoring"]["band_high"]
        assert 0 <= low <= score <= high <= 100
    sparse_spread = sparse["scoring"]["band_high"] - sparse["scoring"]["band_low"]
    full_spread = full["scoring"]["band_high"] - full["scoring"]["band_low"]
    assert sparse_spread >= full_spread


def test_watch_target_filters_use_zone_and_apn():
    target = SimpleNamespace(jurisdiction_id=None, zone_code="R1", intended_use="duplex", apn="DEMO-LA-001")
    assert not _target_matches(None, target, {"rule_key": "setback_ft"})
    target.intended_use = "ADU"
    assert _target_matches(None, target, {"rule_key": "setback_ft"})
    target.zone_code = "R2"
    assert not _target_matches(None, target, {"rule_key": "setback_ft", "zone_code": "R1"})
    target.zone_code = "R1"
    target.apn = "OTHER-001"
    assert not _target_matches(None, target, {"rule_key": "setback_ft", "apn": "DEMO-LA-001"})


def test_dispatch_alerts_sends_only_matching_changes(monkeypatch):
    calls: list[dict] = []

    class FakeResponse:
        status_code = 200

    def fake_post(url, json, timeout):
        calls.append(json)
        return FakeResponse()

    monkeypatch.setattr("app.jobs.law_watch.httpx.post", fake_post)
    monkeypatch.setattr("app.security.validate_webhook_url", lambda value: "https://example.com/hook")
    with SessionLocal() as db:
        row = Watchlist(owner="owner", name="watcher", webhook_url="https://example.com/hook")
        db.add(row)
        db.flush()
        target = WatchTarget(
            watchlist_id=row.id,
            jurisdiction_id=None,
            zone_code=None,
            intended_use="duplex",
            apn=None,
        )
        db.add(target)
        db.commit()
        events = [{"rule_key": "setback_ft", "status": "changed"}]
        assert dispatch_alerts(db, events) == {"sent": 0, "failed": []}
        target.intended_use = "ADU"
        db.commit()
        result = dispatch_alerts(db, events)
    assert result["sent"] == 1
    assert calls[0]["changes"][0]["rule_key"] == "setback_ft"


def test_offline_refresh_after_network_baseline_does_not_mark_stale(monkeypatch):
    def fake_fetch_all(rules):
        fetched = {
            key: (f"page-{key}", f"<html>{rule.exact_quote}</html>", 200) for key, rule in rules.items()
        }
        return fetched, {}

    monkeypatch.setattr("app.jobs.law_watch._fetch_all", fake_fetch_all)
    monkeypatch.setattr("app.jobs.law_watch.dispatch_alerts", lambda db, events: {"sent": 0, "failed": []})
    with SessionLocal() as db:
        for row in db.query(LawFreshness).all():
            row.raw_sha256 = None
            row.verification = "snapshot"
        db.commit()
        baseline = refresh(db, allow_network=True)
        assert all(item["status"] == "baseline" for item in baseline)
        offline = refresh(db, allow_network=False)
        assert not any(item["status"] == "changed" for item in offline)
        changed = unresolved_changes(db)
        assert not any(item["rule_key"] == "setback_ft" for item in changed)
        row = db.query(LawFreshness).filter(LawFreshness.rule_key == "setback_ft").first()
        assert row.verification == "snapshot"
        assert row.raw_sha256 == "page-setback_ft"


def test_identifier_matching_is_exact_not_substring():
    with SessionLocal() as db:
        jurisdictions = db.query(Jurisdiction).all()
        assert match_jurisdiction_by_norm(["Los Angeles County"], jurisdictions) is None
        jurisdiction = match_jurisdiction_by_norm(["Los Angeles"], jurisdictions)
        assert jurisdiction is not None
        request = AnalysisRequest(city="Los Angeles", state="CA", apn="LA-001")
        parcel, _ = match_parcel(db, jurisdiction, request, {})
        assert parcel is None


def test_web_report_json_ld_carries_nonce(monkeypatch):
    result = client.post("/api/analyze", json=PAYLOAD).json()
    page = client.get(f"/analysis/los-angeles-r1-adu-{result['id']}").text
    assert 'type="application/ld+json"' in page
    assert 'nonce="' in page
    assert "noindex,nofollow" in page


def test_enforce_noindex_controls_robots_and_meta(monkeypatch):
    monkeypatch.setattr(settings, "enforce_noindex", False)
    assert "Disallow: /analysis/" not in robots_txt()
    result = client.post("/api/analyze", json=PAYLOAD).json()
    page = client.get(f"/analysis/los-angeles-r1-adu-{result['id']}").text
    assert 'content="index,follow"' in page
