"""Financial profile schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.core.enums import Horizon, RiskTolerance


class FinancialProfileUpsertRequest(BaseModel):
    """Request payload for creating or updating a user's financial profile."""

    monthly_income: Decimal = Field(..., gt=0, le=Decimal("100000000"))
    monthly_expenses: Decimal = Field(..., ge=0, le=Decimal("100000000"))
    dependents: int = Field(..., ge=0, le=20)
    existing_savings: Decimal = Field(..., ge=0, le=Decimal("10000000000"))
    risk_tolerance: RiskTolerance
    horizon: Horizon


class FinancialProfileResponse(BaseModel):
    """Response payload representing a user's financial profile."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    monthly_income: Decimal
    monthly_expenses: Decimal
    dependents: int
    existing_savings: Decimal
    risk_tolerance: RiskTolerance
    horizon: Horizon
    updated_at: datetime