"""Financial profile schemas."""

from __future__ import annotations

from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

from pydantic import BaseModel, ConfigDict, Field, field_serializer

from app.core.enums import Horizon, RiskTolerance

MAX_MONTHLY_AMOUNT = Decimal("100000000")
MAX_SAVINGS = Decimal("10000000000")
MAX_DEPENDENTS = 20
DISPLAY_QUANTUM = Decimal("0.01")


def _to_display(value: Decimal) -> str:
    """Quantize to 2 decimals with ROUND_HALF_UP for JSON output."""
    return str(value.quantize(DISPLAY_QUANTUM, rounding=ROUND_HALF_UP))


class ProfileRequest(BaseModel):
    """Request body for PUT /profile (full replacement)."""

    model_config = ConfigDict(extra="forbid")

    monthly_income: Decimal = Field(gt=Decimal(0), le=MAX_MONTHLY_AMOUNT)
    monthly_expenses: Decimal = Field(ge=Decimal(0), le=MAX_MONTHLY_AMOUNT)
    dependents: int = Field(ge=0, le=MAX_DEPENDENTS)
    existing_savings: Decimal = Field(ge=Decimal(0), le=MAX_SAVINGS)
    risk_tolerance: RiskTolerance
    horizon: Horizon


class ProfileResponse(BaseModel):
    """Saved profile plus computed metrics; money and ratios are JSON strings."""

    monthly_income: Decimal
    monthly_expenses: Decimal
    dependents: int
    existing_savings: Decimal
    risk_tolerance: RiskTolerance
    horizon: Horizon
    investable_surplus: Decimal
    recommended_emergency_reserve: Decimal
    emergency_ratio: Decimal | None
    liquidity_priority: bool
    updated_at: datetime

    @field_serializer(
        "monthly_income",
        "monthly_expenses",
        "existing_savings",
        "investable_surplus",
        "recommended_emergency_reserve",
    )
    def serialize_money(self, value: Decimal) -> str:
        """Serialize money as a 2-decimal string."""
        return _to_display(value)

    @field_serializer("emergency_ratio")
    def serialize_ratio(self, value: Decimal | None) -> str | None:
        """Serialize the ratio as a 2-decimal string, or null."""
        return None if value is None else _to_display(value)
