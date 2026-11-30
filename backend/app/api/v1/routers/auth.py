"""Authentication endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.v1.dependencies import get_db_session, get_verified_token
from app.core.security import VerifiedToken
from app.schemas.auth import AuthSyncResponse
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/sync", status_code=status.HTTP_200_OK, response_model=AuthSyncResponse)
def sync(
    verified_token: Annotated[VerifiedToken, Depends(get_verified_token)],
    session: Annotated[Session, Depends(get_db_session)],
) -> AuthSyncResponse:
    """Sync Firebase user with backend database.

    Creates the user if they don't exist, updates email/name if they do.
    Returns user_id, email, role, and has_profile.
    """
    return auth_service.sync_user(session, verified_token)
