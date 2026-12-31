"""Admin system health router."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.v1.dependencies import get_db_session, get_vector_store, require_role
from app.core.enums import UserRole
from app.repositories.shariah_vector_repository import ShariahVectorStore
from app.schemas.admin_system import SystemHealthResponse
from app.schemas.auth import CurrentUser
from app.services import admin_health_service

router = APIRouter(prefix="/admin/system", tags=["admin-system"])


@router.get(
    "/health",
    status_code=status.HTTP_200_OK,
    response_model=SystemHealthResponse,
    response_model_exclude_none=True,
)
def get_system_health(
    current_user: Annotated[CurrentUser, Depends(require_role(UserRole.ADMIN))],
    session: Annotated[Session, Depends(get_db_session)],
    vector_store: Annotated[ShariahVectorStore, Depends(get_vector_store)],
) -> SystemHealthResponse:
    """Get system health status and metrics."""
    return admin_health_service.get_system_health(session, vector_store)
