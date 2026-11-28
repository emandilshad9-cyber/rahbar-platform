"""Unit tests for health service."""

from __future__ import annotations

from unittest.mock import Mock

from app.services import health_service


def test_registry_runs_checks():
    """Test that registry runs registered checks."""
    # Clear registry
    health_service._readiness_checks.clear()

    # Register test checks
    health_service.register_check("check1", lambda session: True)
    health_service.register_check("check2", lambda session: True)

    mock_session = Mock()
    results = health_service.run_readiness(mock_session)

    assert results == {"check1": "ok", "check2": "ok"}


def test_failing_check_reported():
    """Test that a failing check is reported as failed."""
    health_service._readiness_checks.clear()

    health_service.register_check("passing", lambda session: True)
    health_service.register_check("failing", lambda session: False)

    mock_session = Mock()
    results = health_service.run_readiness(mock_session)

    assert results["passing"] == "ok"
    assert results["failing"] == "failed"


def test_raising_check_reported_without_exception_text():
    """Test that a raising check is reported as failed without exception text."""
    health_service._readiness_checks.clear()

    def raising_check(session):
        raise RuntimeError("Database connection failed")

    health_service.register_check("raising", raising_check)

    mock_session = Mock()
    results = health_service.run_readiness(mock_session)

    # Check is marked as failed
    assert results["raising"] == "failed"

    # Exception text should not be in the result
    # (only "failed" string, not the exception message)
    assert "Database connection failed" not in str(results)
