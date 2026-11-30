"""Portfolio schemas: money, weights and percentages are JSON strings."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum

from pydantic import BaseModel, Field, field_serializer

from app.core.enums import AssetClass, EntryUnit
from app.schemas.market import PriceOrigin

DISPLAY_QUANTUM = Decimal("0.01")

PORTFOLIO_DISCLAIMER = (
    "Valuations use indicative benchmark prices derived from international spot gold "
    "and USD/PKR exchange rates, not local dealer (sarafa) quotes. Profit and loss "
    "figures are unrealised and educational only, not licensed investment advice."
)


def _to_display(value: Decimal) -> str:
    """Quantize to 2 decimals with ROUND_HALF_UP for JSON output."""
    return str(value.quantize(DISPLAY_QUANTUM, rounding=ROUND_HALF_UP))


class HoldingWarning(StrEnum):
    """Non-blocking warnings returned when a holding is saved."""

    PRICE_DEVIATION = "PRICE_DEVIATION"


class HoldingCreateRequest(BaseModel):
    """Request body for POST /portfolio/holdings."""

    model_config = {"extra": "forbid"}

    asset_class: AssetClass = AssetClass.GOLD
    quantity: Decimal = Field(gt=Decimal(0))
    unit: EntryUnit
    buy_price_pkr: Decimal = Field(gt=Decimal(0))
    purchase_date: date


class HoldingRecord(BaseModel):
    """A stored holding exactly as the user entered it, plus canonical values."""

    id: uuid.UUID
    asset_class: AssetClass
    entered_quantity: Decimal
    entered_unit: EntryUnit
    entered_price_pkr: Decimal
    purchase_date: date
    quantity_grams: Decimal
    quantity_tola: Decimal
    buy_price_per_gram: Decimal
    total_invested: Decimal
    created_at: datetime

    @field_serializer(
        "entered_quantity",
        "entered_price_pkr",
        "quantity_grams",
        "quantity_tola",
        "buy_price_per_gram",
        "total_invested",
    )
    def serialize_decimal(self, value: Decimal) -> str:
        """Serialize money and weights as 2-decimal strings."""
        return _to_display(value)


class HoldingCreateResponse(BaseModel):
    """Created holding plus any non-blocking warnings."""

    holding: HoldingRecord
    warnings: list[HoldingWarning]


class HoldingValuation(BaseModel):
    """A holding with its current valuation and unrealised profit or loss."""

    id: uuid.UUID
    asset_class: AssetClass
    entered_quantity: Decimal
    entered_unit: EntryUnit
    entered_price_pkr: Decimal
    purchase_date: date
    quantity_grams: Decimal
    quantity_tola: Decimal
    buy_price_per_gram: Decimal
    total_invested: Decimal
    current_value: Decimal
    unrealised_pl: Decimal
    unrealised_return_pct: Decimal | None
    portfolio_weight_pct: Decimal | None

    @field_serializer(
        "entered_quantity",
        "entered_price_pkr",
        "quantity_grams",
        "quantity_tola",
        "buy_price_per_gram",
        "total_invested",
        "current_value",
        "unrealised_pl",
    )
    def serialize_decimal(self, value: Decimal) -> str:
        """Serialize money and weights as 2-decimal strings."""
        return _to_display(value)

    @field_serializer("unrealised_return_pct", "portfolio_weight_pct")
    def serialize_optional_pct(self, value: Decimal | None) -> str | None:
        """Serialize an optional percentage as a 2-decimal string."""
        return None if value is None else _to_display(value)


class HoldingsPage(BaseModel):
    """A page of holdings with their valuations."""

    items: list[HoldingValuation]
    total: int
    limit: int
    offset: int


class PriceMeta(BaseModel):
    """Provenance of the benchmark price used for the valuation."""

    pkr_per_gram: Decimal
    fetched_at: datetime
    source: PriceOrigin
    is_stale: bool

    @field_serializer("pkr_per_gram")
    def serialize_price(self, value: Decimal) -> str:
        """Serialize the price as a 2-decimal string."""
        return _to_display(value)


class AllocationEntry(BaseModel):
    """Share of the portfolio held in one asset class."""

    asset_class: AssetClass
    current_value: Decimal
    weight_pct: Decimal | None

    @field_serializer("current_value")
    def serialize_value(self, value: Decimal) -> str:
        """Serialize money as a 2-decimal string."""
        return _to_display(value)

    @field_serializer("weight_pct")
    def serialize_weight(self, value: Decimal | None) -> str | None:
        """Serialize an optional percentage as a 2-decimal string."""
        return None if value is None else _to_display(value)


class PortfolioSummaryResponse(BaseModel):
    """Totals, per-holding breakdown and allocation for the caller's portfolio."""

    total_invested: Decimal
    current_value: Decimal
    net_pl: Decimal
    net_pl_pct: Decimal | None
    total_grams: Decimal
    total_tola: Decimal
    holdings_count: int
    holdings: list[HoldingValuation]
    allocation: list[AllocationEntry]
    price_meta: PriceMeta | None
    disclaimer: str = PORTFOLIO_DISCLAIMER

    @field_serializer(
        "total_invested",
        "current_value",
        "net_pl",
        "total_grams",
        "total_tola",
    )
    def serialize_decimal(self, value: Decimal) -> str:
        """Serialize money and weights as 2-decimal strings."""
        return _to_display(value)

    @field_serializer("net_pl_pct")
    def serialize_optional_pct(self, value: Decimal | None) -> str | None:
        """Serialize an optional percentage as a 2-decimal string."""
        return None if value is None else _to_display(value)
