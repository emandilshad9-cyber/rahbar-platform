"""Admin audit API endpoints for AI message review."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.v1.dependencies import get_db_session, require_role
from app.core.enums import AuditStatus, UserRole
from app.schemas.admin_audit import (
    AuditMessagesListResponse,
    UpdateAuditStatusRequest,
)
from app.schemas.auth import CurrentUser
from app.services import admin_audit_service

router = APIRouter(prefix="/admin/audit", tags=["admin-audit"])


@router.get(
    "/messages",
    status_code=status.HTTP_200_OK,
    response_model=AuditMessagesListResponse,
)
def list_audit_messages(
    current_user: Annotated[CurrentUser, Depends(require_role(UserRole.ADMIN))],
    session: Annotated[Session, Depends(get_db_session)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    audit_status: Annotated[AuditStatus | None, Query(alias="status")] = None,
) -> AuditMessagesListResponse:
    """List chat messages for audit review with filtering and pagination."""
    return admin_audit_service.list_audit_messages(
        session, limit=limit, offset=offset, status=audit_status
    )


@router.patch(
    "/messages/{message_id}",
    status_code=status.HTTP_200_OK,
    response_model=None,
)
def update_audit_status(
    message_id: uuid.UUID,
    payload: UpdateAuditStatusRequest,
    current_user: Annotated[CurrentUser, Depends(require_role(UserRole.ADMIN))],
    session: Annotated[Session, Depends(get_db_session)],
) -> None:
    """Update the audit status and reviewer notes of a chat message."""
    admin_audit_service.update_audit_status(session, message_id, payload)
    return None
