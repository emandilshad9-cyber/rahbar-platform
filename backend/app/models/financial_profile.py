"""Financial profile model."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Numeric
from sqlalchemy.dialects.postgresql import ENUM, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import Horizon, RiskTolerance
from app.models.base import Base


class FinancialProfile(Base):
    __tablename__ = "financial_profiles"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    monthly_income: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    monthly_expenses: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    dependents: Mapped[int] = mapped_column(nullable=False)
    existing_savings: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    risk_tolerance: Mapped[RiskTolerance] = mapped_column(
        ENUM(RiskTolerance, name="risktolerance", create_type=False),
        nullable=False,
    )
    horizon: Mapped[Horizon] = mapped_column(
        ENUM(Horizon, name="horizon", create_type=False),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        nullable=False, default=lambda: datetime.now(tz=UTC)
    )

    __table_args__ = (
        CheckConstraint(
            "monthly_income > 0 AND monthly_income <= 100000000",
            name="monthly_income_range",
        ),
        CheckConstraint(
            "monthly_expenses >= 0 AND monthly_expenses <= 100000000",
            name="monthly_expenses_range",
        ),
        CheckConstraint("dependents >= 0 AND dependents <= 20", name="dependents_range"),
        CheckConstraint(
            "existing_savings >= 0 AND existing_savings <= 10000000000",
            name="existing_savings_range",
        ),
    )
