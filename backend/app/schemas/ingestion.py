"""Schemas for admin document ingestion."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.core.enums import (
    DocumentStatus,
    IngestionAction,
    IngestionLogStatus,
    IngestionMode,
    SourceType,
)


class StageDocumentRequest(BaseModel):
    """Request body for staging a document (title and source_type, file via form)."""

    title: str = Field(..., min_length=1, max_length=500)
    source_type: SourceType


class PreviewStats(BaseModel):
    """Preview statistics for a staged document."""

    char_count: int
    chunk_count: int | None = None
    row_count: int | None = None
    columns: list[str] | None = None
    sample_rows: list[dict] | None = None
    is_duplicate: bool = False
    duplicate_of_id: uuid.UUID | None = None


class StageDocumentResponse(BaseModel):
    """Response after staging a document."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    source_type: SourceType
    filename: str
    content_type: str
    file_hash: str
    status: DocumentStatus
    preview_stats: PreviewStats
    created_at: datetime


class CommitRequest(BaseModel):
    """Request to commit a staged document."""

    mode: IngestionMode


class CommitResponse(BaseModel):
    """Response after committing a document."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    source_type: SourceType
    status: DocumentStatus
    ingestion_mode: IngestionMode
    version_number: int
    is_active: bool
    chunk_count: int | None = None
    row_count: int | None = None
    activated_at: datetime | None = None
    superseded_document_ids: list[uuid.UUID] = Field(default_factory=list)


class RollbackRequest(BaseModel):
    """Request to rollback to a specific document version.

    Currently no parameters required, but kept as explicit model
    for future extensibility and consistent API patterns.
    """

    model_config = ConfigDict(extra="forbid")


class RollbackResponse(BaseModel):
    """Response after rolling back a document."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    source_type: SourceType
    status: DocumentStatus
    version_number: int
    is_active: bool
    reactivated_from_status: DocumentStatus
    superseded_document_ids: list[uuid.UUID] = Field(default_factory=list)


class DocumentSummary(BaseModel):
    """Summary of a document for list responses."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    source_type: SourceType
    filename: str
    status: DocumentStatus
    version_number: int
    is_active: bool
    chunk_count: int | None = None
    row_count: int | None = None
    created_at: datetime
    activated_at: datetime | None = None


class DocumentListResponse(BaseModel):
    """Paginated list of documents."""

    documents: list[DocumentSummary]
    total: int
    page: int
    page_size: int


class VersionHistoryItem(BaseModel):
    """An item in document version history."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    version_number: int
    status: DocumentStatus
    is_active: bool
    ingestion_mode: IngestionMode | None = None
    created_at: datetime
    activated_at: datetime | None = None


class DocumentDetailResponse(BaseModel):
    """Detailed response for a single document."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    source_type: SourceType
    filename: str
    content_type: str
    file_hash: str
    ingestion_mode: IngestionMode | None = None
    version_number: int
    is_active: bool
    status: DocumentStatus
    chunk_count: int | None = None
    row_count: int | None = None
    metadata_json: dict | None = None
    uploaded_by: uuid.UUID | None = None
    created_at: datetime
    activated_at: datetime | None = None
    version_history: list[VersionHistoryItem] = Field(default_factory=list)


class IngestionLogResponse(BaseModel):
    """Response for an ingestion log entry."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    document_id: uuid.UUID | None = None
    action: IngestionAction
    actor_user_id: uuid.UUID | None = None
    status: IngestionLogStatus
    summary_json: dict | None = None
    error_message: str | None = None
    created_at: datetime


class IngestionLogListResponse(BaseModel):
    """List of ingestion logs."""

    logs: list[IngestionLogResponse]
    total: int
    page: int
    page_size: int


class DeleteStagedResponse(BaseModel):
    """Response after deleting a staged document."""

    id: uuid.UUID
    deleted: bool = True
    message: str = "Staged document deleted successfully"
