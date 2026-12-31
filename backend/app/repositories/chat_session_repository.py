"""Chat session repository."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import func, select

from app.models.chat_session import ChatSession

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def create(session: Session, user_id: uuid.UUID, title: str | None = None) -> ChatSession:
    """Create a new chat session."""
    chat_session = ChatSession(user_id=user_id, title=title)
    session.add(chat_session)
    session.flush()
    return chat_session


def get_for_user(session: Session, session_id: uuid.UUID, user_id: uuid.UUID) -> ChatSession | None:
    """Get a specific chat session for a user."""
    stmt = select(ChatSession).where(
        ChatSession.id == session_id,
        ChatSession.user_id == user_id,
    )
    return session.scalar(stmt)


def list_for_user(
    session: Session, user_id: uuid.UUID, limit: int = 100, offset: int = 0
) -> list[ChatSession]:
    """List chat sessions for a user, newest updated first."""
    stmt = (
        select(ChatSession)
        .where(ChatSession.user_id == user_id)
        .order_by(ChatSession.updated_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(session.scalars(stmt))


def delete_for_user(session: Session, session_id: uuid.UUID, user_id: uuid.UUID) -> bool:
    """Delete a chat session for a user."""
    chat_session = get_for_user(session, session_id, user_id)
    if chat_session is None:
        return False
    session.delete(chat_session)
    session.flush()
    return True


def touch(session: Session, session_id: uuid.UUID, user_id: uuid.UUID) -> bool:
    """Update the updated_at timestamp of a chat session."""
    chat_session = get_for_user(session, session_id, user_id)
    if chat_session is None:
        return False
    chat_session.updated_at = datetime.now(tz=UTC)
    session.flush()
    return True


def count_all(session: Session) -> int:
    """Count all chat sessions."""
    stmt = select(func.count()).select_from(ChatSession)
    return session.execute(stmt).scalar_one()
