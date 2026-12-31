"""Macro signal model for current affairs risk tracking."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime

from sqlalchemy import CheckConstraint, Date, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import ENUM, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import MacroRiskLevel, MacroSignalStatus
from app.models.base import Base


class MacroSignal(Base):
    """Macro economic signal for risk posture adjustment."""

    __tablename__ = "macro_signals"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    source_name: Mapped[str] = mapped_column(String(160), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    risk_level: Mapped[MacroRiskLevel] = mapped_column(
        ENUM(MacroRiskLevel, name="macrorisklevel", create_type=False),
        nullable=False,
    )
    status: Mapped[MacroSignalStatus] = mapped_column(
        ENUM(MacroSignalStatus, name="macrosignalstatus", create_type=False),
        nullable=False,
        default=MacroSignalStatus.STAGED,
        server_default="STAGED",
    )
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    expiry_date: Mapped[date] = mapped_column(Date, nullable=False)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        nullable=False, default=lambda: datetime.now(tz=UTC)
    )

    __table_args__ = (
        CheckConstraint(
            "expiry_date >= effective_date",
            name="expiry_after_effective",
        ),
        Index("ix_macro_signals_status", "status"),
        Index("ix_macro_signals_expiry_date", "expiry_date"),
        Index("ix_macro_signals_risk_level", "risk_level"),
    )
