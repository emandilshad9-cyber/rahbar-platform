"""Integration tests for CORS and security headers middleware."""

from __future__ import annotations


def test_security_headers_present(client):
    """Test that security headers are present in responses."""
    response = client.get("/api/v1/health")

    assert response.headers.get("X-Content-Type-Options") == "nosniff"
    assert response.headers.get("X-Frame-Options") == "DENY"
    assert response.headers.get("Referrer-Policy") == "no-referrer"


def test_hsts_only_in_production(settings_factory, test_app):
    """Test that HSTS header is only present in production."""
    from fastapi.testclient import TestClient

    from app.main import create_app

    # Test with development
    dev_settings = settings_factory(
        DATABASE_URL="postgresql://localhost/db",
        FIREBASE_PROJECT_ID="test",
        APP_ENV="development",
    )
    dev_app = create_app(dev_settings)
    dev_client = TestClient(dev_app, raise_server_exceptions=False)

    response = dev_client.get("/api/v1/health")
    assert "Strict-Transport-Security" not in response.headers

    # Test with production
    prod_settings = settings_factory(
        DATABASE_URL="postgresql://localhost/db",
        FIREBASE_PROJECT_ID="test",
        APP_ENV="production",
    )
    prod_app = create_app(prod_settings)
    prod_client = TestClient(prod_app, raise_server_exceptions=False)

    response = prod_client.get("/api/v1/health")
    assert "Strict-Transport-Security" in response.headers
    assert "max-age=31536000" in response.headers.get("Strict-Transport-Security", "")


def test_allowed_origin_gets_cors_headers(settings_factory):
    """Test that allowed origin receives CORS headers."""
    from fastapi.testclient import TestClient

    from app.main import create_app

    settings = settings_factory(
        DATABASE_URL="postgresql://localhost/db",
        FIREBASE_PROJECT_ID="test",
        CORS_ORIGINS="http://localhost:3000",
    )
    app = create_app(settings)
    client = TestClient(app, raise_server_exceptions=False)

    response = client.get(
        "/api/v1/health",
        headers={"Origin": "http://localhost:3000"},
    )

    # CORS headers should be present
    assert response.headers.get("Access-Control-Allow-Origin") == "http://localhost:3000"


def test_disallowed_origin_no_cors_headers(settings_factory):
    """Test that disallowed origin does not receive CORS headers."""
    from fastapi.testclient import TestClient

    from app.main import create_app

    settings = settings_factory(
        DATABASE_URL="postgresql://localhost/db",
        FIREBASE_PROJECT_ID="test",
        CORS_ORIGINS="http://localhost:3000",
    )
    app = create_app(settings)
    client = TestClient(app, raise_server_exceptions=False)

    response = client.get(
        "/api/v1/health",
        headers={"Origin": "http://evil.com"},
    )

    # CORS headers should not be present for disallowed origin
    # (Access-Control-Allow-Origin should not match the requested origin)
    cors_origin = response.headers.get("Access-Control-Allow-Origin")
    if cors_origin:
        assert cors_origin != "http://evil.com"
