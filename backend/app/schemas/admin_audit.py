"""Admin audit schemas for AI message review."""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel

from app.core.enums import AuditStatus
from app.schemas.chat import CitedSource


class AuditMessageRecord(BaseModel):
    """A chat message record for audit review."""

    message_id: uuid.UUID
    session_id: uuid.UUID
    sender: Literal["USER", "ASSISTANT"]
    content: str
    audit_status: AuditStatus
    reviewer_notes: str | None
    cited_sources: list[CitedSource]
    guard_flags: list[str]
    created_at: str
    user_email: str | None


class AuditMessagesListResponse(BaseModel):
    """Paginated list of audit message records."""

    items: list[AuditMessageRecord]
    total: int
    limit: int
    offset: int


class UpdateAuditStatusRequest(BaseModel):
    """Request payload for updating message audit status."""

    audit_status: AuditStatus
    reviewer_notes: str | None = None
