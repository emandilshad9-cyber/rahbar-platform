"""Chat session lifecycle, scoped to the owning user.

A session that belongs to someone else is indistinguishable from one that does
not exist: both raise 404, so existence never leaks.
"""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from app.core.errors import AppError, ErrorCode
from app.repositories import chat_message_repository, chat_session_repository
from app.schemas.chat import (
    CitedSource,
    MessageListResponse,
    MessageResponse,
    SessionListResponse,
    SessionResponse,
)

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from app.models.chat_message import ChatMessage
    from app.models.chat_session import ChatSession


def _to_session_dto(record: ChatSession) -> SessionResponse:
    return SessionResponse(
        session_id=record.id,
        title=record.title,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


def _citations_from_payload(payload: object) -> list[CitedSource]:
    """Rebuild citations from the stored JSONB payload."""
    if not isinstance(payload, dict):
        return []
    chunks = payload.get("chunks")
    if not isinstance(chunks, list):
        return []

    citations: list[CitedSource] = []
    for chunk in chunks:
        if not isinstance(chunk, dict):
            continue
        citations.append(
            CitedSource(
                chunk_id=str(chunk.get("chunk_id", "")),
                source_title=str(chunk.get("source_title", "")),
                standard_reference=str(chunk.get("standard_reference", "")),
                section=str(chunk.get("section", "")),
                snippet=str(chunk.get("snippet", "")),
                similarity=str(chunk.get("similarity", "")),
                review_status=str(chunk.get("review_status", "DRAFT")),
            )
        )
    return citations


def _flags_from_payload(payload: object) -> list[str]:
    """Rebuild guard flags from the stored JSONB payload."""
    if isinstance(payload, dict):
        flags = payload.get("flags")
        if isinstance(flags, list):
            return [str(flag) for flag in flags]
    return []


def _to_message_dto(record: ChatMessage) -> MessageResponse:
    return MessageResponse(
        message_id=record.id,
        sender=record.sender,
        content=record.content,
        cited_sources=_citations_from_payload(record.retrieved_sources),
        guard_flags=_flags_from_payload(record.guard_flags),
        llm_model=record.llm_model,
        latency_ms=record.latency_ms,
        created_at=record.created_at,
    )


def create_session(session: Session, user_id: uuid.UUID, title: str | None) -> SessionResponse:
    """Create a thread for the caller.

    Services own the transaction: this function commits.
    """
    record = chat_session_repository.create(session, user_id=user_id, title=title)
    dto = _to_session_dto(record)
    session.commit()
    return dto


def list_sessions(
    session: Session, user_id: uuid.UUID, limit: int = 20, offset: int = 0
) -> SessionListResponse:
    """Return the caller's sessions, most recently active first."""
    records = chat_session_repository.list_for_user(session, user_id, limit=limit, offset=offset)
    total = len(chat_session_repository.list_for_user(session, user_id, limit=1000, offset=0))
    return SessionListResponse(
        items=[_to_session_dto(record) for record in records],
        total=total,
        limit=limit,
        offset=offset,
    )


def list_messages(
    session: Session, user_id: uuid.UUID, session_id: uuid.UUID
) -> MessageListResponse:
    """Return one owned session's messages in chronological order."""
    if chat_session_repository.get_for_user(session, session_id, user_id) is None:
        raise AppError(code=ErrorCode.NOT_FOUND, status_code=404)

    records = chat_message_repository.list_for_session(session, session_id)
    return MessageListResponse(
        session_id=session_id,
        items=[_to_message_dto(record) for record in records],
        total=len(records),
    )


def delete_session(session: Session, user_id: uuid.UUID, session_id: uuid.UUID) -> None:
    """Delete one owned session and its messages.

    Services own the transaction: this function commits.
    """
    if not chat_session_repository.delete_for_user(session, session_id, user_id):
        raise AppError(code=ErrorCode.NOT_FOUND, status_code=404)
    session.commit()
