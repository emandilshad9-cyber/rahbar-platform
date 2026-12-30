"""Ingestion log model for audit trail."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import ForeignKey, Index, Text
from sqlalchemy.dialects.postgresql import ENUM, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import IngestionAction, IngestionLogStatus
from app.models.base import Base


class IngestionLog(Base):
    __tablename__ = "ingestion_logs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("admin_documents.id", ondelete="SET NULL"),
        nullable=True,
    )
    action: Mapped[IngestionAction] = mapped_column(
        ENUM(IngestionAction, name="ingestionaction", create_type=False),
        nullable=False,
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    status: Mapped[IngestionLogStatus] = mapped_column(
        ENUM(IngestionLogStatus, name="ingestionlogstatus", create_type=False),
        nullable=False,
    )
    summary_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        nullable=False, default=lambda: datetime.now(tz=UTC)
    )

    __table_args__ = (
        Index("ix_ingestion_logs_document_id", "document_id"),
        Index("ix_ingestion_logs_created_at", "created_at"),
    )
