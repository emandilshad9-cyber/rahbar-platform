from __future__ import annotations

import hashlib
import json
import sys
import uuid
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from app.core.enums import MacroRiskLevel, MacroSignalStatus
from app.services.macro_context import (
    compute_overall_risk_level,
    format_macro_risk_context,
)

REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
DATA_PIPELINE_SCRIPTS = REPO_ROOT / "data-pipeline" / "scripts"
BACKEND_SCRIPTS = REPO_ROOT / "backend" / "scripts"


class TestBuildMacroSeed:
    def test_valid_csv_generates_json_and_checksum(self, tmp_path: Path) -> None:
        raw_macro = tmp_path / "raw" / "macro"
        raw_macro.mkdir(parents=True)

        csv_content = "indicator,value,unit,period,source_name,source_url\n"
        csv_content += "sbp_policy_rate,12.0,percent,2026-12-14,SBP,https://sbp.org.pk\n"
        csv_path = raw_macro / "macro_indicators_2026-12.csv"
        csv_path.write_bytes(csv_content.encode("utf-8"))

        sys.path.insert(0, str(DATA_PIPELINE_SCRIPTS))
        import build_macro_seed
        from build_macro_seed import (
            load_and_transform,
            validate_signals,
            write_json_and_checksum,
        )

        original_output_json = build_macro_seed.OUTPUT_JSON
        original_output_checksum = build_macro_seed.OUTPUT_CHECKSUM
        build_macro_seed.OUTPUT_JSON = tmp_path / "macro_signals_seed.json"
        build_macro_seed.OUTPUT_CHECKSUM = tmp_path / "macro_signals_seed.sha256"

        try:
            signals = load_and_transform(raw_macro)
            assert len(signals) == 1
            assert signals[0]["title"] == "SBP Policy Rate"
            assert signals[0]["status"] == "STAGED"
            assert signals[0]["risk_level"] == "ELEVATED_VOLATILITY"

            validate_signals(signals)

            digest = write_json_and_checksum(signals)
            assert len(digest) == 64

            assert build_macro_seed.OUTPUT_JSON.exists()
            assert build_macro_seed.OUTPUT_CHECKSUM.exists()

            json_bytes = build_macro_seed.OUTPUT_JSON.read_bytes()
            actual_digest = hashlib.sha256(json_bytes).hexdigest()
            assert actual_digest == digest
        finally:
            build_macro_seed.OUTPUT_JSON = original_output_json
            build_macro_seed.OUTPUT_CHECKSUM = original_output_checksum

    def test_validation_rejects_empty_title(self, tmp_path: Path) -> None:
        sys.path.insert(0, str(DATA_PIPELINE_SCRIPTS))
        from build_macro_seed import validate_signals

        signals = [
            {
                "title": "",
                "summary": "Test summary here",
                "source_name": "Test Source",
                "risk_level": "STABLE",
                "effective_date": "2026-12-01",
                "expiry_date": "2027-03-01",
                "status": "STAGED",
            }
        ]

        with pytest.raises(ValueError, match="title is empty or too short"):
            validate_signals(signals)

    def test_validation_rejects_invalid_risk_level(self, tmp_path: Path) -> None:
        sys.path.insert(0, str(DATA_PIPELINE_SCRIPTS))
        from build_macro_seed import validate_signals

        signals = [
            {
                "title": "Test Signal",
                "summary": "Test summary here",
                "source_name": "Test Source",
                "risk_level": "INVALID_LEVEL",
                "effective_date": "2026-12-01",
                "expiry_date": "2027-03-01",
                "status": "STAGED",
            }
        ]

        with pytest.raises(ValueError, match="invalid risk_level"):
            validate_signals(signals)

    def test_validation_rejects_expiry_before_effective(self, tmp_path: Path) -> None:
        sys.path.insert(0, str(DATA_PIPELINE_SCRIPTS))
        from build_macro_seed import validate_signals

        signals = [
            {
                "title": "Test Signal",
                "summary": "Test summary here",
                "source_name": "Test Source",
                "risk_level": "STABLE",
                "effective_date": "2027-03-01",
                "expiry_date": "2026-12-01",
                "status": "STAGED",
            }
        ]

        with pytest.raises(ValueError, match="expiry_date .* < effective_date"):
            validate_signals(signals)


class TestSeedMacroSignals:
    def test_dry_run_validates_and_reports_count(self, tmp_path: Path) -> None:
        signals = [
            {
                "title": "Test Signal",
                "summary": "Test summary content here",
                "source_name": "Test Source",
                "source_url": None,
                "risk_level": "STABLE",
                "effective_date": "2026-12-01",
                "expiry_date": "2027-03-01",
                "status": "STAGED",
            }
        ]

        json_path = tmp_path / "macro_signals_seed.json"
        json_content = json.dumps(signals, indent=2) + "\n"
        json_bytes = json_content.encode("utf-8")
        json_path.write_bytes(json_bytes)

        checksum_path = tmp_path / "macro_signals_seed.sha256"
        digest = hashlib.sha256(json_bytes).hexdigest()
        checksum_path.write_bytes(f"{digest}  macro_signals_seed.json\n".encode())

        sys.path.insert(0, str(BACKEND_SCRIPTS))
        from seed_macro_signals import dry_run, load_and_validate

        validated = load_and_validate(json_path, checksum_path)
        assert len(validated) == 1

        dry_run(validated)

    def test_bad_checksum_rejected(self, tmp_path: Path) -> None:
        signals = [
            {
                "title": "Test",
                "summary": "Test summary content",
                "source_name": "Src",
                "risk_level": "STABLE",
                "effective_date": "2026-12-01",
                "expiry_date": "2027-03-01",
                "status": "STAGED",
            }
        ]

        json_path = tmp_path / "macro_signals_seed.json"
        json_path.write_bytes(json.dumps(signals).encode("utf-8"))

        checksum_path = tmp_path / "macro_signals_seed.sha256"
        bad_hash = "0" * 64
        checksum_path.write_bytes(f"{bad_hash}  macro_signals_seed.json\n".encode())

        sys.path.insert(0, str(BACKEND_SCRIPTS))
        from seed_macro_signals import load_and_validate

        with pytest.raises(ValueError, match="checksum mismatch"):
            load_and_validate(json_path, checksum_path)

    def test_apply_signals_inserts_new_entries_as_staged(self) -> None:
        sys.path.insert(0, str(BACKEND_SCRIPTS))
        from seed_macro_signals import apply_signals

        signals = [
            {
                "title": "New Signal",
                "summary": "Brand new signal content",
                "source_name": "Test Source",
                "source_url": "https://example.com",
                "risk_level": "STABLE",
                "effective_date": "2026-12-01",
                "expiry_date": "2027-03-01",
                "status": "STAGED",
            }
        ]

        mock_session = MagicMock()
        mock_query = MagicMock()
        mock_session.query.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = None

        created_by = uuid.uuid4()

        with patch("app.models.macro_signal.MacroSignal") as mock_model:
            mock_instance = MagicMock()
            mock_model.return_value = mock_instance
            mock_model.title = "title"
            mock_model.effective_date = "effective_date"
            mock_model.source_name = "source_name"

            inserted, skipped = apply_signals(signals, created_by, mock_session)

        assert inserted == 1
        assert skipped == 0
        mock_session.add.assert_called_once()
        mock_session.commit.assert_called_once()

    def test_apply_signals_skips_existing_entries(self) -> None:
        sys.path.insert(0, str(BACKEND_SCRIPTS))
        from seed_macro_signals import apply_signals

        signals = [
            {
                "title": "Existing Signal",
                "summary": "This signal already exists",
                "source_name": "Test Source",
                "source_url": None,
                "risk_level": "ELEVATED_VOLATILITY",
                "effective_date": "2026-12-01",
                "expiry_date": "2027-03-01",
                "status": "STAGED",
            }
        ]

        mock_existing = MagicMock()
        mock_existing.status = MacroSignalStatus.ACTIVE

        mock_session = MagicMock()
        mock_query = MagicMock()
        mock_session.query.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = mock_existing

        created_by = uuid.uuid4()

        inserted, skipped = apply_signals(signals, created_by, mock_session)

        assert inserted == 0
        assert skipped == 1
        mock_session.add.assert_not_called()
        mock_session.commit.assert_called_once()

    def test_apply_signals_skips_archived_entries(self) -> None:
        sys.path.insert(0, str(BACKEND_SCRIPTS))
        from seed_macro_signals import apply_signals

        signals = [
            {
                "title": "Archived Signal",
                "summary": "This signal is archived",
                "source_name": "Test Source",
                "source_url": None,
                "risk_level": "STABLE",
                "effective_date": "2026-12-01",
                "expiry_date": "2027-03-01",
                "status": "STAGED",
            }
        ]

        mock_existing = MagicMock()
        mock_existing.status = MacroSignalStatus.ARCHIVED

        mock_session = MagicMock()
        mock_query = MagicMock()
        mock_session.query.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = mock_existing

        created_by = uuid.uuid4()

        inserted, skipped = apply_signals(signals, created_by, mock_session)

        assert inserted == 0
        assert skipped == 1
        mock_session.add.assert_not_called()


class TestComputeOverallRiskLevel:
    def test_empty_signals_returns_stable(self) -> None:
        result = compute_overall_risk_level([])
        assert result == MacroRiskLevel.STABLE

    def test_geopolitical_stress_has_highest_precedence(self) -> None:
        signals = [
            {"risk_level": "STABLE"},
            {"risk_level": "ELEVATED_VOLATILITY"},
            {"risk_level": "GEOPOLITICAL_STRESS"},
        ]
        result = compute_overall_risk_level(signals)
        assert result == MacroRiskLevel.GEOPOLITICAL_STRESS

    def test_elevated_volatility_beats_stable(self) -> None:
        signals = [
            {"risk_level": "STABLE"},
            {"risk_level": "ELEVATED_VOLATILITY"},
            {"risk_level": "STABLE"},
        ]
        result = compute_overall_risk_level(signals)
        assert result == MacroRiskLevel.ELEVATED_VOLATILITY

    def test_all_stable_returns_stable(self) -> None:
        signals = [
            {"risk_level": "STABLE"},
            {"risk_level": "STABLE"},
        ]
        result = compute_overall_risk_level(signals)
        assert result == MacroRiskLevel.STABLE

    def test_single_geopolitical_stress(self) -> None:
        signals = [{"risk_level": "GEOPOLITICAL_STRESS"}]
        result = compute_overall_risk_level(signals)
        assert result == MacroRiskLevel.GEOPOLITICAL_STRESS


class TestFormatMacroRiskContext:
    def test_empty_signals_returns_empty_string(self) -> None:
        result = format_macro_risk_context([])
        assert result == ""

    def test_excludes_expired_signals(self) -> None:
        signals = [
            {
                "title": "Expired Signal",
                "summary": "This signal is expired",
                "source_name": "Test Source",
                "risk_level": "ELEVATED_VOLATILITY",
                "status": "ACTIVE",
                "effective_date": "2025-01-01",
                "expiry_date": "2025-06-01",
            }
        ]
        result = format_macro_risk_context(signals, as_of_date=date(2026, 12, 31))
        assert result == ""

    def test_excludes_staged_signals(self) -> None:
        signals = [
            {
                "title": "Staged Signal",
                "summary": "This signal is staged",
                "source_name": "Test Source",
                "risk_level": "ELEVATED_VOLATILITY",
                "status": "STAGED",
                "effective_date": "2026-01-01",
                "expiry_date": "2027-12-31",
            }
        ]
        result = format_macro_risk_context(signals, as_of_date=date(2026, 12, 31))
        assert result == ""

    def test_excludes_archived_signals(self) -> None:
        signals = [
            {
                "title": "Archived Signal",
                "summary": "This signal is archived",
                "source_name": "Test Source",
                "risk_level": "ELEVATED_VOLATILITY",
                "status": "ARCHIVED",
                "effective_date": "2026-01-01",
                "expiry_date": "2027-12-31",
            }
        ]
        result = format_macro_risk_context(signals, as_of_date=date(2026, 12, 31))
        assert result == ""

    def test_includes_active_non_expired_signals(self) -> None:
        signals = [
            {
                "title": "Active Signal",
                "summary": "This signal is active and valid",
                "source_name": "Test Source",
                "risk_level": "ELEVATED_VOLATILITY",
                "status": "ACTIVE",
                "effective_date": "2026-01-01",
                "expiry_date": "2027-12-31",
            }
        ]
        result = format_macro_risk_context(signals, as_of_date=date(2026, 12, 31))
        assert "[MACRO RISK CONTEXT" in result
        assert "Active Signal" in result
        assert "ELEVATED_VOLATILITY" in result
        assert "Test Source" in result

    def test_deterministic_ordering_by_risk_then_date_then_title(self) -> None:
        signals = [
            {
                "title": "Beta Signal",
                "summary": "Lower risk signal",
                "source_name": "Source B",
                "risk_level": "STABLE",
                "status": "ACTIVE",
                "effective_date": "2026-06-01",
                "expiry_date": "2027-12-31",
            },
            {
                "title": "Alpha Signal",
                "summary": "Higher risk signal",
                "source_name": "Source A",
                "risk_level": "ELEVATED_VOLATILITY",
                "status": "ACTIVE",
                "effective_date": "2026-06-01",
                "expiry_date": "2027-12-31",
            },
            {
                "title": "Gamma Signal",
                "summary": "Highest risk signal",
                "source_name": "Source C",
                "risk_level": "GEOPOLITICAL_STRESS",
                "status": "ACTIVE",
                "effective_date": "2026-01-01",
                "expiry_date": "2027-12-31",
            },
        ]
        result = format_macro_risk_context(signals, as_of_date=date(2026, 12, 31))

        gamma_pos = result.find("Gamma Signal")
        alpha_pos = result.find("Alpha Signal")
        beta_pos = result.find("Beta Signal")

        assert gamma_pos < alpha_pos < beta_pos
        assert "Overall: GEOPOLITICAL_STRESS" in result
