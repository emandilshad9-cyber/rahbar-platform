"""Chat message model."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, SmallInteger, String, Text
from sqlalchemy.dialects.postgresql import ENUM, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import AuditStatus, MessageSender
from app.models.base import Base


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("chat_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    sender: Mapped[MessageSender] = mapped_column(
        ENUM(MessageSender, name="messagesender", create_type=False),
        nullable=False,
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    retrieved_sources: Mapped[list[Any] | None] = mapped_column(JSONB)
    guard_flags: Mapped[list[Any] | None] = mapped_column(JSONB)
    llm_model: Mapped[str | None] = mapped_column(String)
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    feedback_rating: Mapped[int | None] = mapped_column(SmallInteger)
    audit_status: Mapped[AuditStatus] = mapped_column(
        ENUM(AuditStatus, name="auditstatus", create_type=False),
        nullable=False,
        default=AuditStatus.PENDING,
        server_default="PENDING",
    )
    reviewer_notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        nullable=False, default=lambda: datetime.now(tz=UTC)
    )

    __table_args__ = (
        CheckConstraint("feedback_rating IN (-1, 1)", name="feedback_rating_values"),
        Index("ix_chat_messages_session_id", "session_id"),
        Index("ix_chat_messages_audit_status", "audit_status"),
    )
