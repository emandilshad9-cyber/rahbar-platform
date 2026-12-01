"""Gold price history repository."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import select

from app.core.enums import PriceSource
from app.models.gold_price_history import GoldPriceHistory

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def upsert_by_date(
    session: Session,
    price_date: date,
    pkr_per_gram: Decimal,
    source: PriceSource,
    usd_per_oz: Decimal | None = None,
    usd_pkr: Decimal | None = None,
) -> GoldPriceHistory:
    """Insert or update gold price for a specific date."""
    stmt = select(GoldPriceHistory).where(GoldPriceHistory.price_date == price_date)
    existing = session.scalar(stmt)

    if existing is not None:
        existing.usd_per_oz = usd_per_oz
        existing.usd_pkr = usd_pkr
        existing.pkr_per_gram = pkr_per_gram
        existing.source = source
        session.flush()
        return existing

    price = GoldPriceHistory(
        price_date=price_date,
        usd_per_oz=usd_per_oz,
        usd_pkr=usd_pkr,
        pkr_per_gram=pkr_per_gram,
        source=source,
    )
    session.add(price)
    session.flush()
    return price


def get_by_date(session: Session, price_date: date) -> GoldPriceHistory | None:
    """Get the gold price stored for an exact date."""
    stmt = select(GoldPriceHistory).where(GoldPriceHistory.price_date == price_date)
    return session.scalar(stmt)


def list_until(session: Session, end_date: date) -> list[GoldPriceHistory]:
    """List every gold price up to a date, ascending order."""
    stmt = (
        select(GoldPriceHistory)
        .where(GoldPriceHistory.price_date <= end_date)
        .order_by(GoldPriceHistory.price_date.asc())
    )
    return list(session.scalars(stmt))


def get_latest(session: Session) -> GoldPriceHistory | None:
    """Get the most recent gold price."""
    stmt = select(GoldPriceHistory).order_by(GoldPriceHistory.price_date.desc()).limit(1)
    return session.scalar(stmt)


def get_on_or_before(session: Session, date_cutoff: date) -> GoldPriceHistory | None:
    """Get the latest gold price on or before a specific date."""
    stmt = (
        select(GoldPriceHistory)
        .where(GoldPriceHistory.price_date <= date_cutoff)
        .order_by(GoldPriceHistory.price_date.desc())
        .limit(1)
    )
    return session.scalar(stmt)


def list_between(session: Session, start_date: date, end_date: date) -> list[GoldPriceHistory]:
    """List gold prices between two dates, ascending order."""
    stmt = (
        select(GoldPriceHistory)
        .where(GoldPriceHistory.price_date >= start_date, GoldPriceHistory.price_date <= end_date)
        .order_by(GoldPriceHistory.price_date.asc())
    )
    return list(session.scalars(stmt))
