"""Unit tests for macro service."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest
from pydantic import ValidationError

from app.core.enums import MacroRiskLevel, MacroSignalStatus
from app.core.errors import AppError
from app.schemas.macro import CreateMacroSignalRequest
from app.services import macro_service


class TestComputeOverallRisk:
    """Tests for _compute_overall_risk function."""

    def test_empty_signals_returns_stable(self) -> None:
        """Empty signal list returns STABLE."""
        result = macro_service._compute_overall_risk([])
        assert result == MacroRiskLevel.STABLE

    def test_stable_signals_only_returns_stable(self) -> None:
        """Only STABLE signals returns STABLE."""
        signals = [MagicMock(risk_level=MacroRiskLevel.STABLE)]
        result = macro_service._compute_overall_risk(signals)
        assert result == MacroRiskLevel.STABLE

    def test_elevated_volatility_takes_precedence_over_stable(self) -> None:
        """ELEVATED_VOLATILITY takes precedence over STABLE."""
        signals = [
            MagicMock(risk_level=MacroRiskLevel.STABLE),
            MagicMock(risk_level=MacroRiskLevel.ELEVATED_VOLATILITY),
        ]
        result = macro_service._compute_overall_risk(signals)
        assert result == MacroRiskLevel.ELEVATED_VOLATILITY

    def test_geopolitical_stress_takes_highest_precedence(self) -> None:
        """GEOPOLITICAL_STRESS takes precedence over all others."""
        signals = [
            MagicMock(risk_level=MacroRiskLevel.STABLE),
            MagicMock(risk_level=MacroRiskLevel.ELEVATED_VOLATILITY),
            MagicMock(risk_level=MacroRiskLevel.GEOPOLITICAL_STRESS),
        ]
        result = macro_service._compute_overall_risk(signals)
        assert result == MacroRiskLevel.GEOPOLITICAL_STRESS


class TestCreateMacroSignalRequestValidation:
    """Tests for CreateMacroSignalRequest validation."""

    def test_expiry_before_effective_raises_error(self) -> None:
        """expiry_date < effective_date raises ValueError."""
        with pytest.raises(ValidationError) as exc_info:
            CreateMacroSignalRequest(
                title="Test Signal",
                summary="A test macro signal for validation",
                source_name="Test Source",
                risk_level=MacroRiskLevel.STABLE,
                effective_date=datetime.now(tz=UTC).date() + timedelta(days=10),
                expiry_date=datetime.now(tz=UTC).date(),
            )
        assert "expiry_date must be >= effective_date" in str(exc_info.value)

    def test_invalid_source_url_scheme_raises_error(self) -> None:
        """Invalid URL scheme raises ValueError."""
        with pytest.raises(ValidationError) as exc_info:
            CreateMacroSignalRequest(
                title="Test Signal",
                summary="A test macro signal for validation",
                source_name="Test Source",
                source_url="ftp://invalid.com",
                risk_level=MacroRiskLevel.STABLE,
                effective_date=datetime.now(tz=UTC).date(),
                expiry_date=datetime.now(tz=UTC).date() + timedelta(days=30),
            )
        assert "must start with http:// or https://" in str(exc_info.value)

    def test_valid_https_url_accepted(self) -> None:
        """Valid HTTPS URL is accepted."""
        request = CreateMacroSignalRequest(
            title="Test Signal",
            summary="A test macro signal for validation",
            source_name="Test Source",
            source_url="https://example.com/article",
            risk_level=MacroRiskLevel.STABLE,
            effective_date=datetime.now(tz=UTC).date(),
            expiry_date=datetime.now(tz=UTC).date() + timedelta(days=30),
        )
        assert request.source_url == "https://example.com/article"

    def test_null_source_url_accepted(self) -> None:
        """Null source_url is accepted."""
        request = CreateMacroSignalRequest(
            title="Test Signal",
            summary="A test macro signal for validation",
            source_name="Test Source",
            risk_level=MacroRiskLevel.STABLE,
            effective_date=datetime.now(tz=UTC).date(),
            expiry_date=datetime.now(tz=UTC).date() + timedelta(days=30),
        )
        assert request.source_url is None


class TestActivateSignal:
    """Tests for activate_signal service function."""

    def test_activate_expired_signal_raises_422(self) -> None:
        """Activating an expired signal raises 422."""
        mock_session = MagicMock()
        mock_signal = MagicMock()
        mock_signal.expiry_date = datetime.now(tz=UTC).date() - timedelta(days=1)
        mock_signal.status = MacroSignalStatus.STAGED

        with patch.object(
            macro_service.macro_signal_repository, "get_by_id", return_value=mock_signal
        ):
            with patch.object(
                macro_service, "local_today", return_value=datetime.now(tz=UTC).date()
            ):
                with pytest.raises(AppError) as exc_info:
                    macro_service.activate_signal(mock_session, mock_signal.id)

        assert exc_info.value.status_code == 422
        assert "expired" in exc_info.value.message.lower()

    def test_activate_non_staged_signal_raises_409(self) -> None:
        """Activating a non-staged signal raises 409."""
        mock_session = MagicMock()
        mock_signal = MagicMock()
        mock_signal.expiry_date = datetime.now(tz=UTC).date() + timedelta(days=30)
        mock_signal.status = MacroSignalStatus.ACTIVE

        with patch.object(
            macro_service.macro_signal_repository, "get_by_id", return_value=mock_signal
        ):
            with patch.object(
                macro_service, "local_today", return_value=datetime.now(tz=UTC).date()
            ):
                with pytest.raises(AppError) as exc_info:
                    macro_service.activate_signal(mock_session, mock_signal.id)

        assert exc_info.value.status_code == 409
        assert "staged" in exc_info.value.message.lower()


class TestArchiveSignal:
    """Tests for archive_signal service function."""

    def test_archive_missing_signal_raises_404(self) -> None:
        """Archiving a missing signal raises 404."""
        mock_session = MagicMock()

        with patch.object(macro_service.macro_signal_repository, "get_by_id", return_value=None):
            with pytest.raises(AppError) as exc_info:
                macro_service.archive_signal(mock_session, MagicMock())

        assert exc_info.value.status_code == 404

    def test_archive_already_archived_raises_409(self) -> None:
        """Archiving an already archived signal raises 409."""
        mock_session = MagicMock()
        mock_signal = MagicMock()
        mock_signal.status = MacroSignalStatus.ARCHIVED

        with patch.object(
            macro_service.macro_signal_repository, "get_by_id", return_value=mock_signal
        ):
            with pytest.raises(AppError) as exc_info:
                macro_service.archive_signal(mock_session, mock_signal.id)

        assert exc_info.value.status_code == 409
        assert "already archived" in exc_info.value.message.lower()
