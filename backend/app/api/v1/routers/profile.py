"""Financial profile endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.v1.dependencies import get_current_user, get_db_session
from app.core.errors import AppError, ErrorCode
from app.schemas.auth import CurrentUser
from app.schemas.profile import ProfileRequest, ProfileResponse
from app.services import profile_service

router = APIRouter(prefix="/profile", tags=["profile"])


@router.get("", status_code=status.HTTP_200_OK, response_model=ProfileResponse)
def get_profile(
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db_session)],
) -> ProfileResponse:
    """Return the authenticated user's profile with computed metrics."""
    profile = profile_service.get_profile(session, current_user.id)
    if profile is None:
        raise AppError(
            code=ErrorCode.NOT_FOUND,
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return profile


@router.put("", status_code=status.HTTP_200_OK, response_model=ProfileResponse)
def replace_profile(
    payload: ProfileRequest,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db_session)],
) -> ProfileResponse:
    """Create or fully replace the authenticated user's profile."""
    return profile_service.replace_profile(session, current_user.id, payload)
