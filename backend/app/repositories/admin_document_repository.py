"""Repository for admin document and ingestion log operations."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.enums import (
    DocumentStatus,
    IngestionAction,
    IngestionLogStatus,
    IngestionMode,
    SourceType,
)
from app.models.admin_document import AdminDocument
from app.models.ingestion_log import IngestionLog


def create_staged_document(
    session: Session,
    title: str,
    source_type: SourceType,
    filename: str,
    content_type: str,
    file_hash: str,
    uploaded_by: uuid.UUID,
    chunk_count: int | None = None,
    row_count: int | None = None,
    metadata_json: dict | None = None,
    staged_content_path: str | None = None,
    parsed_text: str | None = None,
) -> AdminDocument:
    """Create a new staged document."""
    doc = AdminDocument(
        title=title,
        source_type=source_type,
        filename=filename,
        content_type=content_type,
        file_hash=file_hash,
        uploaded_by=uploaded_by,
        status=DocumentStatus.STAGED,
        is_active=False,
        version_number=1,
        chunk_count=chunk_count,
        row_count=row_count,
        metadata_json=metadata_json,
        staged_content_path=staged_content_path,
        parsed_text=parsed_text,
    )
    session.add(doc)
    session.flush()
    return doc


def get_document_by_id(session: Session, document_id: uuid.UUID) -> AdminDocument | None:
    """Get a document by ID."""
    return session.get(AdminDocument, document_id)


def get_document_by_hash(session: Session, file_hash: str) -> AdminDocument | None:
    """Get a document by file hash (returns most recent)."""
    stmt = (
        select(AdminDocument)
        .where(AdminDocument.file_hash == file_hash)
        .order_by(AdminDocument.created_at.desc())
        .limit(1)
    )
    return session.execute(stmt).scalar_one_or_none()


def get_active_documents_by_source_type(
    session: Session,
    source_type: SourceType,
) -> list[AdminDocument]:
    """Get all active documents for a source type."""
    stmt = (
        select(AdminDocument)
        .where(AdminDocument.source_type == source_type)
        .where(AdminDocument.is_active == True)  # noqa: E712
        .where(AdminDocument.status == DocumentStatus.ACTIVE)
        .order_by(AdminDocument.version_number.desc())
    )
    return list(session.execute(stmt).scalars().all())


def get_next_version_number(session: Session, source_type: SourceType) -> int:
    """Get the next version number for a source type."""
    stmt = select(func.max(AdminDocument.version_number)).where(
        AdminDocument.source_type == source_type
    )
    max_version = session.execute(stmt).scalar_one_or_none()
    return (max_version or 0) + 1


def update_document_status(
    session: Session,
    document_id: uuid.UUID,
    status: DocumentStatus,
    is_active: bool | None = None,
    ingestion_mode: IngestionMode | None = None,
    version_number: int | None = None,
    chunk_count: int | None = None,
) -> AdminDocument | None:
    """Update a document's status and related fields."""
    doc = session.get(AdminDocument, document_id)
    if doc is None:
        return None

    doc.status = status

    if is_active is not None:
        doc.is_active = is_active

    if ingestion_mode is not None:
        doc.ingestion_mode = ingestion_mode

    if version_number is not None:
        doc.version_number = version_number

    if chunk_count is not None:
        doc.chunk_count = chunk_count

    if status == DocumentStatus.ACTIVE and doc.activated_at is None:
        doc.activated_at = datetime.now(tz=UTC)

    session.flush()
    return doc


def supersede_active_documents(
    session: Session,
    source_type: SourceType,
    exclude_id: uuid.UUID | None = None,
) -> list[uuid.UUID]:
    """Mark all active documents of a source type as superseded."""
    active_docs = get_active_documents_by_source_type(session, source_type)
    superseded_ids = []

    for doc in active_docs:
        if exclude_id and doc.id == exclude_id:
            continue
        doc.status = DocumentStatus.SUPERSEDED
        doc.is_active = False
        superseded_ids.append(doc.id)

    session.flush()
    return superseded_ids


def list_documents(
    session: Session,
    source_type: SourceType | None = None,
    status: DocumentStatus | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[AdminDocument], int]:
    """List documents with optional filtering and pagination."""
    stmt = select(AdminDocument)

    if source_type is not None:
        stmt = stmt.where(AdminDocument.source_type == source_type)

    if status is not None:
        stmt = stmt.where(AdminDocument.status == status)

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = session.execute(count_stmt).scalar_one()

    stmt = stmt.order_by(AdminDocument.created_at.desc())
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)

    documents = list(session.execute(stmt).scalars().all())
    return documents, total


def get_version_history(
    session: Session,
    source_type: SourceType,
    file_hash: str | None = None,
) -> list[AdminDocument]:
    """Get version history for documents of a source type."""
    stmt = (
        select(AdminDocument)
        .where(AdminDocument.source_type == source_type)
        .order_by(AdminDocument.version_number.desc(), AdminDocument.created_at.desc())
    )

    if file_hash:
        stmt = stmt.where(AdminDocument.file_hash == file_hash)

    return list(session.execute(stmt).scalars().all())


def delete_document(session: Session, document_id: uuid.UUID) -> bool:
    """Delete a document (only for staged documents)."""
    doc = session.get(AdminDocument, document_id)
    if doc is None:
        return False

    session.delete(doc)
    session.flush()
    return True


def create_ingestion_log(
    session: Session,
    document_id: uuid.UUID,
    action: IngestionAction,
    status: IngestionLogStatus,
    actor_user_id: uuid.UUID | None = None,
    summary_json: dict[str, Any] | None = None,
    error_message: str | None = None,
) -> IngestionLog:
    """Create an ingestion log entry."""
    log = IngestionLog(
        document_id=document_id,
        action=action,
        actor_user_id=actor_user_id,
        status=status,
        summary_json=summary_json,
        error_message=error_message,
    )
    session.add(log)
    session.flush()
    return log


def list_ingestion_logs(
    session: Session,
    document_id: uuid.UUID | None = None,
    page: int = 1,
    page_size: int = 50,
) -> tuple[list[IngestionLog], int]:
    """List ingestion logs with optional filtering.

    When filtering by document_id, also matches logs where the document was
    deleted (document_id is NULL but summary_json["document_id"] matches).
    This ensures DELETE_STAGED logs remain queryable after document deletion.
    """
    stmt = select(IngestionLog)

    if document_id is not None:
        # Match either the FK column or the preserved document_id in summary_json
        # (the latter is set for DELETE_STAGED logs before the FK becomes NULL)
        stmt = stmt.where(
            or_(
                IngestionLog.document_id == document_id,
                IngestionLog.summary_json["document_id"].astext == str(document_id),
            )
        )

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = session.execute(count_stmt).scalar_one()

    stmt = stmt.order_by(IngestionLog.created_at.desc())
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)

    logs = list(session.execute(stmt).scalars().all())
    return logs, total


def count_active_by_source_type(session: Session, source_type: SourceType) -> int:
    """Count active documents by source type."""
    stmt = (
        select(func.count())
        .select_from(AdminDocument)
        .where(AdminDocument.source_type == source_type)
        .where(AdminDocument.is_active.is_(True))
        .where(AdminDocument.status == DocumentStatus.ACTIVE)
    )
    return session.execute(stmt).scalar_one()


def count_by_status(session: Session, status: DocumentStatus) -> int:
    """Count documents by status."""
    stmt = select(func.count()).select_from(AdminDocument).where(AdminDocument.status == status)
    return session.execute(stmt).scalar_one()
