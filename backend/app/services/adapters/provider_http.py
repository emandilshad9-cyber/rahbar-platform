"""Shared HTTP support for market data providers.

Never logs request URLs or API keys: provider URLs carry the key as a query
parameter, so only the exception class name is logged.
"""

from __future__ import annotations

import json
import logging
import secrets
import time
from collections.abc import Callable
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx

from app.core.errors import AppError, ErrorCode

logger = logging.getLogger(__name__)

REQUEST_TIMEOUT_SECONDS = 10
MAX_ATTEMPTS = 3
BACKOFF_BASE_SECONDS = 0.5
JITTER_MILLISECONDS = 250


class ProviderError(AppError):
    """A market data provider could not be reached or returned unusable data."""

    def __init__(self, provider: str) -> None:
        """Build a provider error that never carries a URL, key or payload."""
        super().__init__(
            code=ErrorCode.SERVICE_UNAVAILABLE,
            message=f"{provider} is temporarily unavailable",
            status_code=503,
        )
        self.provider = provider


def _backoff_seconds(attempt: int) -> float:
    """Exponential backoff with jitter; seconds are not a money value."""
    jitter = secrets.randbelow(JITTER_MILLISECONDS) / 1000
    return BACKOFF_BASE_SECONDS * (2 ** (attempt - 1)) + jitter


def fetch_json(
    provider: str,
    url: str,
    params: dict[str, str] | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, Any]:
    """GET JSON from a provider with bounded retries, parsing numbers as Decimal.

    Raises ProviderError on timeout, transport error, non-2xx status, empty body
    or malformed JSON. The URL and params are never logged.
    """
    last_exception_name = "UnknownError"

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            with httpx.Client(timeout=REQUEST_TIMEOUT_SECONDS) as client:
                response = client.get(url, params=params)
            response.raise_for_status()
            body = response.text
            if not body or not body.strip():
                raise ValueError("empty response body")
            payload = json.loads(body, parse_float=Decimal)
            if not isinstance(payload, dict):
                raise ValueError("response is not a JSON object")
        except (httpx.HTTPError, ValueError, json.JSONDecodeError) as exc:
            last_exception_name = type(exc).__name__
            logger.warning(
                "market provider request failed",
                extra={
                    "provider": provider,
                    "attempt": attempt,
                    "error_type": last_exception_name,
                },
            )
            if attempt < MAX_ATTEMPTS:
                sleep(_backoff_seconds(attempt))
            continue
        else:
            return payload

    logger.error(
        "market provider exhausted retries",
        extra={
            "provider": provider,
            "attempts": MAX_ATTEMPTS,
            "error_type": last_exception_name,
        },
    )
    raise ProviderError(provider)


def require_positive_decimal(provider: str, field: str, value: object) -> Decimal:
    """Convert a parsed JSON number to a strictly positive, finite Decimal."""
    if isinstance(value, bool) or value is None:
        raise ProviderError(provider)

    if isinstance(value, Decimal):
        number = value
    elif isinstance(value, int):
        number = Decimal(value)
    elif isinstance(value, str):
        try:
            number = Decimal(value)
        except InvalidOperation:
            raise ProviderError(provider) from None
    else:
        raise ProviderError(provider)

    if not number.is_finite() or number <= 0:
        logger.error(
            "market provider returned a non-positive value",
            extra={"provider": provider, "field": field},
        )
        raise ProviderError(provider)

    return number
