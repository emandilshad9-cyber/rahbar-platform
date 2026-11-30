"""Financial profile service: computed metrics and owner-scoped persistence."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING

from app.repositories import financial_profile_repository
from app.schemas.profile import ProfileRequest, ProfileResponse

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from app.models.financial_profile import FinancialProfile

RESERVE_BASE_MONTHS = Decimal("3")
RESERVE_MONTHS_PER_DEPENDENT = Decimal("0.5")
FULLY_FUNDED_RATIO = Decimal("1")


@dataclass(frozen=True)
class ProfileMetrics:
    """Computed profile metrics; exact Decimals, rounded only at presentation."""

    investable_surplus: Decimal
    recommended_emergency_reserve: Decimal
    emergency_ratio: Decimal | None
    liquidity_priority: bool


def compute_metrics(
    monthly_income: Decimal,
    monthly_expenses: Decimal,
    dependents: int,
    existing_savings: Decimal,
) -> ProfileMetrics:
    """Compute surplus, emergency reserve, ratio and liquidity priority.

    The ratio is None when the recommended reserve is zero. Comparisons use
    exact unrounded values.
    """
    investable_surplus = monthly_income - monthly_expenses
    months = RESERVE_BASE_MONTHS + RESERVE_MONTHS_PER_DEPENDENT * dependents
    recommended_emergency_reserve = monthly_expenses * months

    if recommended_emergency_reserve == 0:
        emergency_ratio: Decimal | None = None
        underfunded = False
    else:
        emergency_ratio = existing_savings / recommended_emergency_reserve
        underfunded = emergency_ratio < FULLY_FUNDED_RATIO

    return ProfileMetrics(
        investable_surplus=investable_surplus,
        recommended_emergency_reserve=recommended_emergency_reserve,
        emergency_ratio=emergency_ratio,
        liquidity_priority=investable_surplus <= 0 or underfunded,
    )


def _to_response(profile: FinancialProfile) -> ProfileResponse:
    """Build the response DTO from a stored profile plus computed metrics."""
    metrics = compute_metrics(
        monthly_income=profile.monthly_income,
        monthly_expenses=profile.monthly_expenses,
        dependents=profile.dependents,
        existing_savings=profile.existing_savings,
    )
    return ProfileResponse(
        monthly_income=profile.monthly_income,
        monthly_expenses=profile.monthly_expenses,
        dependents=profile.dependents,
        existing_savings=profile.existing_savings,
        risk_tolerance=profile.risk_tolerance,
        horizon=profile.horizon,
        investable_surplus=metrics.investable_surplus,
        recommended_emergency_reserve=metrics.recommended_emergency_reserve,
        emergency_ratio=metrics.emergency_ratio,
        liquidity_priority=metrics.liquidity_priority,
        updated_at=profile.updated_at,
    )


def get_profile(session: Session, user_id: uuid.UUID) -> ProfileResponse | None:
    """Return the caller's profile with metrics, or None when absent."""
    profile = financial_profile_repository.get_by_user_id(session, user_id)
    if profile is None:
        return None
    return _to_response(profile)


def replace_profile(
    session: Session, user_id: uuid.UUID, payload: ProfileRequest
) -> ProfileResponse:
    """Create or fully replace the caller's profile.

    Services own the transaction: this function commits.
    """
    profile = financial_profile_repository.replace(
        session,
        user_id=user_id,
        monthly_income=payload.monthly_income,
        monthly_expenses=payload.monthly_expenses,
        dependents=payload.dependents,
        existing_savings=payload.existing_savings,
        risk_tolerance=payload.risk_tolerance,
        horizon=payload.horizon,
    )
    response = _to_response(profile)
    session.commit()
    return response
