"""Chat schemas. Money and ratios inside context payloads stay strings."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.core.enums import AssetClass, MessageSender

MAX_TITLE_CHARS = 120


class SessionCreateRequest(BaseModel):
    """Request body for POST /chat/sessions."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, max_length=MAX_TITLE_CHARS)


class SessionResponse(BaseModel):
    """A chat session as returned to its owner."""

    model_config = ConfigDict(from_attributes=True)

    session_id: uuid.UUID
    title: str | None
    created_at: datetime
    updated_at: datetime


class SessionListResponse(BaseModel):
    """A page of the caller's sessions, newest activity first."""

    items: list[SessionResponse]
    total: int
    limit: int
    offset: int


class CitedSource(BaseModel):
    """A server-built citation; never taken from model output."""

    chunk_id: str
    source_title: str
    standard_reference: str
    section: str
    snippet: str
    similarity: str
    review_status: str
    shariah_certified: bool = False


class MessageResponse(BaseModel):
    """One persisted message with its audit trail."""

    model_config = ConfigDict(from_attributes=True)

    message_id: uuid.UUID
    sender: MessageSender
    content: str
    cited_sources: list[CitedSource]
    guard_flags: list[str]
    llm_model: str | None
    latency_ms: int | None
    created_at: datetime


class MessageListResponse(BaseModel):
    """Chronological messages for one session."""

    session_id: uuid.UUID
    items: list[MessageResponse]
    total: int


class ChatMessageRequest(BaseModel):
    """Request body for POST /chat/message."""

    model_config = ConfigDict(extra="forbid")

    session_id: uuid.UUID
    query: str
    asset_filter: AssetClass | None = None


class ChatMessageResponse(BaseModel):
    """The advisor's answer plus everything needed to audit it."""

    message_id: uuid.UUID
    session_id: uuid.UUID
    response: str
    cited_sources: list[CitedSource]
    guard_flags: list[str]
    llm_model: str | None
    latency_ms: int
    grounded: bool
    refused: bool
    degraded: bool
    disclaimer: str
