"""Service layer for admin document ingestion."""

from __future__ import annotations

import hashlib
import io
import logging
import os
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, BinaryIO

from sqlalchemy.orm import Session

from app.core.enums import (
    DocumentStatus,
    IngestionAction,
    IngestionLogStatus,
    IngestionMode,
    SourceType,
)
from app.core.errors import AppError, ErrorCode
from app.repositories import admin_document_repository as doc_repo
from app.repositories.shariah_vector_repository import (
    ShariahVectorStore,
    VectorRecord,
)
from app.schemas.ingestion import (
    CommitResponse,
    DeleteStagedResponse,
    DocumentDetailResponse,
    DocumentListResponse,
    DocumentSummary,
    IngestionLogListResponse,
    IngestionLogResponse,
    PreviewStats,
    RollbackResponse,
    StageDocumentResponse,
    VersionHistoryItem,
)
from app.services.document_parsers import ParseError, estimate_chunk_count, parse_document

if TYPE_CHECKING:
    from app.core.config import Settings
    from app.services.adapters.embedding import EmbeddingAdapter

logger = logging.getLogger(__name__)

CHUNK_MAX_WORDS = 600
CHUNK_OVERLAP = 100


class IngestionError(Exception):
    """Error during ingestion process."""

    pass


def compute_file_hash(content: bytes) -> str:
    """Compute SHA-256 hash of file content."""
    return hashlib.sha256(content).hexdigest()


def split_text_into_chunks(
    text: str,
    max_words: int = CHUNK_MAX_WORDS,
    overlap: int = CHUNK_OVERLAP,
) -> list[str]:
    """Split text into overlapping chunks."""
    words = text.split()
    if len(words) <= max_words:
        return [text]

    chunks = []
    start = 0
    step = max_words - overlap

    while start < len(words):
        end = start + max_words
        chunk_words = words[start:end]
        chunks.append(" ".join(chunk_words))
        if end >= len(words):
            break
        start += step

    return chunks


def _sanitize_filename(filename: str) -> str:
    """Sanitize filename by stripping directory components and validating."""
    # Normalize backslashes to forward slashes for cross-platform compatibility
    # (on Linux, Path("C:\\Windows\\file.txt").name does not strip backslash dirs)
    safe_name = Path(filename.replace("\\", "/")).name

    if not safe_name or safe_name in (".", ".."):
        raise AppError(
            code=ErrorCode.VALIDATION_ERROR,
            message="Invalid filename",
            status_code=422,
        )

    return safe_name


def _validate_staging_path(staging_dir: Path, staged_path: Path) -> None:
    """Ensure staged path is strictly inside staging directory."""
    try:
        resolved_staging = staging_dir.resolve()
        resolved_staged = staged_path.resolve()

        if os.name == "nt":
            resolved_staging = Path(str(resolved_staging).lower())
            resolved_staged = Path(str(resolved_staged).lower())

        is_inside = (
            resolved_staging in resolved_staged.parents
            or resolved_staging == resolved_staged.parent
        )
        if not is_inside:
            raise AppError(
                code=ErrorCode.VALIDATION_ERROR,
                message="Invalid staging path",
                status_code=422,
            )
    except (ValueError, OSError) as e:
        raise AppError(
            code=ErrorCode.VALIDATION_ERROR,
            message="Invalid staging path",
            status_code=422,
        ) from e


def stage_document(
    session: Session,
    settings: Settings,
    title: str,
    source_type: SourceType,
    filename: str,
    content_type: str,
    file_stream: BinaryIO,
    uploaded_by: uuid.UUID,
) -> StageDocumentResponse:
    """Stage a document for review before committing."""
    max_bytes = settings.INGESTION_MAX_FILE_SIZE_MB * 1024 * 1024
    allowed_extensions = settings.INGESTION_ALLOWED_EXTENSIONS

    safe_filename = _sanitize_filename(filename)
    ext = Path(safe_filename).suffix.lower()

    if ext not in allowed_extensions:
        raise AppError(
            code=ErrorCode.VALIDATION_ERROR,
            message=f"File extension {ext} not allowed. Allowed: {allowed_extensions}",
            status_code=422,
        )

    content_chunks = []
    bytes_read = 0
    chunk_size = 64 * 1024

    while True:
        chunk = file_stream.read(chunk_size)
        if not chunk:
            break
        bytes_read += len(chunk)
        if bytes_read > max_bytes:
            raise AppError(
                code=ErrorCode.PAYLOAD_TOO_LARGE,
                message=f"File exceeds maximum size of {settings.INGESTION_MAX_FILE_SIZE_MB} MB",
                status_code=413,
            )
        content_chunks.append(chunk)

    content = b"".join(content_chunks)
    file_hash = compute_file_hash(content)

    existing = doc_repo.get_document_by_hash(session, file_hash)
    is_duplicate = existing is not None
    duplicate_of_id = existing.id if existing else None

    try:
        parse_result = parse_document(io.BytesIO(content), safe_filename, content_type)
    except ParseError as e:
        raise AppError(
            code=ErrorCode.VALIDATION_ERROR,
            message=str(e),
            status_code=422,
        ) from e

    chunk_count = None
    row_count = None
    columns = None
    sample_rows = None

    if source_type == SourceType.CSV_DATASET:
        row_count = parse_result.row_count
        columns = parse_result.columns
        sample_rows = parse_result.sample_rows
    else:
        chunk_count = estimate_chunk_count(parse_result.text, CHUNK_MAX_WORDS, CHUNK_OVERLAP)

    staging_dir = Path(settings.INGESTION_STAGING_DIR)
    staging_dir.mkdir(parents=True, exist_ok=True)
    staged_filename = f"{uuid.uuid4().hex}_{safe_filename}"
    staged_path = staging_dir / staged_filename

    _validate_staging_path(staging_dir, staged_path)

    staged_path.write_bytes(content)

    metadata_json = parse_result.metadata
    if columns:
        metadata_json["columns"] = columns

    doc = doc_repo.create_staged_document(
        session=session,
        title=title,
        source_type=source_type,
        filename=safe_filename,
        content_type=content_type,
        file_hash=file_hash,
        uploaded_by=uploaded_by,
        chunk_count=chunk_count,
        row_count=row_count,
        metadata_json=metadata_json,
        staged_content_path=str(staged_path),
        parsed_text=parse_result.text if source_type != SourceType.CSV_DATASET else None,
    )

    doc_repo.create_ingestion_log(
        session=session,
        document_id=doc.id,
        action=IngestionAction.STAGE,
        status=IngestionLogStatus.SUCCESS,
        actor_user_id=uploaded_by,
        summary_json={
            "char_count": parse_result.char_count,
            "chunk_count": chunk_count,
            "row_count": row_count,
            "is_duplicate": is_duplicate,
        },
    )

    session.commit()

    preview_stats = PreviewStats(
        char_count=parse_result.char_count,
        chunk_count=chunk_count,
        row_count=row_count,
        columns=columns,
        sample_rows=sample_rows,
        is_duplicate=is_duplicate,
        duplicate_of_id=duplicate_of_id,
    )

    return StageDocumentResponse(
        id=doc.id,
        title=doc.title,
        source_type=doc.source_type,
        filename=doc.filename,
        content_type=doc.content_type,
        file_hash=doc.file_hash,
        status=doc.status,
        preview_stats=preview_stats,
        created_at=doc.created_at,
    )


def _get_asset_class_from_metadata(doc_metadata: dict | None, source_type: SourceType) -> str:
    """Extract asset_class from document metadata with sensible defaults."""
    if doc_metadata and "asset_class" in doc_metadata:
        return str(doc_metadata["asset_class"])

    if source_type == SourceType.SHARIAH_KB:
        return "GOLD"

    return "GENERAL"


def _get_review_status_from_metadata(doc_metadata: dict | None) -> str:
    """Extract review_status from document metadata with sensible defaults."""
    if doc_metadata and "review_status" in doc_metadata:
        return str(doc_metadata["review_status"])
    return "DRAFT"


def _get_shariah_certified_from_metadata(doc_metadata: dict | None) -> bool:
    """Extract shariah_certified from document metadata with sensible defaults."""
    if doc_metadata and "shariah_certified" in doc_metadata:
        return bool(doc_metadata["shariah_certified"])
    return False


def commit_document(
    session: Session,
    settings: Settings,
    document_id: uuid.UUID,
    mode: IngestionMode,
    actor_user_id: uuid.UUID,
    embedding_adapter: EmbeddingAdapter | None = None,
    vector_store: ShariahVectorStore | None = None,
) -> CommitResponse:
    """Commit a staged document."""
    doc = doc_repo.get_document_by_id(session, document_id)
    if doc is None:
        raise AppError(
            code=ErrorCode.NOT_FOUND,
            message="Document not found",
            status_code=404,
        )

    if doc.status != DocumentStatus.STAGED:
        raise AppError(
            code=ErrorCode.CONFLICT,
            message=f"Document status is {doc.status.value}, only STAGED can be committed",
            status_code=409,
        )

    superseded_ids: list[uuid.UUID] = []
    version_number = doc_repo.get_next_version_number(session, doc.source_type)

    action = (
        IngestionAction.COMMIT_REPLACE
        if mode == IngestionMode.REPLACE
        else IngestionAction.COMMIT_MERGE
    )

    new_chunk_ids: list[str] = []
    deactivated_doc_ids: list[uuid.UUID] = []

    try:
        chunk_count = None
        if doc.source_type == SourceType.SHARIAH_KB:
            if not doc.parsed_text:
                raise IngestionError("No parsed text available for SHARIAH_KB document")

            if embedding_adapter and vector_store:
                chunks = split_text_into_chunks(doc.parsed_text, CHUNK_MAX_WORDS, CHUNK_OVERLAP)
                chunk_count = len(chunks)

                asset_class = _get_asset_class_from_metadata(doc.metadata_json, doc.source_type)
                review_status = _get_review_status_from_metadata(doc.metadata_json)
                shariah_certified = _get_shariah_certified_from_metadata(doc.metadata_json)

                embeddings = embedding_adapter.embed_documents(chunks)
                records = []
                for i, (chunk, embedding) in enumerate(zip(chunks, embeddings, strict=True)):
                    chunk_id = f"{doc.id}#{i}" if len(chunks) > 1 else str(doc.id)
                    new_chunk_ids.append(chunk_id)
                    records.append(
                        VectorRecord(
                            chunk_id=chunk_id,
                            document=chunk,
                            embedding=embedding,
                            metadata={
                                "document_id": str(doc.id),
                                "version_number": version_number,
                                "is_active": True,
                                "source_type": doc.source_type.value,
                                "title": doc.title,
                                "asset_class": asset_class,
                                "review_status": review_status,
                                "shariah_certified": shariah_certified,
                            },
                        )
                    )

                vector_store.upsert(
                    records,
                    embedding_adapter.model_name,
                    embedding_adapter.dimension,
                )

                if mode == IngestionMode.REPLACE:
                    active_docs = doc_repo.get_active_documents_by_source_type(
                        session, doc.source_type
                    )
                    for active_doc in active_docs:
                        vector_store.deactivate_by_document_id(active_doc.id)
                        deactivated_doc_ids.append(active_doc.id)
                        active_doc.status = DocumentStatus.SUPERSEDED
                        active_doc.is_active = False
                        superseded_ids.append(active_doc.id)
            else:
                chunk_count = estimate_chunk_count(doc.parsed_text, CHUNK_MAX_WORDS, CHUNK_OVERLAP)

                if mode == IngestionMode.REPLACE:
                    active_docs = doc_repo.get_active_documents_by_source_type(
                        session, doc.source_type
                    )
                    for active_doc in active_docs:
                        active_doc.status = DocumentStatus.SUPERSEDED
                        active_doc.is_active = False
                        superseded_ids.append(active_doc.id)
        else:
            if mode == IngestionMode.REPLACE:
                active_docs = doc_repo.get_active_documents_by_source_type(session, doc.source_type)
                for active_doc in active_docs:
                    active_doc.status = DocumentStatus.SUPERSEDED
                    active_doc.is_active = False
                    superseded_ids.append(active_doc.id)

        doc_repo.update_document_status(
            session=session,
            document_id=doc.id,
            status=DocumentStatus.ACTIVE,
            is_active=True,
            ingestion_mode=mode,
            version_number=version_number,
            chunk_count=chunk_count,
        )

        doc_repo.create_ingestion_log(
            session=session,
            document_id=doc.id,
            action=action,
            status=IngestionLogStatus.SUCCESS,
            actor_user_id=actor_user_id,
            summary_json={
                "mode": mode.value,
                "version_number": version_number,
                "chunk_count": chunk_count,
                "superseded_count": len(superseded_ids),
            },
        )

        session.commit()

    except Exception as e:
        session.rollback()

        if new_chunk_ids and vector_store:
            try:
                for chunk_id in new_chunk_ids:
                    try:
                        if hasattr(vector_store, "_collection"):
                            vector_store._collection.delete(ids=[chunk_id])
                        elif hasattr(vector_store, "_path"):
                            pass
                    except Exception:
                        logger.warning(
                            "Failed to remove chunk during rollback",
                            extra={"chunk_id": chunk_id},
                        )

                for deactivated_id in deactivated_doc_ids:
                    try:
                        vector_store.reactivate_by_document_id(deactivated_id)
                    except Exception:
                        logger.warning(
                            "Failed to reactivate chunks during rollback",
                            extra={"document_id": str(deactivated_id)},
                        )
            except Exception:
                logger.exception("Failed to perform compensating rollback in vector store")

        doc_repo.update_document_status(
            session=session,
            document_id=doc.id,
            status=DocumentStatus.FAILED,
            is_active=False,
        )

        doc_repo.create_ingestion_log(
            session=session,
            document_id=doc.id,
            action=action,
            status=IngestionLogStatus.ERROR,
            actor_user_id=actor_user_id,
            error_message=str(e),
        )

        session.commit()

        logger.exception(
            "Failed to commit document",
            extra={"document_id": str(document_id), "mode": mode.value},
        )

        raise AppError(
            code=ErrorCode.INTERNAL_ERROR,
            message="Failed to commit document",
            status_code=500,
        ) from e

    doc = doc_repo.get_document_by_id(session, document_id)

    return CommitResponse(
        id=doc.id,
        title=doc.title,
        source_type=doc.source_type,
        status=doc.status,
        ingestion_mode=doc.ingestion_mode,
        version_number=doc.version_number,
        is_active=doc.is_active,
        chunk_count=doc.chunk_count,
        row_count=doc.row_count,
        activated_at=doc.activated_at,
        superseded_document_ids=superseded_ids,
    )


def rollback_document(
    session: Session,
    document_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    vector_store: ShariahVectorStore | None = None,
) -> RollbackResponse:
    """Rollback to a superseded document version."""
    doc = doc_repo.get_document_by_id(session, document_id)
    if doc is None:
        raise AppError(
            code=ErrorCode.NOT_FOUND,
            message="Document not found",
            status_code=404,
        )

    if doc.status != DocumentStatus.SUPERSEDED:
        raise AppError(
            code=ErrorCode.CONFLICT,
            message=f"Can only rollback SUPERSEDED documents, current status: {doc.status.value}",
            status_code=409,
        )

    original_status = doc.status
    superseded_ids: list[uuid.UUID] = []

    active_docs = doc_repo.get_active_documents_by_source_type(session, doc.source_type)
    for active_doc in active_docs:
        if doc.source_type == SourceType.SHARIAH_KB and vector_store:
            vector_store.deactivate_by_document_id(active_doc.id)
        active_doc.status = DocumentStatus.SUPERSEDED
        active_doc.is_active = False
        superseded_ids.append(active_doc.id)

    if doc.source_type == SourceType.SHARIAH_KB and vector_store:
        vector_store.reactivate_by_document_id(doc.id)

    doc.status = DocumentStatus.ACTIVE
    doc.is_active = True
    doc.activated_at = datetime.now(tz=UTC)

    doc_repo.create_ingestion_log(
        session=session,
        document_id=doc.id,
        action=IngestionAction.ROLLBACK,
        status=IngestionLogStatus.SUCCESS,
        actor_user_id=actor_user_id,
        summary_json={
            "reactivated_from_status": original_status.value,
            "superseded_count": len(superseded_ids),
        },
    )

    session.commit()

    return RollbackResponse(
        id=doc.id,
        title=doc.title,
        source_type=doc.source_type,
        status=doc.status,
        version_number=doc.version_number,
        is_active=doc.is_active,
        reactivated_from_status=original_status,
        superseded_document_ids=superseded_ids,
    )


def delete_staged_document(
    session: Session,
    document_id: uuid.UUID,
    actor_user_id: uuid.UUID,
) -> DeleteStagedResponse:
    """Delete a staged document."""
    doc = doc_repo.get_document_by_id(session, document_id)
    if doc is None:
        raise AppError(
            code=ErrorCode.NOT_FOUND,
            message="Document not found",
            status_code=404,
        )

    if doc.status != DocumentStatus.STAGED:
        raise AppError(
            code=ErrorCode.CONFLICT,
            message=f"Can only delete STAGED documents, current status: {doc.status.value}",
            status_code=409,
        )

    audit_summary = {
        "document_id": str(doc.id),
        "title": doc.title,
        "filename": doc.filename,
        "source_type": doc.source_type.value,
        "file_hash": doc.file_hash,
        "content_type": doc.content_type,
    }

    if doc.staged_content_path:
        staged_path = Path(doc.staged_content_path)
        if staged_path.exists():
            try:
                staged_path.unlink()
            except OSError:
                logger.warning(
                    "Failed to delete staged file",
                    extra={"path": str(staged_path)},
                )

    doc_repo.create_ingestion_log(
        session=session,
        document_id=doc.id,
        action=IngestionAction.DELETE_STAGED,
        status=IngestionLogStatus.SUCCESS,
        actor_user_id=actor_user_id,
        summary_json=audit_summary,
    )

    doc_repo.delete_document(session, document_id)
    session.commit()

    return DeleteStagedResponse(id=document_id)


def list_documents(
    session: Session,
    source_type: SourceType | None = None,
    status: DocumentStatus | None = None,
    page: int = 1,
    page_size: int = 20,
) -> DocumentListResponse:
    """List documents with optional filtering."""
    documents, total = doc_repo.list_documents(
        session=session,
        source_type=source_type,
        status=status,
        page=page,
        page_size=page_size,
    )

    return DocumentListResponse(
        documents=[
            DocumentSummary(
                id=doc.id,
                title=doc.title,
                source_type=doc.source_type,
                filename=doc.filename,
                status=doc.status,
                version_number=doc.version_number,
                is_active=doc.is_active,
                chunk_count=doc.chunk_count,
                row_count=doc.row_count,
                created_at=doc.created_at,
                activated_at=doc.activated_at,
            )
            for doc in documents
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


def get_document_detail(
    session: Session,
    document_id: uuid.UUID,
) -> DocumentDetailResponse:
    """Get detailed information about a document."""
    doc = doc_repo.get_document_by_id(session, document_id)
    if doc is None:
        raise AppError(
            code=ErrorCode.NOT_FOUND,
            message="Document not found",
            status_code=404,
        )

    version_history = doc_repo.get_version_history(session, doc.source_type)

    return DocumentDetailResponse(
        id=doc.id,
        title=doc.title,
        source_type=doc.source_type,
        filename=doc.filename,
        content_type=doc.content_type,
        file_hash=doc.file_hash,
        ingestion_mode=doc.ingestion_mode,
        version_number=doc.version_number,
        is_active=doc.is_active,
        status=doc.status,
        chunk_count=doc.chunk_count,
        row_count=doc.row_count,
        metadata_json=doc.metadata_json,
        uploaded_by=doc.uploaded_by,
        created_at=doc.created_at,
        activated_at=doc.activated_at,
        version_history=[
            VersionHistoryItem(
                id=v.id,
                version_number=v.version_number,
                status=v.status,
                is_active=v.is_active,
                ingestion_mode=v.ingestion_mode,
                created_at=v.created_at,
                activated_at=v.activated_at,
            )
            for v in version_history
        ],
    )


def list_ingestion_logs(
    session: Session,
    document_id: uuid.UUID | None = None,
    page: int = 1,
    page_size: int = 50,
) -> IngestionLogListResponse:
    """List ingestion logs with optional filtering."""
    logs, total = doc_repo.list_ingestion_logs(
        session=session,
        document_id=document_id,
        page=page,
        page_size=page_size,
    )

    return IngestionLogListResponse(
        logs=[
            IngestionLogResponse(
                id=log.id,
                document_id=log.document_id,
                action=log.action,
                actor_user_id=log.actor_user_id,
                status=log.status,
                summary_json=log.summary_json,
                error_message=log.error_message,
                created_at=log.created_at,
            )
            for log in logs
        ],
        total=total,
        page=page,
        page_size=page_size,
    )
