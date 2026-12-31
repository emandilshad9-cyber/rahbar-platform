"""Macro signal API endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.v1.dependencies import get_db_session, require_role
from app.core.enums import MacroSignalStatus, UserRole
from app.schemas.auth import CurrentUser
from app.schemas.macro import (
    CreateMacroSignalRequest,
    MacroSignalListResponse,
    MacroSignalResponse,
)
from app.services import macro_service

public_router = APIRouter(prefix="/macro", tags=["macro"])
admin_router = APIRouter(prefix="/admin/macro", tags=["admin-macro"])


@public_router.get(
    "/signals",
    status_code=status.HTTP_200_OK,
    response_model=MacroSignalListResponse,
)
def list_active_signals(
    session: Annotated[Session, Depends(get_db_session)],
) -> MacroSignalListResponse:
    """List active non-expired macro signals."""
    return macro_service.list_active_signals(session)


@admin_router.get(
    "/signals",
    status_code=status.HTTP_200_OK,
    response_model=list[MacroSignalResponse],
)
def list_all_signals(
    current_user: Annotated[CurrentUser, Depends(require_role(UserRole.ADMIN))],
    session: Annotated[Session, Depends(get_db_session)],
    signal_status: Annotated[MacroSignalStatus | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[MacroSignalResponse]:
    """List all macro signals for admin view."""
    return macro_service.list_all_signals(session, status=signal_status, limit=limit, offset=offset)


@admin_router.post(
    "/signals",
    status_code=status.HTTP_201_CREATED,
    response_model=MacroSignalResponse,
)
def stage_signal(
    payload: CreateMacroSignalRequest,
    current_user: Annotated[CurrentUser, Depends(require_role(UserRole.ADMIN))],
    session: Annotated[Session, Depends(get_db_session)],
) -> MacroSignalResponse:
    """Create a new macro signal in STAGED status."""
    return macro_service.stage_signal(session, payload, current_user.id)


@admin_router.post(
    "/signals/{signal_id}/activate",
    status_code=status.HTTP_200_OK,
    response_model=MacroSignalResponse,
)
def activate_signal(
    signal_id: uuid.UUID,
    current_user: Annotated[CurrentUser, Depends(require_role(UserRole.ADMIN))],
    session: Annotated[Session, Depends(get_db_session)],
) -> MacroSignalResponse:
    """Activate a staged macro signal."""
    return macro_service.activate_signal(session, signal_id)


@admin_router.post(
    "/signals/{signal_id}/archive",
    status_code=status.HTTP_200_OK,
    response_model=MacroSignalResponse,
)
def archive_signal(
    signal_id: uuid.UUID,
    current_user: Annotated[CurrentUser, Depends(require_role(UserRole.ADMIN))],
    session: Annotated[Session, Depends(get_db_session)],
) -> MacroSignalResponse:
    """Archive a macro signal."""
    return macro_service.archive_signal(session, signal_id)
