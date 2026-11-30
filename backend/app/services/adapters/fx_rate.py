"""USD/PKR exchange rate providers.

The rate comes only from open.er-api.com `rates.PKR`, which is already PKR per
one USD and is used without inversion. The metals.dev `currencies.PKR` field is
the inverse (USD per PKR) and is never used.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Protocol, runtime_checkable

from app.services.adapters.provider_http import (
    ProviderError,
    fetch_json,
    require_positive_decimal,
)

ER_API_URL = "https://open.er-api.com/v6/latest/USD"
ER_API_PROVIDER = "open.er-api.com"
MOCK_PROVIDER = "mock-fx"
MOCK_USD_PKR = Decimal("276.488833")


@dataclass(frozen=True)
class FxQuote:
    """Exchange rate expressed as PKR per one USD."""

    usd_pkr: Decimal
    provider: str


@runtime_checkable
class FxAdapter(Protocol):
    """Returns the current USD/PKR rate as PKR per one USD."""

    def fetch(self) -> FxQuote:
        """Fetch the current USD/PKR rate."""
        ...


class MockFxAdapter:
    """Deterministic USD/PKR rate for offline development and tests."""

    def __init__(self, usd_pkr: Decimal = MOCK_USD_PKR) -> None:
        """Store the fixed rate this adapter returns."""
        self._usd_pkr = usd_pkr

    def fetch(self) -> FxQuote:
        """Return the configured fixed rate."""
        return FxQuote(usd_pkr=self._usd_pkr, provider=MOCK_PROVIDER)


class ErApiFxAdapter:
    """Reads USD/PKR from open.er-api.com."""

    def __init__(self, sleep: Callable[[float], None] = time.sleep) -> None:
        """The free endpoint needs no API key."""
        self._sleep = sleep

    def fetch(self) -> FxQuote:
        """Fetch `rates.PKR` as PKR per one USD, without inversion."""
        payload = fetch_json(ER_API_PROVIDER, ER_API_URL, sleep=self._sleep)
        return parse_fx_payload(payload)


def parse_fx_payload(payload: dict[str, Any]) -> FxQuote:
    """Parse an open.er-api.com payload; used by adapter tests against real fixtures."""
    if payload.get("result") != "success":
        raise ProviderError(ER_API_PROVIDER)

    if payload.get("base_code") != "USD":
        raise ProviderError(ER_API_PROVIDER)

    rates = payload.get("rates")
    if not isinstance(rates, dict):
        raise ProviderError(ER_API_PROVIDER)

    usd_pkr = require_positive_decimal(ER_API_PROVIDER, "rates.PKR", rates.get("PKR"))
    return FxQuote(usd_pkr=usd_pkr, provider=ER_API_PROVIDER)
