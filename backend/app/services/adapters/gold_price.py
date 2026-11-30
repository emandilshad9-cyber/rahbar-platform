"""Gold spot price providers.

The USD gold spot price comes only from the metals.dev `metals.gold` field,
which is quoted in USD per troy ounce.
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

METALS_DEV_URL = "https://api.metals.dev/v1/latest"
METALS_DEV_PROVIDER = "metals.dev"
MOCK_PROVIDER = "mock-gold"
MOCK_USD_PER_OZ = Decimal("3653.235")


@dataclass(frozen=True)
class GoldQuote:
    """Gold spot price in USD per troy ounce."""

    usd_per_oz: Decimal
    provider: str


@runtime_checkable
class GoldPriceAdapter(Protocol):
    """Returns the current gold spot price in USD per troy ounce."""

    def fetch(self) -> GoldQuote:
        """Fetch the current gold spot price."""
        ...


class MockGoldAdapter:
    """Deterministic gold price for offline development and tests."""

    def __init__(self, usd_per_oz: Decimal = MOCK_USD_PER_OZ) -> None:
        """Store the fixed price this adapter returns."""
        self._usd_per_oz = usd_per_oz

    def fetch(self) -> GoldQuote:
        """Return the configured fixed gold price."""
        return GoldQuote(usd_per_oz=self._usd_per_oz, provider=MOCK_PROVIDER)


class MetalsDevGoldAdapter:
    """Reads the gold spot price from metals.dev."""

    def __init__(self, api_key: str, sleep: Callable[[float], None] = time.sleep) -> None:
        """Store the API key; it is never logged or placed in an error."""
        self._api_key = api_key
        self._sleep = sleep

    def fetch(self) -> GoldQuote:
        """Fetch `metals.gold` as USD per troy ounce."""
        payload = fetch_json(
            METALS_DEV_PROVIDER,
            METALS_DEV_URL,
            params={"api_key": self._api_key, "currency": "USD", "unit": "toz"},
            sleep=self._sleep,
        )
        return parse_gold_payload(payload)


def parse_gold_payload(payload: dict[str, Any]) -> GoldQuote:
    """Parse a metals.dev payload; used by adapter tests against real fixtures."""
    metals = payload.get("metals")
    if not isinstance(metals, dict):
        raise ProviderError(METALS_DEV_PROVIDER)
    usd_per_oz = require_positive_decimal(METALS_DEV_PROVIDER, "metals.gold", metals.get("gold"))
    return GoldQuote(usd_per_oz=usd_per_oz, provider=METALS_DEV_PROVIDER)
