"""Financial profile endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.v1.dependencies import get_current_user, get_db_session
from app.schemas.auth import CurrentUser
from app.schemas.profile import FinancialProfileResponse, FinancialProfileUpsertRequest
from app.services import profile_service

router = APIRouter(prefix="/profile", tags=["profile"])


@router.get("", status_code=status.HTTP_200_OK, response_model=FinancialProfileResponse)
def read_profile(
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db_session)],
) -> FinancialProfileResponse:
    """Retrieve the authenticated user's financial profile."""
    return profile_service.get_profile(session, current_user.id)


@router.post("", status_code=status.HTTP_200_OK, response_model=FinancialProfileResponse)
def save_profile(
    payload: FinancialProfileUpsertRequest,
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db_session)],
) -> FinancialProfileResponse:
    """Create or update the authenticated user's financial profile."""
    return profile_service.upsert_profile(session, current_user.id, payload)