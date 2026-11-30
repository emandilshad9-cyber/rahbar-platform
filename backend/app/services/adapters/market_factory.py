"""Builds market data providers from settings."""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.services.adapters.fx_rate import ErApiFxAdapter, FxAdapter, MockFxAdapter
from app.services.adapters.gold_price import (
    GoldPriceAdapter,
    MetalsDevGoldAdapter,
    MockGoldAdapter,
)

if TYPE_CHECKING:
    from app.core.config import Settings


def build_gold_adapter(settings: Settings) -> GoldPriceAdapter:
    """Return the gold price adapter selected by GOLD_PROVIDER."""
    if settings.GOLD_PROVIDER == "metals_dev":
        return MetalsDevGoldAdapter(api_key=settings.GOLD_API_KEY.get_secret_value())
    return MockGoldAdapter()


def build_fx_adapter(settings: Settings) -> FxAdapter:
    """Return the FX adapter selected by FX_PROVIDER."""
    if settings.FX_PROVIDER == "er_api":
        return ErApiFxAdapter()
    return MockFxAdapter()
