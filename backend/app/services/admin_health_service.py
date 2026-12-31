"""Service for admin system health checks."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from app.core.enums import AuditStatus, DocumentStatus, SourceType
from app.repositories import (
    admin_document_repository,
    chat_message_repository,
    chat_session_repository,
    health_repository,
    user_repository,
)
from app.repositories.shariah_vector_repository import VectorStoreError
from app.schemas.admin_system import ComponentHealth, SystemHealthResponse, SystemMetrics

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from app.repositories.shariah_vector_repository import ShariahVectorStore


def get_system_health(session: Session, vector_store: ShariahVectorStore) -> SystemHealthResponse:
    """Get system health status and metrics."""
    checked_at = datetime.now(tz=UTC).isoformat()

    db_ok = health_repository.ping(session)
    db_component = ComponentHealth(
        name="database",
        status="ok" if db_ok else "failed",
        last_checked=checked_at,
    )

    if db_ok:
        metrics = SystemMetrics(
            total_users=user_repository.count_all(session),
            active_sessions=chat_session_repository.count_all(session),
            total_messages=chat_message_repository.count_all(session),
            pending_audits=chat_message_repository.count_by_audit_status(
                session, AuditStatus.PENDING
            ),
            knowledge_sources=admin_document_repository.count_active_by_source_type(
                session, SourceType.SHARIAH_KB
            ),
            draft_sources=admin_document_repository.count_by_status(session, DocumentStatus.STAGED),
        )
    else:
        metrics = SystemMetrics(
            total_users=0,
            active_sessions=0,
            total_messages=0,
            pending_audits=0,
            knowledge_sources=0,
            draft_sources=0,
        )

    try:
        chunk_count = vector_store.count()
        vector_component = ComponentHealth(
            name="vector_store",
            status="ok",
            last_checked=checked_at,
            details={"chunk_count": chunk_count, "store_type": type(vector_store).__name__},
        )
    except (VectorStoreError, OSError, ValueError, RuntimeError) as exc:
        vector_component = ComponentHealth(
            name="vector_store",
            status="failed",
            last_checked=checked_at,
            details={"error_type": type(exc).__name__},
        )

    if db_component.status == "failed":
        overall_status = "down"
    elif vector_component.status == "failed":
        overall_status = "degraded"
    else:
        overall_status = "ok"

    return SystemHealthResponse(
        overall_status=overall_status,
        components=[db_component, vector_component],
        metrics=metrics,
    )
