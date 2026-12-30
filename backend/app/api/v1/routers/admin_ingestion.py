"""Admin ingestion API endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.api.v1.dependencies import (
    get_app_settings,
    get_db_session,
    get_embedding_adapter,
    get_vector_store,
    require_role,
)
from app.core.config import Settings
from app.core.enums import (
    DocumentStatus,
    SourceType,
    UserRole,
)
from app.repositories.shariah_vector_repository import ShariahVectorStore
from app.schemas.auth import CurrentUser
from app.schemas.ingestion import (
    CommitRequest,
    CommitResponse,
    DeleteStagedResponse,
    DocumentDetailResponse,
    DocumentListResponse,
    IngestionLogListResponse,
    RollbackRequest,
    RollbackResponse,
    StageDocumentResponse,
)
from app.services import ingestion_service
from app.services.adapters.embedding import EmbeddingAdapter

router = APIRouter(prefix="/admin/ingestion", tags=["admin-ingestion"])


@router.post(
    "/stage",
    status_code=status.HTTP_201_CREATED,
    response_model=StageDocumentResponse,
)
def stage_document(
    current_user: Annotated[CurrentUser, Depends(require_role(UserRole.ADMIN))],
    session: Annotated[Session, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
    title: Annotated[str, Form(min_length=1, max_length=500)],
    source_type: Annotated[SourceType, Form()],
    file: Annotated[UploadFile, File()],
) -> StageDocumentResponse:
    """Stage a document for review before committing.

    Upload a file for parsing and validation. Returns preview statistics
    and creates a staged document record. The document must be committed
    separately to activate it.
    """
    return ingestion_service.stage_document(
        session=session,
        settings=settings,
        title=title,
        source_type=source_type,
        filename=file.filename or "unknown",
        content_type=file.content_type or "application/octet-stream",
        file_stream=file.file,
        uploaded_by=current_user.id,
    )


@router.post(
    "/documents/{document_id}/commit",
    status_code=status.HTTP_200_OK,
    response_model=CommitResponse,
)
def commit_document(
    document_id: uuid.UUID,
    request: CommitRequest,
    current_user: Annotated[CurrentUser, Depends(require_role(UserRole.ADMIN))],
    session: Annotated[Session, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
    embedding_adapter: Annotated[EmbeddingAdapter, Depends(get_embedding_adapter)],
    vector_store: Annotated[ShariahVectorStore, Depends(get_vector_store)],
) -> CommitResponse:
    """Commit a staged document.

    Mode 'replace' supersedes all active documents of the same source type.
    Mode 'merge' keeps existing active documents and adds this one alongside.

    For SHARIAH_KB documents, this will embed and store chunks in the vector store.
    """
    return ingestion_service.commit_document(
        session=session,
        settings=settings,
        document_id=document_id,
        mode=request.mode,
        actor_user_id=current_user.id,
        embedding_adapter=embedding_adapter,
        vector_store=vector_store,
    )


@router.post(
    "/documents/{document_id}/rollback",
    status_code=status.HTTP_200_OK,
    response_model=RollbackResponse,
)
def rollback_document(
    document_id: uuid.UUID,
    current_user: Annotated[CurrentUser, Depends(require_role(UserRole.ADMIN))],
    session: Annotated[Session, Depends(get_db_session)],
    vector_store: Annotated[ShariahVectorStore, Depends(get_vector_store)],
    request: RollbackRequest | None = None,
) -> RollbackResponse:
    """Rollback to a previously superseded document version.

    Reactivates the specified superseded document and marks any currently
    active documents of the same source type as superseded.

    For SHARIAH_KB documents, this reactivates the document's chunks in the
    vector store and deactivates the previously active chunks.
    """
    return ingestion_service.rollback_document(
        session=session,
        document_id=document_id,
        actor_user_id=current_user.id,
        vector_store=vector_store,
    )


@router.delete(
    "/documents/{document_id}",
    status_code=status.HTTP_200_OK,
    response_model=DeleteStagedResponse,
)
def delete_staged_document(
    document_id: uuid.UUID,
    current_user: Annotated[CurrentUser, Depends(require_role(UserRole.ADMIN))],
    session: Annotated[Session, Depends(get_db_session)],
) -> DeleteStagedResponse:
    """Delete a staged document.

    Only documents with status STAGED can be deleted. This removes the
    document record and any staged files.
    """
    return ingestion_service.delete_staged_document(
        session=session,
        document_id=document_id,
        actor_user_id=current_user.id,
    )


@router.get(
    "/documents",
    status_code=status.HTTP_200_OK,
    response_model=DocumentListResponse,
)
def list_documents(
    current_user: Annotated[CurrentUser, Depends(require_role(UserRole.ADMIN))],
    session: Annotated[Session, Depends(get_db_session)],
    source_type: Annotated[SourceType | None, Query()] = None,
    document_status: Annotated[DocumentStatus | None, Query(alias="status")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> DocumentListResponse:
    """List documents with optional filtering by source type and status."""
    return ingestion_service.list_documents(
        session=session,
        source_type=source_type,
        status=document_status,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/documents/{document_id}",
    status_code=status.HTTP_200_OK,
    response_model=DocumentDetailResponse,
)
def get_document(
    document_id: uuid.UUID,
    current_user: Annotated[CurrentUser, Depends(require_role(UserRole.ADMIN))],
    session: Annotated[Session, Depends(get_db_session)],
) -> DocumentDetailResponse:
    """Get detailed information about a document including version history."""
    return ingestion_service.get_document_detail(
        session=session,
        document_id=document_id,
    )


@router.get(
    "/logs",
    status_code=status.HTTP_200_OK,
    response_model=IngestionLogListResponse,
)
def list_logs(
    current_user: Annotated[CurrentUser, Depends(require_role(UserRole.ADMIN))],
    session: Annotated[Session, Depends(get_db_session)],
    document_id: Annotated[uuid.UUID | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 50,
) -> IngestionLogListResponse:
    """List ingestion audit logs with optional filtering by document."""
    return ingestion_service.list_ingestion_logs(
        session=session,
        document_id=document_id,
        page=page,
        page_size=page_size,
    )
