"""Portfolio holding model."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, ForeignKey, Index, Numeric, String
from sqlalchemy.dialects.postgresql import ENUM, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import AssetClass, EntryUnit
from app.models.base import Base


class PortfolioHolding(Base):
    __tablename__ = "portfolio_holdings"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    asset_class: Mapped[AssetClass] = mapped_column(
        ENUM(AssetClass, name="assetclass", create_type=False),
        nullable=False,
    )
    asset_symbol: Mapped[str | None] = mapped_column(String)
    asset_name: Mapped[str | None] = mapped_column(String)
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)
    buy_price_pkr: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)
    entered_quantity: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)
    entered_price_pkr: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)
    entered_unit: Mapped[EntryUnit] = mapped_column(
        ENUM(EntryUnit, name="entryunit", create_type=False),
        nullable=False,
    )
    purchase_date: Mapped[date] = mapped_column(Date, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        nullable=False, default=lambda: datetime.now(tz=UTC)
    )

    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("buy_price_pkr > 0", name="buy_price_positive"),
        CheckConstraint("entered_quantity > 0", name="entered_quantity_positive"),
        CheckConstraint("entered_price_pkr > 0", name="entered_price_positive"),
        Index("ix_portfolio_holdings_user_id", "user_id"),
    )
