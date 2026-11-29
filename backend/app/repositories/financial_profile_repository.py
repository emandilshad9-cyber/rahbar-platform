"""Financial profile repository."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import select

from app.core.enums import Horizon, RiskTolerance
from app.models.financial_profile import FinancialProfile

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def create(
    session: Session,
    user_id: uuid.UUID,
    monthly_income: Decimal,
    monthly_expenses: Decimal,
    dependents: int,
    existing_savings: Decimal,
    risk_tolerance: RiskTolerance,
    horizon: Horizon,
) -> FinancialProfile:
    """Create a new financial profile."""
    profile = FinancialProfile(
        user_id=user_id,
        monthly_income=monthly_income,
        monthly_expenses=monthly_expenses,
        dependents=dependents,
        existing_savings=existing_savings,
        risk_tolerance=risk_tolerance,
        horizon=horizon,
        updated_at=datetime.now(tz=UTC),
    )
    session.add(profile)
    session.flush()
    return profile


def get_by_user_id(session: Session, user_id: uuid.UUID) -> FinancialProfile | None:
    """Get financial profile for a user."""
    stmt = select(FinancialProfile).where(FinancialProfile.user_id == user_id)
    return session.scalar(stmt)


def replace(
    session: Session,
    user_id: uuid.UUID,
    monthly_income: Decimal,
    monthly_expenses: Decimal,
    dependents: int,
    existing_savings: Decimal,
    risk_tolerance: RiskTolerance,
    horizon: Horizon,
) -> FinancialProfile:
    """Replace existing financial profile with new values."""
    profile = get_by_user_id(session, user_id)
    if profile is None:
        return create(
            session,
            user_id,
            monthly_income,
            monthly_expenses,
            dependents,
            existing_savings,
            risk_tolerance,
            horizon,
        )

    profile.monthly_income = monthly_income
    profile.monthly_expenses = monthly_expenses
    profile.dependents = dependents
    profile.existing_savings = existing_savings
    profile.risk_tolerance = risk_tolerance
    profile.horizon = horizon
    profile.updated_at = datetime.now(UTC)
    session.flush()
    return profile


def delete(session: Session, user_id: uuid.UUID) -> bool:
    """Delete financial profile for a user."""
    profile = get_by_user_id(session, user_id)
    if profile is None:
        return False
    session.delete(profile)
    session.flush()
    return True
