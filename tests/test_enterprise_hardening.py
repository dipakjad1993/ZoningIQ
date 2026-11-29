from __future__ import annotations

from datetime import date

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.config import settings
from app.db import SessionLocal
from app.engines.fees import build as fee_build
from app.jobs.law_watch import refresh, resolve_change
from app.law_registry import LAW_RULES
from app.main import app
from app.models import LawFreshness, VerificationQueue
from app.provenance import sha256_text
from app.schemas import AnalysisRequest, ScopeInput
from app.security import validate_webhook_url
from app.seo import safe_json

client = TestClient(app)


def test_verbatim_law_quotes():
    assert "Two detached, new construction, accessory dwelling units" in LAW_RULES["ab956"].exact_quote
    assert "A local agency may impose the following conditions" in LAW_RULES["ab956"].exact_quote
    assert (
        "charged proportionately in relation to the square footage of the primary dwelling unit"
        in LAW_RULES["sb1117"].exact_quote
    )
    assert "contained entirely within a single-family residence" in LAW_RULES["jadu_max_sf"].exact_quote
    assert (
        "shall not impose any impact fee upon the development"
        in LAW_RULES["impact_fee_exemption"].exact_quote
    )


def test_no_paraphrase_ellipsis_in_registry():
    assert all("..." not in rule.exact_quote for rule in LAW_RULES.values())


def test_law_change_resolve_restores_verified_state():
    with SessionLocal() as db:
        row = db.query(LawFreshness).filter(LawFreshness.rule_key == "parking").first()
        row.raw_sha256 = None
        row.source_sha256 = sha256_text("a different captured passage")
        row.verification = "verified"
        db.commit()
        refresh(db, allow_network=False)
        db.refresh(row)
        assert row.verification == "stale_pending_review"
        item = (
            db.query(VerificationQueue)
            .filter(VerificationQueue.rule_key == "parking", VerificationQueue.status == "pending")
            .first()
        )
        assert item is not None
        resolved = resolve_change(db, item.id, "reviewer@example.gov", "accept")
        assert resolved["verification"] == "verified"
        db.refresh(row)
        assert row.quote_sha256 == sha256_text(row.quote_exact or "")


def test_claim_check_contradicts_airbnb_with_new_adu():
    result = client.post(
        "/api/analyze",
        json={
            "address": "200 N Spring St",
            "city": "Los Angeles",
            "state": "CA",
            "apn": "DEMO-LA-001",
            "intended_use": "ADU",
            "agent_claims": "You can definitely add an ADU and rent it on Airbnb.",
        },
    ).json()
    claim = result["claim_checks"][0]
    assert claim["assessment"].startswith("Contradicted")
    assert "primary residence" in claim["evidence"].lower()
    assert result["short_term_rental"]["rules"]


def test_fee_formula_is_primary_dwelling_proportional():
    request = AnalysisRequest(
        city="Los Angeles",
        state="CA",
        intended_use="ADU",
        as_of="2027-06-01",
        proposed_scope=ScopeInput(
            proposed_structure="detached_adu",
            proposed_sf=1000,
            existing_primary_sf=2000,
            num_detached_adus=1,
            impact_fee_per_primary_sf=10,
        ),
    )
    result = fee_build(request, None, as_of="2027-06-01")
    assert result.chargeable_sf == 250
    assert result.total_estimated_fees == 2500
    assert any(citation.verification == "illustrative" for citation in result.citations)


def test_fee_third_adu_uses_full_area():
    request = AnalysisRequest(
        city="Los Angeles",
        state="CA",
        intended_use="ADU",
        as_of="2027-06-01",
        proposed_scope=ScopeInput(
            proposed_structure="detached_adu",
            proposed_sf=1000,
            existing_primary_sf=2000,
            num_detached_adus=3,
            impact_fee_per_primary_sf=10,
        ),
    )
    result = fee_build(request, None, as_of="2027-06-01")
    assert result.chargeable_sf == 1000
    assert result.total_estimated_fees == 10000


@pytest.mark.parametrize(
    "url",
    [
        "https://169.254.169.254/latest/meta-data/",
        "https://127.0.0.1:8443/hook",
        "http://example.com/hook",
        "https://user:pass@example.com/hook",
    ],
)
def test_webhook_ssrf_and_scheme_guard(url):
    with pytest.raises(HTTPException) as exc:
        validate_webhook_url(url)
    assert exc.value.status_code == 400


def test_admin_routes_require_scope():
    assert client.post("/api/keys", json={"name": "test"}).status_code == 403
    assert client.get("/api/audit").status_code == 403


def test_health_does_not_leak_database_url():
    body = client.get("/api/health").json()
    assert "database" not in body
    assert settings.database_url not in str(body)


def test_sitemap_and_robots_exist():
    robots = client.get("/robots.txt")
    assert robots.status_code == 200
    assert "Sitemap:" in robots.text
    sitemap = client.get("/sitemap.xml")
    assert sitemap.status_code == 200
    assert "/law/changes" in sitemap.text


def test_json_ld_escapes_script_breakout():
    payload = {"description": "</script><script>alert(1)</script>"}
    rendered = safe_json(payload)
    assert "</script>" not in rendered
    assert "\\u003c" in rendered


def test_idempotency_rejects_different_payload():
    headers = {"Idempotency-Key": "idem-mismatch-test"}
    first = {"address": "200 N Spring St", "city": "Los Angeles", "state": "CA", "intended_use": "ADU"}
    second = {**first, "intended_use": "Duplex"}
    assert client.post("/api/analyze", json=first, headers=headers).status_code == 200
    response = client.post("/api/analyze", json=second, headers=headers)
    assert response.status_code == 409


def test_geocoder_rejects_directional_mismatch(monkeypatch):
    from app.providers import geocoding

    class FakeResponse:
        status_code = 200

        def raise_for_status(self):
            return None

        def json(self):
            return {
                "result": {
                    "addressMatches": [
                        {
                            "matchedAddress": "200 S SPRING ST, LOS ANGELES, CA, 90012",
                            "coordinates": {"x": -118, "y": 34},
                            "geographies": {},
                        }
                    ]
                }
            }

    monkeypatch.setattr(geocoding.httpx, "get", lambda *a, **k: FakeResponse())
    monkeypatch.setattr(geocoding.settings, "geocode_enabled", True)
    result = geocoding.CensusGeocoder().geocode("200 N Spring St", "Los Angeles", "CA")
    assert result["ok"] is False
    assert result["address_mismatch"] is True
    assert "Directional prefix mismatch" in result["error"]


def test_ab956_effective_date_gate():
    from app.law_registry import in_effect

    assert not in_effect("ab956", date(2026, 12, 31))
    assert in_effect("ab956", date(2027, 1, 1))
