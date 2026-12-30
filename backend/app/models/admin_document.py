"""Admin document model for ingested documents."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import ENUM, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import DocumentStatus, IngestionMode, SourceType
from app.models.base import Base


class AdminDocument(Base):
    __tablename__ = "admin_documents"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    source_type: Mapped[SourceType] = mapped_column(
        ENUM(SourceType, name="sourcetype", create_type=False),
        nullable=False,
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    ingestion_mode: Mapped[IngestionMode | None] = mapped_column(
        ENUM(IngestionMode, name="ingestionmode", create_type=False),
        nullable=True,
    )
    version_number: Mapped[int] = mapped_column(nullable=False, default=1)
    is_active: Mapped[bool] = mapped_column(nullable=False, default=False)
    status: Mapped[DocumentStatus] = mapped_column(
        ENUM(DocumentStatus, name="documentstatus", create_type=False),
        nullable=False,
        default=DocumentStatus.STAGED,
        server_default="STAGED",
    )
    chunk_count: Mapped[int | None] = mapped_column(nullable=True)
    row_count: Mapped[int | None] = mapped_column(nullable=True)
    metadata_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    staged_content_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    parsed_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    uploaded_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        nullable=False, default=lambda: datetime.now(tz=UTC)
    )
    activated_at: Mapped[datetime | None] = mapped_column(nullable=True)

    __table_args__ = (
        Index("ix_admin_documents_source_type", "source_type"),
        Index("ix_admin_documents_status", "status"),
        Index("ix_admin_documents_is_active", "is_active"),
        Index("ix_admin_documents_file_hash", "file_hash"),
    )
