from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_jurisdictions_page_is_html_not_raw_json():
    response = client.get("/jurisdictions")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "<h1>Jurisdictions</h1>" in response.text
    assert "Coverage register" in response.text
    assert "Los Angeles" in response.text
    assert not response.text.lstrip().startswith("[")


def test_jurisdiction_detail_page_is_html():
    response = client.get("/jurisdictions/california-los-angeles")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "<h1>Los Angeles</h1>" in response.text
    assert "Loaded zone districts" in response.text
    assert "R1" in response.text


def test_jurisdiction_detail_page_missing_returns_404():
    assert client.get("/jurisdictions/not-a-jurisdiction").status_code == 404


def test_method_page_is_html_and_self_contained():
    response = client.get("/method")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "<h1>Method</h1>" in response.text
    assert "Verification classes" in response.text
    assert '<a href="/method" aria-current="page">' in response.text


def test_docs_page_is_html_not_swagger():
    response = client.get("/docs")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "<h1>API documentation</h1>" in response.text
    assert "/api/analyze" in response.text
    assert "swagger-ui" not in response.text
    assert '<a href="/docs" aria-current="page">' in response.text


def test_swagger_ui_moved_to_api_docs():
    assert "swagger-ui" in client.get("/api/docs").text


def test_health_page_is_html_and_summarises_json_endpoint():
    page = client.get("/health")
    assert page.status_code == 200
    assert page.headers["content-type"].startswith("text/html")
    assert "<h1>Service health</h1>" in page.text
    assert "Statutory source register" in page.text
    assert '<a href="/health" aria-current="page">' in page.text

    payload = client.get("/api/health").json()
    assert payload["status"] == "ok"
    assert str(payload["version"]) in page.text


def test_navigation_targets_html_pages():
    index = client.get("/").text
    for path in ("/jurisdictions", "/method", "/docs", "/health"):
        assert f'href="{path}"' in index
    assert 'href="/api/jurisdictions"' not in index
    assert 'href="/api/health"' not in index
    assert 'href="/#method"' not in index


def test_sitemap_includes_human_readable_pages():
    sitemap = client.get("/sitemap.xml").text
    for path in ("/jurisdictions", "/method", "/docs"):
        assert path in sitemap
