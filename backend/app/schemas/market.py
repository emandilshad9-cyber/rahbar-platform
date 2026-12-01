"""Market data schemas: money and percentages are JSON strings."""

from __future__ import annotations

from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum

from pydantic import BaseModel, field_serializer

DISPLAY_QUANTUM = Decimal("0.01")

PRICE_DISCLAIMER = (
    "Indicative benchmark values derived from international spot gold and USD/PKR "
    "exchange rates. Local dealer (sarafa) prices may differ due to premiums, spreads "
    "and making charges. Educational information only, not licensed investment advice. "
    "No forecasts or price targets are provided."
)


def _to_display(value: Decimal) -> str:
    """Quantize to 2 decimals with ROUND_HALF_UP for JSON output."""
    return str(value.quantize(DISPLAY_QUANTUM, rounding=ROUND_HALF_UP))


class PriceOrigin(StrEnum):
    """Which rung of the fallback chain served the response."""

    LIVE_API = "LIVE_API"
    CACHE = "CACHE"
    HISTORY_FALLBACK = "HISTORY_FALLBACK"


class HistoryRange(StrEnum):
    """Selectable history ranges."""

    ONE_MONTH = "1M"
    THREE_MONTHS = "3M"
    SIX_MONTHS = "6M"
    ONE_YEAR = "1Y"
    ALL = "ALL"


class PriceChange(BaseModel):
    """Percentage change over one window; historical fact only, never a forecast."""

    window: str
    available: bool
    reason: str | None
    from_date: date | None
    from_price: Decimal | None
    to_price: Decimal | None
    change_pct: Decimal | None

    @field_serializer("from_price", "to_price", "change_pct")
    def serialize_optional_decimal(self, value: Decimal | None) -> str | None:
        """Serialize an optional Decimal as a 2-decimal string."""
        return None if value is None else _to_display(value)


class GoldCurrentResponse(BaseModel):
    """Current indicative gold benchmark price with change analytics."""

    pkr_per_tola: Decimal
    pkr_per_10g: Decimal
    pkr_per_gram: Decimal
    usd_per_oz: Decimal | None
    usd_pkr: Decimal | None
    price_date: date
    fetched_at: datetime
    source: PriceOrigin
    is_stale: bool
    changes: list[PriceChange]
    high_365d: Decimal | None
    low_365d: Decimal | None
    disclaimer: str = PRICE_DISCLAIMER

    @field_serializer("pkr_per_tola", "pkr_per_10g", "pkr_per_gram")
    def serialize_money(self, value: Decimal) -> str:
        """Serialize money as a 2-decimal string."""
        return _to_display(value)

    @field_serializer("usd_per_oz", "usd_pkr", "high_365d", "low_365d")
    def serialize_optional_money(self, value: Decimal | None) -> str | None:
        """Serialize optional money as a 2-decimal string."""
        return None if value is None else _to_display(value)


class GoldHistoryPoint(BaseModel):
    """One day of indicative benchmark prices."""

    date: date
    pkr_per_tola: Decimal
    pkr_per_10g: Decimal

    @field_serializer("pkr_per_tola", "pkr_per_10g")
    def serialize_money(self, value: Decimal) -> str:
        """Serialize money as a 2-decimal string."""
        return _to_display(value)


class GoldHistoryResponse(BaseModel):
    """Daily benchmark price series for the requested range."""

    range: HistoryRange
    start_date: date | None
    end_date: date | None
    count: int
    points: list[GoldHistoryPoint]
    disclaimer: str = PRICE_DISCLAIMER
