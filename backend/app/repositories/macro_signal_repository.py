"""Macro signal repository."""

from __future__ import annotations

import uuid
from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import select

from app.core.enums import MacroRiskLevel, MacroSignalStatus
from app.models.macro_signal import MacroSignal

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def create_signal(
    session: Session,
    title: str,
    summary: str,
    source_name: str,
    source_url: str | None,
    risk_level: MacroRiskLevel,
    effective_date: date,
    expiry_date: date,
    created_by: uuid.UUID,
) -> MacroSignal:
    """Create a new macro signal."""
    signal = MacroSignal(
        title=title,
        summary=summary,
        source_name=source_name,
        source_url=source_url,
        risk_level=risk_level,
        effective_date=effective_date,
        expiry_date=expiry_date,
        created_by=created_by,
    )
    session.add(signal)
    session.flush()
    return signal


def get_by_id(session: Session, signal_id: uuid.UUID) -> MacroSignal | None:
    """Get a macro signal by ID."""
    return session.get(MacroSignal, signal_id)


def list_active(session: Session, as_of: date) -> list[MacroSignal]:
    """List active non-expired signals as of a given date."""
    stmt = (
        select(MacroSignal)
        .where(MacroSignal.status == MacroSignalStatus.ACTIVE)
        .where(MacroSignal.effective_date <= as_of)
        .where(MacroSignal.expiry_date >= as_of)
        .order_by(MacroSignal.effective_date.desc(), MacroSignal.created_at.desc())
    )
    return list(session.scalars(stmt))


def list_admin(
    session: Session,
    status: MacroSignalStatus | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[MacroSignal]:
    """List macro signals for admin view with optional status filter."""
    stmt = select(MacroSignal)
    if status is not None:
        stmt = stmt.where(MacroSignal.status == status)
    stmt = stmt.order_by(MacroSignal.created_at.desc()).limit(limit).offset(offset)
    return list(session.scalars(stmt))


def update_status(
    session: Session,
    signal: MacroSignal,
    status: MacroSignalStatus,
) -> MacroSignal:
    """Update the status of a macro signal."""
    signal.status = status
    session.flush()
    return signal
