"""Portfolio holding repository."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import func, select

from app.core.enums import AssetClass, EntryUnit
from app.models.portfolio_holding import PortfolioHolding

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def create(
    session: Session,
    user_id: uuid.UUID,
    asset_class: AssetClass,
    quantity: Decimal,
    buy_price_pkr: Decimal,
    entered_quantity: Decimal,
    entered_price_pkr: Decimal,
    entered_unit: EntryUnit,
    purchase_date: date,
    asset_symbol: str | None = None,
    asset_name: str | None = None,
) -> PortfolioHolding:
    """Create a new portfolio holding."""
    holding = PortfolioHolding(
        user_id=user_id,
        asset_class=asset_class,
        asset_symbol=asset_symbol,
        asset_name=asset_name,
        quantity=quantity,
        buy_price_pkr=buy_price_pkr,
        entered_quantity=entered_quantity,
        entered_price_pkr=entered_price_pkr,
        entered_unit=entered_unit,
        purchase_date=purchase_date,
    )
    session.add(holding)
    session.flush()
    return holding


def get_for_user(
    session: Session, holding_id: uuid.UUID, user_id: uuid.UUID
) -> PortfolioHolding | None:
    """Get a specific holding for a user."""
    stmt = select(PortfolioHolding).where(
        PortfolioHolding.id == holding_id,
        PortfolioHolding.user_id == user_id,
    )
    return session.scalar(stmt)


def list_for_user(
    session: Session, user_id: uuid.UUID, limit: int = 100, offset: int = 0
) -> list[PortfolioHolding]:
    """List holdings for a user, newest purchase first."""
    stmt = (
        select(PortfolioHolding)
        .where(PortfolioHolding.user_id == user_id)
        .order_by(PortfolioHolding.purchase_date.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(session.scalars(stmt))


def count_for_user(session: Session, user_id: uuid.UUID) -> int:
    """Count holdings for a user."""
    stmt = (
        select(func.count())
        .select_from(PortfolioHolding)
        .where(PortfolioHolding.user_id == user_id)
    )
    return session.scalar(stmt) or 0


def delete_for_user(session: Session, holding_id: uuid.UUID, user_id: uuid.UUID) -> bool:
    """Delete a holding for a user."""
    holding = get_for_user(session, holding_id, user_id)
    if holding is None:
        return False
    session.delete(holding)
    session.flush()
    return True
