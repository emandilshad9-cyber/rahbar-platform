"""Macro signal service."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from typing import TYPE_CHECKING

from app.core.enums import MacroRiskLevel, MacroSignalStatus
from app.core.errors import AppError, ErrorCode
from app.models.macro_signal import MacroSignal
from app.repositories import macro_signal_repository
from app.schemas.macro import (
    CreateMacroSignalRequest,
    MacroSignalListResponse,
    MacroSignalResponse,
)

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def local_today() -> date:
    """Return the current date in UTC."""
    return datetime.now(tz=UTC).date()


def _compute_overall_risk(signals: list[MacroSignal]) -> MacroRiskLevel:
    """Compute the overall risk level from a list of signals."""
    if not signals:
        return MacroRiskLevel.STABLE

    has_geopolitical = any(s.risk_level == MacroRiskLevel.GEOPOLITICAL_STRESS for s in signals)
    if has_geopolitical:
        return MacroRiskLevel.GEOPOLITICAL_STRESS

    has_elevated = any(s.risk_level == MacroRiskLevel.ELEVATED_VOLATILITY for s in signals)
    if has_elevated:
        return MacroRiskLevel.ELEVATED_VOLATILITY

    return MacroRiskLevel.STABLE


def list_active_signals(session: Session) -> MacroSignalListResponse:
    """List active non-expired macro signals."""
    signals = macro_signal_repository.list_active(session, local_today())
    return MacroSignalListResponse(
        items=[MacroSignalResponse.model_validate(s) for s in signals],
        overall_risk_level=_compute_overall_risk(signals),
    )


def list_all_signals(
    session: Session,
    status: MacroSignalStatus | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[MacroSignalResponse]:
    """List all macro signals for admin view."""
    signals = macro_signal_repository.list_admin(session, status=status, limit=limit, offset=offset)
    return [MacroSignalResponse.model_validate(s) for s in signals]


def stage_signal(
    session: Session,
    payload: CreateMacroSignalRequest,
    actor_id: uuid.UUID,
) -> MacroSignalResponse:
    """Create a new macro signal in STAGED status."""
    signal = macro_signal_repository.create_signal(
        session,
        title=payload.title,
        summary=payload.summary,
        source_name=payload.source_name,
        source_url=payload.source_url,
        risk_level=payload.risk_level,
        effective_date=payload.effective_date,
        expiry_date=payload.expiry_date,
        created_by=actor_id,
    )
    session.commit()
    session.refresh(signal)
    return MacroSignalResponse.model_validate(signal)


def activate_signal(session: Session, signal_id: uuid.UUID) -> MacroSignalResponse:
    """Activate a staged macro signal."""
    signal = macro_signal_repository.get_by_id(session, signal_id)
    if signal is None:
        raise AppError(
            code=ErrorCode.NOT_FOUND,
            message="Macro signal not found",
            status_code=404,
        )

    if signal.expiry_date < local_today():
        raise AppError(
            code=ErrorCode.VALIDATION_ERROR,
            message="Cannot activate an expired macro signal",
            status_code=422,
        )

    if signal.status != MacroSignalStatus.STAGED:
        raise AppError(
            code=ErrorCode.CONFLICT,
            message="Only staged macro signals can be activated",
            status_code=409,
        )

    macro_signal_repository.update_status(session, signal, MacroSignalStatus.ACTIVE)
    session.commit()
    session.refresh(signal)
    return MacroSignalResponse.model_validate(signal)


def archive_signal(session: Session, signal_id: uuid.UUID) -> MacroSignalResponse:
    """Archive a macro signal."""
    signal = macro_signal_repository.get_by_id(session, signal_id)
    if signal is None:
        raise AppError(
            code=ErrorCode.NOT_FOUND,
            message="Macro signal not found",
            status_code=404,
        )

    if signal.status == MacroSignalStatus.ARCHIVED:
        raise AppError(
            code=ErrorCode.CONFLICT,
            message="Macro signal is already archived",
            status_code=409,
        )

    macro_signal_repository.update_status(session, signal, MacroSignalStatus.ARCHIVED)
    session.commit()
    session.refresh(signal)
    return MacroSignalResponse.model_validate(signal)
