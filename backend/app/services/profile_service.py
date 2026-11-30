"""Financial profile service."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from app.core.errors import AppError, ErrorCode
from app.repositories import financial_profile_repository
from app.schemas.profile import FinancialProfileResponse, FinancialProfileUpsertRequest

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def get_profile(session: Session, user_id: uuid.UUID) -> FinancialProfileResponse:
    """Fetch existing financial profile for the authenticated user."""
    profile = financial_profile_repository.get_by_user_id(session, user_id)
    if profile is None:
        raise AppError(
            code=ErrorCode.PROFILE_REQUIRED,
            message="Financial profile not found. Please complete onboarding.",
            status_code=404,
        )
    return FinancialProfileResponse.model_validate(profile)


def upsert_profile(
    session: Session,
    user_id: uuid.UUID,
    payload: FinancialProfileUpsertRequest,
) -> FinancialProfileResponse:
    """Create or replace financial profile for the authenticated user."""
    profile = financial_profile_repository.replace(
        session=session,
        user_id=user_id,
        monthly_income=payload.monthly_income,
        monthly_expenses=payload.monthly_expenses,
        dependents=payload.dependents,
        existing_savings=payload.existing_savings,
        risk_tolerance=payload.risk_tolerance,
        horizon=payload.horizon,
    )
    session.commit()
    session.refresh(profile)
    return FinancialProfileResponse.model_validate(profile)