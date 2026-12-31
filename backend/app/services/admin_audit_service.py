"""Admin audit service for AI message review."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING, Any, Literal

from app.core.enums import AuditStatus, MessageSender
from app.core.errors import AppError, ErrorCode
from app.repositories import chat_message_repository
from app.schemas.admin_audit import (
    AuditMessageRecord,
    AuditMessagesListResponse,
    UpdateAuditStatusRequest,
)
from app.schemas.chat import CitedSource

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def _map_sender(sender: MessageSender) -> Literal["USER", "ASSISTANT"]:
    """Map internal MessageSender enum to frontend literal."""
    if sender == MessageSender.AI:
        return "ASSISTANT"
    return "USER"


def _extract_cited_sources(raw: dict[str, Any] | list[Any] | None) -> list[CitedSource]:
    """Extract cited sources from stored JSONB payload."""
    if isinstance(raw, dict):
        items = raw.get("chunks") or []
    elif isinstance(raw, list):
        items = raw
    else:
        return []

    sources: list[CitedSource] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        sources.append(
            CitedSource(
                chunk_id=str(item.get("chunk_id", "")),
                source_title=str(item.get("source_title", "")),
                standard_reference=str(item.get("standard_reference", "")),
                section=str(item.get("section", "")),
                snippet=str(item.get("snippet", "")),
                similarity=str(item.get("similarity", "")),
                review_status=str(item.get("review_status", "")),
                shariah_certified=bool(item.get("shariah_certified", False)),
            )
        )
    return sources


def _extract_guard_flags(raw: dict[str, Any] | list[Any] | None) -> list[str]:
    """Extract guard flags from stored JSONB payload."""
    if isinstance(raw, dict):
        items = raw.get("flags") or []
    elif isinstance(raw, list):
        items = raw
    else:
        return []

    return [str(flag) for flag in items]


def list_audit_messages(
    session: Session,
    limit: int = 20,
    offset: int = 0,
    status: AuditStatus | None = None,
) -> AuditMessagesListResponse:
    """List chat messages for audit review with pagination."""
    rows, total = chat_message_repository.list_for_audit(
        session, limit=limit, offset=offset, audit_status=status
    )

    items: list[AuditMessageRecord] = []
    for message, user_email in rows:
        items.append(
            AuditMessageRecord(
                message_id=message.id,
                session_id=message.session_id,
                sender=_map_sender(message.sender),
                content=message.content,
                audit_status=message.audit_status,
                reviewer_notes=message.reviewer_notes,
                cited_sources=_extract_cited_sources(message.retrieved_sources),
                guard_flags=_extract_guard_flags(message.guard_flags),
                created_at=message.created_at.isoformat(),
                user_email=user_email,
            )
        )

    return AuditMessagesListResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
    )


def update_audit_status(
    session: Session,
    message_id: uuid.UUID,
    payload: UpdateAuditStatusRequest,
) -> None:
    """Update the audit status of a chat message."""
    update_notes = "reviewer_notes" in payload.model_fields_set
    result = chat_message_repository.update_audit_status(
        session,
        message_id=message_id,
        audit_status=payload.audit_status,
        reviewer_notes=payload.reviewer_notes,
        update_notes=update_notes,
    )
    if result is None:
        raise AppError(code=ErrorCode.NOT_FOUND, message="Message not found", status_code=404)
    session.commit()
