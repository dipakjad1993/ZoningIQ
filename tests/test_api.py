from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_jurisdictions_seeded():
    response = client.get("/api/jurisdictions")
    assert response.status_code == 200
    names = {item["name"] for item in response.json()}
    assert {"Los Angeles", "San Francisco", "Oakland"}.issubset(names)


def test_analyze_end_to_end():
    payload = {
        "address": "200 N Spring St",
        "city": "Los Angeles",
        "state": "CA",
        "apn": "DEMO-LA-001",
        "intended_use": "ADU",
        "proposed_scope": {
            "proposed_structure": "detached_adu",
            "proposed_sf": 900,
            "stories": 1,
            "height_ft": 14,
            "lot_area_sf": 5200,
            "lot_width_ft": 50,
            "lot_depth_ft": 104,
            "front_setback_ft": 20,
            "side_setback_ft": 4,
            "rear_setback_ft": 4,
            "existing_primary_sf": 1600,
        },
        "agent_claims": "You can add an ADU and rent it short-term.",
    }
    response = client.post("/api/analyze", json=payload)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["code_resolver"]["zone_code"] == "R1"
    assert 0 <= body["scoring"]["score"] <= 100
    assert body["precedent"]["sample_size"] == 0
    assert any(
        check["assessment"].startswith("Contradicted")
        for check in body["claim_checks"]
        if "short-term" in check["claim"]
    )
    assert any(c["verification"] == "snapshot" for c in body["sources"])
    assert any(c["checked_at"] for c in body["sources"])
    assert body["provenance"]["citation_count"] > 0
    assert body["claim_checks"]

    report = client.get(f"/api/report/{body['id']}")
    assert report.status_code == 200
    assert "Can I do this?" in report.text


def test_unsupported_jurisdiction_returns_gaps_not_guesses():
    response = client.post(
        "/api/analyze",
        json={"address": "1 Nowhere Rd", "city": "Nowhereville", "state": "CA", "intended_use": "ADU"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["code_resolver"]["zone_code"] is None
    assert body["code_resolver"]["data_gaps"]
