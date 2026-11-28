"""Unit tests for logging functionality."""

from __future__ import annotations

import json
import logging

import pytest

from app.core.logging import (
    JSONFormatter,
    _redact_sensitive_data,
    configure_logging,
    request_id_var,
)


@pytest.fixture(autouse=True)
def reset_request_id():
    """Reset request_id_var after each test."""
    yield
    request_id_var.set(None)


def test_json_formatter_formats_record():
    """Test that JSONFormatter produces valid JSON from a LogRecord."""
    formatter = JSONFormatter()
    record = logging.LogRecord(
        name="test.logger",
        level=logging.INFO,
        pathname="test.py",
        lineno=42,
        msg="Test message",
        args=(),
        exc_info=None,
    )

    output = formatter.format(record)
    log_data = json.loads(output)

    assert "timestamp" in log_data
    assert log_data["level"] == "INFO"
    assert log_data["logger"] == "test.logger"
    assert log_data["message"] == "Test message"


def test_configure_logging_produces_json(capsys):
    """Test that configure_logging emits valid JSON."""
    configure_logging("INFO")
    logger = logging.getLogger("test")

    logger.info("Test message")

    captured = capsys.readouterr()
    log_line = captured.out.strip()
    log_data = json.loads(log_line)

    assert "timestamp" in log_data
    assert "level" in log_data
    assert "message" in log_data
    assert log_data["message"] == "Test message"


def test_taskname_not_in_output():
    """Test that taskName field is not included in JSON output."""
    formatter = JSONFormatter()
    record = logging.LogRecord(
        name="test.logger",
        level=logging.INFO,
        pathname="test.py",
        lineno=42,
        msg="Test message",
        args=(),
        exc_info=None,
    )
    # Simulate Python 3.12+ taskName field
    record.taskName = "anyio.some_task"

    output = formatter.format(record)
    log_data = json.loads(output)

    assert "taskName" not in log_data


def test_secrets_redacted_in_nested_dict():
    """Test that secrets are redacted in nested dictionaries."""
    data = {
        "user": "alice",
        "authorization": "Bearer token123",
        "nested": {
            "api_key": "secret123",
            "value": 42,
        },
        "list": [{"password": "pass123", "email": "user@example.com"}],
    }

    redacted = _redact_sensitive_data(data)

    assert redacted["user"] == "alice"
    assert redacted["authorization"] == "***REDACTED***"
    assert redacted["nested"]["api_key"] == "***REDACTED***"
    assert redacted["nested"]["value"] == 42
    assert redacted["list"][0]["password"] == "***REDACTED***"  # noqa: S105
    assert redacted["list"][0]["email"] == "user@example.com"


def test_financial_keys_redacted():
    """Test that financial keys are redacted."""
    data = {
        "user_id": "123",
        "monthly_income": 50000,
        "monthly_expenses": 30000,
        "existing_savings": 100000,
        "buy_price_pkr": 25000,
        "entered_price_pkr": 25000,
    }

    redacted = _redact_sensitive_data(data)

    assert redacted["user_id"] == "123"
    assert redacted["monthly_income"] == "***REDACTED***"
    assert redacted["monthly_expenses"] == "***REDACTED***"
    assert redacted["existing_savings"] == "***REDACTED***"
    assert redacted["buy_price_pkr"] == "***REDACTED***"
    assert redacted["entered_price_pkr"] == "***REDACTED***"


def test_request_id_included_in_formatter():
    """Test that request ID is included when formatting a record."""
    formatter = JSONFormatter()
    request_id_var.set("test-request-id-123")

    record = logging.LogRecord(
        name="test.logger",
        level=logging.INFO,
        pathname="test.py",
        lineno=42,
        msg="Test with request ID",
        args=(),
        exc_info=None,
    )

    output = formatter.format(record)
    log_data = json.loads(output)

    assert log_data["request_id"] == "test-request-id-123"


def test_database_url_never_logged():
    """Test that database_url is redacted in log output."""
    formatter = JSONFormatter()
    database_url = "postgresql://user:secret@localhost/db"

    record = logging.LogRecord(
        name="test.logger",
        level=logging.INFO,
        pathname="test.py",
        lineno=42,
        msg="Processing",
        args=(),
        exc_info=None,
    )
    # Add extra field with database_url
    record.database_url = database_url

    output = formatter.format(record)
    log_data = json.loads(output)

    assert log_data["database_url"] == "***REDACTED***"
    assert "secret" not in output
