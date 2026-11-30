"""Gold price history model."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import Date, Index, Numeric, desc
from sqlalchemy.dialects.postgresql import ENUM, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import PriceSource
from app.models.base import Base


class GoldPriceHistory(Base):
    __tablename__ = "gold_price_history"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    price_date: Mapped[date] = mapped_column(Date, nullable=False)
    usd_per_oz: Mapped[Decimal | None] = mapped_column(Numeric(12, 4))
    usd_pkr: Mapped[Decimal | None] = mapped_column(Numeric(10, 4))
    pkr_per_gram: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    source: Mapped[PriceSource] = mapped_column(
        ENUM(PriceSource, name="pricesource", create_type=False),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        nullable=False, default=lambda: datetime.now(tz=UTC)
    )

    __table_args__ = (
        Index(
            "ix_gold_price_history_price_date_desc",
            desc("price_date"),
            unique=True,
            postgresql_using="btree",
        ),
    )
