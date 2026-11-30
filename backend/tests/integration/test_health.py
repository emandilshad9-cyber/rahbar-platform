"""Integration tests for health endpoints."""

from __future__ import annotations

from unittest.mock import Mock

import pytest
from fastapi import status

from app.services import health_service


@pytest.fixture
def health_checks_cleanup():
    """Save and restore health check registry."""
    saved_checks = dict(health_service._readiness_checks)
    yield
    health_service._readiness_checks.clear()
    health_service._readiness_checks.update(saved_checks)


def test_health_returns_200(client):
    """Test that /health returns 200 without DB access."""
    response = client.get("/api/v1/health")

    assert response.status_code == status.HTTP_200_OK
    body = response.json()
    assert body == {"status": "ok"}


def test_readiness_503_when_check_fails(test_app, health_checks_cleanup):
    """Test that readiness returns 503 when a check fails."""
    from fastapi.testclient import TestClient
    from sqlalchemy.orm import Session

    from app.api.v1.dependencies import get_db_session

    # Override DB dependency to return a failing session
    def failing_db():
        mock_session = Mock(spec=Session)
        yield mock_session

    test_app.dependency_overrides[get_db_session] = failing_db

    # Register a failing check
    health_service.register_check("test_failing", lambda session: False)

    client = TestClient(test_app, raise_server_exceptions=False)
    response = client.get("/api/v1/health/ready")

    assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
    body = response.json()
    assert body["error"]["code"] == "SERVICE_UNAVAILABLE"

    # Clean up
    test_app.dependency_overrides.clear()


def test_readiness_503_when_custom_check_fails(test_app, health_checks_cleanup):
    """Test that readiness returns 503 when a custom registered check fails."""
    from fastapi.testclient import TestClient
    from sqlalchemy.orm import Session

    from app.api.v1.dependencies import get_db_session

    # Override DB dependency
    def mock_db():
        mock_session = Mock(spec=Session)
        yield mock_session

    test_app.dependency_overrides[get_db_session] = mock_db

    # Clear checks and register a passing and failing check
    health_service._readiness_checks.clear()
    health_service.register_check("passing", lambda session: True)
    health_service.register_check("failing", lambda session: False)

    client = TestClient(test_app, raise_server_exceptions=False)
    response = client.get("/api/v1/health/ready")

    assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
    body = response.json()
    assert body["error"]["code"] == "SERVICE_UNAVAILABLE"

    # Clean up
    test_app.dependency_overrides.clear()


@pytest.mark.db
def test_readiness_200_with_real_postgres(
    initialized_db, db_session, client, health_checks_cleanup
):
    """Test that readiness returns 200 with real PostgreSQL."""
    health_service._readiness_checks.clear()

    from app.repositories import health_repository

    health_service.register_check("database", health_repository.ping)

    response = client.get("/api/v1/health/ready")

    assert response.status_code == status.HTTP_200_OK
    body = response.json()
    assert body == {"status": "ok", "checks": {"database": "ok"}}


@pytest.mark.db
def test_health_repository_ping_with_real_postgres(db_session):
    """Test that health_repository.ping succeeds with real PostgreSQL."""
    from app.repositories import health_repository

    result = health_repository.ping(db_session)
    assert result is True


def test_readiness_503_fast_when_database_unreachable(settings_factory, health_checks_cleanup):
    """Test that readiness returns 503 promptly when database is unreachable."""
    import time

    from fastapi.testclient import TestClient

    from app.main import create_app
    from app.repositories import health_repository

    # Use an unreachable database URL (closed port)
    settings = settings_factory(
        APP_ENV="test",
        DATABASE_URL="postgresql+psycopg://rahbar:rahbar@127.0.0.1:1/rahbar",
        FIREBASE_PROJECT_ID="test-project",
    )

    app = create_app(settings)

    # Clear and register database check
    health_service._readiness_checks.clear()
    health_service.register_check("database", health_repository.ping)

    # Use context manager to ensure lifespan runs
    with TestClient(app, raise_server_exceptions=False) as client:
        start = time.perf_counter()
        response = client.get("/api/v1/health/ready")
        elapsed = time.perf_counter() - start

    # Assert fast response (< 8 seconds)
    assert elapsed < 8.0, f"Readiness took {elapsed:.1f}s, expected < 8s"

    # Assert 503 error
    assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE

    body = response.json()
    assert body["error"]["code"] == "SERVICE_UNAVAILABLE"

    # Details should name the failed check
    details_str = str(body)
    assert "database" in details_str.lower()

    # Must not leak credentials or connection details
    assert "rahbar:rahbar" not in details_str
    assert "127.0.0.1" not in details_str
    assert "postgresql" not in details_str.lower() or "postgresql://" not in details_str

    # Exactly one x-request-id header
    request_id_headers = response.headers.get_list("x-request-id")
    assert len(request_id_headers) == 1
    assert request_id_headers[0] == body["error"]["request_id"]


def test_unreachable_database_logs_no_password(settings_factory, health_checks_cleanup, capsys):
    """Test that unreachable database errors do not log passwords."""
    from fastapi.testclient import TestClient

    from app.main import create_app
    from app.repositories import health_repository

    # Use unreachable database URL with password in it
    settings = settings_factory(
        APP_ENV="test",
        DATABASE_URL="postgresql+psycopg://rahbar:rahbar@127.0.0.1:1/rahbar",
        FIREBASE_PROJECT_ID="test-project",
    )

    app = create_app(settings)

    health_service._readiness_checks.clear()
    health_service.register_check("database", health_repository.ping)

    with TestClient(app, raise_server_exceptions=False) as client:
        client.get("/api/v1/health/ready")

    # Capture log output
    captured = capsys.readouterr()
    combined_output = captured.out + captured.err

    # Password must not appear in logs
    assert "rahbar:rahbar" not in combined_output


def test_readiness_200_with_one_passing_check(test_app, health_checks_cleanup):
    """Test that readiness returns 200 with one passing check (no PostgreSQL)."""
    from fastapi.testclient import TestClient
    from sqlalchemy.orm import Session

    from app.api.v1.dependencies import get_db_session

    # Override DB dependency
    def mock_db():
        mock_session = Mock(spec=Session)
        yield mock_session

    test_app.dependency_overrides[get_db_session] = mock_db

    # Clear checks and register one passing check
    health_service._readiness_checks.clear()
    health_service.register_check("test_check", lambda session: True)

    client = TestClient(test_app, raise_server_exceptions=False)
    response = client.get("/api/v1/health/ready")

    assert response.status_code == status.HTTP_200_OK
    body = response.json()
    assert body == {"status": "ok", "checks": {"test_check": "ok"}}

    # Clean up
    test_app.dependency_overrides.clear()


def test_readiness_200_with_two_passing_checks(test_app, health_checks_cleanup):
    """Test that readiness returns 200 with two passing checks (no PostgreSQL)."""
    from fastapi.testclient import TestClient
    from sqlalchemy.orm import Session

    from app.api.v1.dependencies import get_db_session

    # Override DB dependency
    def mock_db():
        mock_session = Mock(spec=Session)
        yield mock_session

    test_app.dependency_overrides[get_db_session] = mock_db

    # Clear checks and register two passing checks
    health_service._readiness_checks.clear()
    health_service.register_check("check_alpha", lambda session: True)
    health_service.register_check("check_beta", lambda session: True)

    client = TestClient(test_app, raise_server_exceptions=False)
    response = client.get("/api/v1/health/ready")

    assert response.status_code == status.HTTP_200_OK
    body = response.json()
    assert body == {"status": "ok", "checks": {"check_alpha": "ok", "check_beta": "ok"}}

    # Clean up
    test_app.dependency_overrides.clear()
