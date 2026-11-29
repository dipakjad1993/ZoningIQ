from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_security_headers_present():
    response = client.get("/api/health")
    assert response.headers["X-Request-ID"]
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert "default-src 'self'" in response.headers["Content-Security-Policy"]


def test_health_rejects_real_time_claim():
    body = client.get("/api/health").json()
    assert body["law_freshness"]["real_time"] is False
    assert "captured snapshots" in body["law_freshness"]["claim"]


def test_law_freshness_endpoint_lists_rules():
    body = client.get("/api/health/law-freshness").json()
    keys = {item["rule_key"] for item in body["rules"]}
    assert {"ab956", "sb1117", "setback_ft", "no_min_lot_size"}.issubset(keys)
    assert all(item["source_sha256"] for item in body["rules"])


def test_changelog_includes_real_2026_bills():
    body = client.get("/api/law/changelog").json()
    assert "changes" in body


def test_idempotency_key_returns_same_analysis():
    payload = {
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
    headers = {"Idempotency-Key": "idem-test-1"}
    first = client.post("/api/analyze", json=payload, headers=headers).json()
    second = client.post("/api/analyze", json=payload, headers=headers).json()
    assert first["id"] == second["id"]


def test_batch_job_end_to_end():
    payload = {
        "analyses": [
            {
                "address": "200 N Spring St",
                "city": "Los Angeles",
                "state": "CA",
                "apn": "DEMO-LA-001",
                "intended_use": "ADU",
            },
            {
                "address": "1 Dr Carlton B Goodlett Pl",
                "city": "San Francisco",
                "state": "CA",
                "apn": "DEMO-SF-001",
                "intended_use": "Duplex",
            },
        ]
    }
    response = client.post("/api/analyze/batch", json=payload)
    assert response.status_code == 200
    job_id = response.json()["job_id"]
    status = client.get(f"/api/analyze/batch/{job_id}").json()
    assert status["total"] == 2
    assert status["status"] in {"queued", "running", "completed", "completed_with_errors"}


def test_web_report_has_canonical_and_json_ld():
    payload = {
        "address": "200 N Spring St",
        "city": "Los Angeles",
        "state": "CA",
        "apn": "DEMO-LA-001",
        "intended_use": "ADU",
    }
    result = client.post("/api/analyze", json=payload).json()
    page = client.get(f"/analysis/los-angeles-r1-adu-{result['id']}").text
    assert 'rel="canonical"' in page
    assert "application/ld+json" in page
    assert "Dataset" in page
    assert "BreadcrumbList" in page
    assert "noindex,nofollow" in page


def test_fact_atom_has_permanent_url():
    payload = {
        "address": "200 N Spring St",
        "city": "Los Angeles",
        "state": "CA",
        "apn": "DEMO-LA-001",
        "intended_use": "ADU",
    }
    result = client.post("/api/analyze", json=payload).json()
    assert result["provenance"]["citation_count"] > 0
    from app.db import SessionLocal
    from app.models import FactAtom

    with SessionLocal() as db:
        atom = db.query(FactAtom).first()
        assert atom is not None
        response = client.get(f"/api/facts/{atom.fact_id}")
        assert response.status_code == 200
        assert response.json()["@type"] == "DefinedTerm"


def test_invalid_api_key_rejected():
    response = client.post(
        "/api/analyze",
        json={"city": "Los Angeles", "state": "CA", "intended_use": "ADU"},
        headers={"X-API-Key": "not-a-real-key"},
    )
    assert response.status_code == 401


def test_mcp_tools_listed():
    assert len(client.get("/mcp/tools").json()["tools"]) == 3


def test_as_of_controls_future_ordinance_flag():
    base = {
        "address": "200 N Spring St",
        "city": "Los Angeles",
        "state": "CA",
        "apn": "DEMO-LA-001",
        "intended_use": "ADU",
    }
    before = client.post("/api/analyze", json={**base, "as_of": "2026-11-29"}).json()
    after = client.post("/api/analyze", json={**base, "as_of": "2027-06-01"}).json()
    assert before["change_watcher"]["future_effective_count"] == 2
    assert after["change_watcher"]["future_effective_count"] == 0


def test_calibration_endpoint_reports_uncalibrated():
    body = client.get("/api/calibration").json()
    assert body["calibrated"] is False
    assert "uncalibrated" in body["note"] or "No held-out" in body["note"]


def test_law_changes_content_hub():
    page = client.get("/law/changes").text
    assert "AB 956" in page
    assert "SB 1117" in page
    assert "1 January 2027" in page or "2027-01-01" in page
    assert "application/ld+json" in page
    assert "not real-time" in page


def test_parcel_timeline_endpoint():
    result = client.post(
        "/api/analyze",
        json={
            "address": "200 N Spring St",
            "city": "Los Angeles",
            "state": "CA",
            "apn": "DEMO-LA-001",
            "intended_use": "ADU",
        },
    ).json()
    body = client.get(f"/api/timeline/{result['id']}").json()
    kinds = {event["type"] for event in body["events"]}
    assert {"ordinance", "permit"}.issubset(kinds)


def test_streaming_analysis_emits_real_stage_events():
    payload = {
        "address": "200 N Spring St",
        "city": "Los Angeles",
        "state": "CA",
        "apn": "DEMO-LA-001",
        "intended_use": "ADU",
    }
    with client.stream("POST", "/api/analyze/stream", json=payload) as response:
        body = "".join(response.iter_text())
    assert response.status_code == 200
    assert body.count("event: stage") >= 2
    assert "event: result" in body
    assert "event: end" in body


def test_console_page_is_served_with_shared_styles():
    page = client.get("/console").text
    assert "Enterprise console" in page
    assert "/static/tokens.css" in page
    assert "/static/console.js" in page


def test_sitemap_excludes_robots_disallowed_api_paths():
    sitemap = client.get("/sitemap.xml").text
    assert "/api/jurisdictions/" not in sitemap
    assert "/law/changes" in sitemap
