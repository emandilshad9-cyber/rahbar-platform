"""Chat message repository."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import func, select

from app.core.enums import AuditStatus, MessageSender
from app.models.chat_message import ChatMessage

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def add(
    session: Session,
    session_id: uuid.UUID,
    sender: MessageSender,
    content: str,
    retrieved_sources: dict | None = None,
    guard_flags: dict | None = None,
    llm_model: str | None = None,
    latency_ms: int | None = None,
) -> ChatMessage:
    """Add a new message to a chat session."""
    message = ChatMessage(
        session_id=session_id,
        sender=sender,
        content=content,
        retrieved_sources=retrieved_sources,
        guard_flags=guard_flags,
        llm_model=llm_model,
        latency_ms=latency_ms,
    )
    session.add(message)
    session.flush()
    return message


def list_for_session(session: Session, session_id: uuid.UUID) -> list[ChatMessage]:
    """List all messages for a session in chronological order."""
    stmt = (
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at.asc())
    )
    return list(session.scalars(stmt))


def list_last(session: Session, session_id: uuid.UUID, n: int) -> list[ChatMessage]:
    """List the last n messages for a session in chronological order."""
    stmt = (
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at.desc())
        .limit(n)
    )
    messages = list(session.scalars(stmt))
    return list(reversed(messages))


def count_all(session: Session) -> int:
    """Count all chat messages."""
    stmt = select(func.count()).select_from(ChatMessage)
    return session.execute(stmt).scalar_one()


def count_by_audit_status(session: Session, audit_status: AuditStatus) -> int:
    """Count chat messages by audit status."""
    stmt = (
        select(func.count())
        .select_from(ChatMessage)
        .where(ChatMessage.audit_status == audit_status)
    )
    return session.execute(stmt).scalar_one()
