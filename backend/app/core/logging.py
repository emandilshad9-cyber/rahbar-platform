"""Structured JSON logging with secrets redaction."""

from __future__ import annotations

import json
import logging
import sys
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any  # noqa: ANN401

# Context variable for request ID
request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)

# Keys that contain sensitive information
SENSITIVE_KEYS = {
    "authorization",
    "token",
    "api_key",
    "password",
    "secret",
    "credential",
    "monthly_income",
    "monthly_expenses",
    "existing_savings",
    "buy_price_pkr",
    "entered_price_pkr",
    "database_url",
    "dsn",
}


def _redact_sensitive_data(obj: Any) -> Any:  # noqa: ANN401
    """Recursively redact sensitive values from data structures."""
    if isinstance(obj, dict):
        return {
            key: (
                "***REDACTED***"
                if any(s in key.lower() for s in SENSITIVE_KEYS)
                else _redact_sensitive_data(value)
            )
            for key, value in obj.items()
        }
    elif isinstance(obj, (list, tuple)):
        return type(obj)(_redact_sensitive_data(item) for item in obj)
    return obj


class JSONFormatter(logging.Formatter):
    """Format log records as JSON with redaction."""

    # Reserved fields that should not be included in extra
    RESERVED_FIELDS = {
        "name",
        "msg",
        "args",
        "created",
        "filename",
        "funcName",
        "levelname",
        "levelno",
        "lineno",
        "module",
        "msecs",
        "message",
        "pathname",
        "process",
        "processName",
        "relativeCreated",
        "thread",
        "threadName",
        "exc_info",
        "exc_text",
        "stack_info",
        "taskName",  # Python 3.12+ field
    }

    def format(self, record: logging.LogRecord) -> str:
        """Format a log record as a JSON object."""
        log_data = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        # Add request ID if available
        request_id = request_id_var.get()
        if request_id:
            log_data["request_id"] = request_id

        # Add extra fields (excluding standard and reserved ones)
        for key, value in record.__dict__.items():
            if key not in self.RESERVED_FIELDS:
                log_data[key] = value

        # Redact sensitive data
        log_data = _redact_sensitive_data(log_data)

        # Add exception info if present
        if record.exc_info:
            log_data["exc_info"] = self.formatException(record.exc_info)

        return json.dumps(log_data, default=str)


def configure_logging(level: str = "INFO") -> None:
    """Configure application logging with JSON formatter."""
    # Remove all existing handlers
    root_logger = logging.getLogger()
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)

    # Create console handler with JSON formatter
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JSONFormatter())

    # Configure root logger
    root_logger.addHandler(handler)
    root_logger.setLevel(level)

    # Route uvicorn loggers through our configuration
    for logger_name in ["uvicorn", "uvicorn.error", "uvicorn.access"]:
        logger = logging.getLogger(logger_name)
        logger.handlers = []
        logger.propagate = True

    # Disable uvicorn.access (we log requests in middleware)
    logging.getLogger("uvicorn.access").disabled = True
