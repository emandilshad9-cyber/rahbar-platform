"""Data-quality and failure-mode tests for the gold history seed pipeline."""

from __future__ import annotations

import hashlib
import importlib.util
import logging
import sys
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
SEED_SCRIPT = REPO_ROOT / "data-pipeline" / "seed_gold_history.py"

TROY_OUNCE_GRAMS = Decimal("31.1034768")
MIN_ROWS = 400
MIN_SPAN_DAYS = 365
MAX_DAILY_CHANGE = Decimal("0.15")
PAKISTAN_TZ = ZoneInfo("Asia/Karachi")

HEADER = "price_date,usd_per_oz,usd_pkr,pkr_per_gram"
GOOD_ROWS = (
    "2026-01-01,3000.0000,280.0000,27007.0000",
    "2026-01-02,3010.0000,280.0000,27097.0000",
    "2026-01-03,3020.0000,280.0000,27187.0000",
)


def load_module():
    """Import the loader by path; data-pipeline is not an importable package.

    The module is registered in sys.modules first because dataclasses resolves
    annotations through it during class creation.
    """
    spec = importlib.util.spec_from_file_location("seed_gold_history", SEED_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


seed = load_module()


def write_csv(tmp_path: Path, lines, name: str = "seed.csv") -> Path:
    """Write a CSV with LF endings and return its path."""
    path = tmp_path / name
    path.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    return path


def write_manifest(tmp_path: Path, csv_path: Path, digest: str | None = None) -> Path:
    """Write a sha256sum-style manifest for a CSV."""
    path = tmp_path / "seed.sha256"
    actual = digest or hashlib.sha256(csv_path.read_bytes()).hexdigest()
    path.write_text(f"{actual}  {csv_path.name}\n", encoding="utf-8")
    return path


def parse_committed_rows() -> list[seed.SeedRow]:
    return seed.load_rows(seed.DEFAULT_CSV)


class TestCommittedDatasetIntegrity:
    """The shipped CSV must match its manifest and never drift silently."""

    def test_files_exist(self):
        assert seed.DEFAULT_CSV.is_file()
        assert seed.DEFAULT_CHECKSUM.is_file()

    def test_checksum_matches_manifest(self):
        digest = seed.verify_checksum(seed.DEFAULT_CSV, seed.DEFAULT_CHECKSUM)

        assert digest == hashlib.sha256(seed.DEFAULT_CSV.read_bytes()).hexdigest()

    def test_manifest_holds_a_sha256_digest(self):
        digest = seed.read_expected_digest(seed.DEFAULT_CHECKSUM)

        assert len(digest) == 64
        assert digest == digest.lower()

    def test_file_uses_lf_endings_without_bom(self):
        raw = seed.DEFAULT_CSV.read_bytes()

        assert b"\r\n" not in raw
        assert not raw.startswith(b"\xef\xbb\xbf")

    def test_header_is_exact(self):
        first_line = seed.DEFAULT_CSV.read_text(encoding="utf-8").splitlines()[0]

        assert first_line == HEADER
        assert seed.EXPECTED_HEADER == HEADER.split(",")


class TestCommittedDatasetQuality:
    """Coverage and shape rules that keep the change windows computable."""

    def test_row_count_meets_minimum(self):
        assert len(parse_committed_rows()) >= MIN_ROWS

    def test_span_covers_a_full_year(self):
        rows = parse_committed_rows()

        assert (rows[-1].price_date - rows[0].price_date).days >= MIN_SPAN_DAYS

    def test_dates_are_strictly_ascending_and_unique(self):
        dates = [row.price_date for row in parse_committed_rows()]

        assert dates == sorted(dates)
        assert len(dates) == len(set(dates))

    def test_dates_are_consecutive_calendar_days(self):
        rows = parse_committed_rows()

        for previous, current in zip(rows[:-1], rows[1:], strict=True):
            assert (current.price_date - previous.price_date).days == 1

    def test_every_value_is_a_positive_decimal(self):
        for row in parse_committed_rows():
            for value in (row.usd_per_oz, row.usd_pkr, row.pkr_per_gram):
                assert isinstance(value, Decimal)
                assert value > 0
                assert value.is_finite()

    def test_prices_stay_in_a_realistic_pkr_range(self):
        prices = [row.pkr_per_gram for row in parse_committed_rows()]

        assert min(prices) > Decimal("5000")
        assert max(prices) < Decimal("200000")

    def test_day_over_day_moves_are_smooth(self):
        rows = parse_committed_rows()

        for previous, current in zip(rows[:-1], rows[1:], strict=True):
            change = abs(current.pkr_per_gram - previous.pkr_per_gram) / previous.pkr_per_gram
            assert change <= MAX_DAILY_CHANGE

    def test_pkr_per_gram_is_derivable_from_usd_and_fx(self):
        tolerance = Decimal("0.0001")

        for row in parse_committed_rows():
            expected = row.usd_per_oz * row.usd_pkr / TROY_OUNCE_GRAMS
            assert abs(row.pkr_per_gram - expected) <= tolerance

    def test_values_carry_four_decimal_places(self):
        for row in parse_committed_rows():
            assert -row.pkr_per_gram.as_tuple().exponent <= 4

    def test_series_ends_near_today(self):
        rows = parse_committed_rows()
        today = datetime.now(tz=UTC).astimezone(PAKISTAN_TZ).date()

        assert rows[-1].price_date <= today
        assert (today - rows[-1].price_date).days <= 30

    def test_history_reaches_past_the_365_day_lookback(self):
        rows = parse_committed_rows()
        today = datetime.now(tz=UTC).astimezone(PAKISTAN_TZ).date()

        assert rows[0].price_date <= today - timedelta(days=MIN_SPAN_DAYS)


class TestChecksumVerification:
    def test_mismatch_is_rejected(self, tmp_path):
        csv_path = write_csv(tmp_path, [HEADER, *GOOD_ROWS])
        manifest = write_manifest(tmp_path, csv_path, digest="0" * 64)

        with pytest.raises(seed.ChecksumError, match="mismatch"):
            seed.verify_checksum(csv_path, manifest)

    def test_bare_hex_manifest_is_accepted(self, tmp_path):
        csv_path = write_csv(tmp_path, [HEADER, *GOOD_ROWS])
        digest = hashlib.sha256(csv_path.read_bytes()).hexdigest()
        manifest = tmp_path / "bare.sha256"
        manifest.write_text(digest, encoding="utf-8")

        assert seed.verify_checksum(csv_path, manifest) == digest

    def test_empty_manifest_is_rejected(self, tmp_path):
        csv_path = write_csv(tmp_path, [HEADER, *GOOD_ROWS])
        manifest = tmp_path / "empty.sha256"
        manifest.write_text("   \n", encoding="utf-8")

        with pytest.raises(seed.ChecksumError, match="empty"):
            seed.verify_checksum(csv_path, manifest)

    @pytest.mark.parametrize("content", ["not-a-digest", "abc123", "z" * 64])
    def test_malformed_manifest_is_rejected(self, tmp_path, content):
        csv_path = write_csv(tmp_path, [HEADER, *GOOD_ROWS])
        manifest = tmp_path / "bad.sha256"
        manifest.write_text(content, encoding="utf-8")

        with pytest.raises(seed.ChecksumError):
            seed.verify_checksum(csv_path, manifest)

    def test_missing_manifest_is_rejected(self, tmp_path):
        csv_path = write_csv(tmp_path, [HEADER, *GOOD_ROWS])

        with pytest.raises(seed.ChecksumError, match="cannot read"):
            seed.verify_checksum(csv_path, tmp_path / "absent.sha256")

    def test_digest_detects_a_single_byte_change(self, tmp_path):
        csv_path = write_csv(tmp_path, [HEADER, *GOOD_ROWS])
        before = seed.compute_digest(csv_path)
        csv_path.write_bytes(csv_path.read_bytes().replace(b"3000", b"3001"))

        assert seed.compute_digest(csv_path) != before


class TestValidationGate:
    """Every malformed file is rejected before any database work."""

    def test_valid_file_parses(self, tmp_path):
        rows = seed.load_rows(write_csv(tmp_path, [HEADER, *GOOD_ROWS]))

        assert len(rows) == 3
        assert rows[0].pkr_per_gram == Decimal("27007.0000")

    def test_missing_file_is_rejected(self, tmp_path):
        with pytest.raises(seed.ValidationError, match="not found"):
            seed.load_rows(tmp_path / "nope.csv")

    def test_empty_file_is_rejected(self, tmp_path):
        path = tmp_path / "empty.csv"
        path.write_bytes(b"")

        with pytest.raises(seed.ValidationError, match="empty"):
            seed.load_rows(path)

    def test_header_only_file_is_rejected(self, tmp_path):
        with pytest.raises(seed.ValidationError, match="no data rows"):
            seed.load_rows(write_csv(tmp_path, [HEADER]))

    @pytest.mark.parametrize(
        "header",
        [
            "date,usd_per_oz,usd_pkr,pkr_per_gram",
            "price_date,usd_pkr,usd_per_oz,pkr_per_gram",
            "price_date,usd_per_oz,usd_pkr",
            "price_date,usd_per_oz,usd_pkr,pkr_per_gram,extra",
        ],
    )
    def test_wrong_header_is_rejected(self, tmp_path, header):
        with pytest.raises(seed.ValidationError, match="header"):
            seed.load_rows(write_csv(tmp_path, [header, *GOOD_ROWS]))

    def test_duplicate_date_is_rejected(self, tmp_path):
        lines = [HEADER, GOOD_ROWS[0], GOOD_ROWS[0]]

        with pytest.raises(seed.ValidationError, match="duplicate date"):
            seed.load_rows(write_csv(tmp_path, lines))

    def test_descending_date_is_rejected(self, tmp_path):
        lines = [HEADER, GOOD_ROWS[1], GOOD_ROWS[0]]

        with pytest.raises(seed.ValidationError, match="not ascending"):
            seed.load_rows(write_csv(tmp_path, lines))

    @pytest.mark.parametrize(
        "bad_date",
        ["01-01-2026", "2026/01/01", "2026-13-01", "2026-01-32", "", "yesterday"],
    )
    def test_non_iso_date_is_rejected(self, tmp_path, bad_date):
        lines = [HEADER, f"{bad_date},3000.0000,280.0000,27007.0000"]

        with pytest.raises(seed.ValidationError, match="ISO date"):
            seed.load_rows(write_csv(tmp_path, lines))

    @pytest.mark.parametrize("bad_value", ["abc", "NaN", "Infinity", "1e", "--5"])
    def test_non_numeric_value_is_rejected(self, tmp_path, bad_value):
        lines = [HEADER, f"2026-01-01,{bad_value},280.0000,27007.0000"]

        with pytest.raises(seed.ValidationError):
            seed.load_rows(write_csv(tmp_path, lines))

    @pytest.mark.parametrize("bad_value", ["0", "-1", "-0.0001"])
    def test_non_positive_value_is_rejected(self, tmp_path, bad_value):
        lines = [HEADER, f"2026-01-01,3000.0000,280.0000,{bad_value}"]

        with pytest.raises(seed.ValidationError, match="greater than 0"):
            seed.load_rows(write_csv(tmp_path, lines))

    def test_empty_cell_is_rejected(self, tmp_path):
        lines = [HEADER, "2026-01-01,3000.0000,,27007.0000"]

        with pytest.raises(seed.ValidationError, match="is empty"):
            seed.load_rows(write_csv(tmp_path, lines))

    def test_short_row_is_rejected(self, tmp_path):
        lines = [HEADER, "2026-01-01,3000.0000,280.0000"]

        with pytest.raises(seed.ValidationError, match="expected 4 columns"):
            seed.load_rows(write_csv(tmp_path, lines))

    def test_blank_row_is_rejected(self, tmp_path):
        lines = [HEADER, GOOD_ROWS[0], "", GOOD_ROWS[1]]

        with pytest.raises(seed.ValidationError, match="blank row"):
            seed.load_rows(write_csv(tmp_path, lines))

    @pytest.mark.parametrize(
        ("field_index", "value"),
        [(3, "999.0000"), (3, "600000.0000"), (1, "50.0000"), (2, "10.0000")],
    )
    def test_out_of_bounds_value_is_rejected(self, tmp_path, field_index, value):
        cells = ["2026-01-01", "3000.0000", "280.0000", "27007.0000"]
        cells[field_index] = value

        with pytest.raises(seed.ValidationError, match="outside"):
            seed.load_rows(write_csv(tmp_path, [HEADER, ",".join(cells)]))

    def test_large_daily_move_warns_without_failing(self, tmp_path, caplog):
        lines = [
            HEADER,
            "2026-01-01,3000.0000,280.0000,27007.0000",
            "2026-01-02,3600.0000,280.0000,40000.0000",
        ]

        with caplog.at_level(logging.WARNING, logger="seed_gold_history"):
            rows = seed.load_rows(write_csv(tmp_path, lines))

        assert len(rows) == 2
        assert any("large day-over-day move" in record.getMessage() for record in caplog.records)


class TestDryRun:
    def test_dry_run_validates_without_touching_the_database(self, tmp_path):
        csv_path = write_csv(tmp_path, [HEADER, *GOOD_ROWS])
        manifest = write_manifest(tmp_path, csv_path)

        summary = seed.run(csv_path, manifest, skip_checksum=False, dry_run=True)

        assert summary.dry_run is True
        assert summary.total_processed == 3
        assert summary.inserted == 0
        assert summary.updated == 0
        assert summary.skipped_live == 0
        assert summary.elapsed_ms >= 0

    def test_dry_run_on_the_committed_dataset(self):
        summary = seed.run(
            seed.DEFAULT_CSV, seed.DEFAULT_CHECKSUM, skip_checksum=False, dry_run=True
        )

        assert summary.dry_run is True
        assert summary.total_processed >= MIN_ROWS

    def test_dry_run_still_fails_on_bad_checksum(self, tmp_path):
        csv_path = write_csv(tmp_path, [HEADER, *GOOD_ROWS])
        manifest = write_manifest(tmp_path, csv_path, digest="1" * 64)

        with pytest.raises(seed.ChecksumError):
            seed.run(csv_path, manifest, skip_checksum=False, dry_run=True)

    def test_skip_checksum_bypasses_a_wrong_manifest(self, tmp_path, caplog):
        csv_path = write_csv(tmp_path, [HEADER, *GOOD_ROWS])
        manifest = write_manifest(tmp_path, csv_path, digest="2" * 64)

        with caplog.at_level(logging.WARNING, logger="seed_gold_history"):
            summary = seed.run(csv_path, manifest, skip_checksum=True, dry_run=True)

        assert summary.total_processed == 3
        assert any("checksum verification skipped" in r.getMessage() for r in caplog.records)


class TestCliExitCodes:
    def test_success_returns_zero(self, tmp_path):
        csv_path = write_csv(tmp_path, [HEADER, *GOOD_ROWS])
        manifest = write_manifest(tmp_path, csv_path)

        code = seed.main(
            ["--csv-path", str(csv_path), "--checksum-path", str(manifest), "--dry-run"]
        )

        assert code == seed.EXIT_OK

    def test_checksum_failure_returns_two(self, tmp_path):
        csv_path = write_csv(tmp_path, [HEADER, *GOOD_ROWS])
        manifest = write_manifest(tmp_path, csv_path, digest="3" * 64)

        code = seed.main(
            ["--csv-path", str(csv_path), "--checksum-path", str(manifest), "--dry-run"]
        )

        assert code == seed.EXIT_CHECKSUM

    def test_validation_failure_returns_three(self, tmp_path):
        csv_path = write_csv(tmp_path, [HEADER, "2026-01-01,3000,280,-5"])
        manifest = write_manifest(tmp_path, csv_path)

        code = seed.main(
            ["--csv-path", str(csv_path), "--checksum-path", str(manifest), "--dry-run"]
        )

        assert code == seed.EXIT_VALIDATION

    def test_committed_dataset_dry_run_returns_zero(self):
        assert seed.main(["--dry-run"]) == seed.EXIT_OK

    def test_parser_defaults_point_at_the_committed_files(self):
        args = seed.build_parser().parse_args([])

        assert args.csv_path == seed.DEFAULT_CSV
        assert args.checksum_path == seed.DEFAULT_CHECKSUM
        assert args.skip_checksum is False
        assert args.dry_run is False


class TestNoFloatArithmetic:
    def test_loader_source_has_no_float_or_round(self):
        source = SEED_SCRIPT.read_text(encoding="utf-8")

        assert "float(" not in source
        assert "round(" not in source

    def test_parsed_values_are_decimal_not_float(self, tmp_path):
        rows = seed.load_rows(write_csv(tmp_path, [HEADER, *GOOD_ROWS]))

        for row in rows:
            assert isinstance(row.pkr_per_gram, Decimal)
            assert not isinstance(row.pkr_per_gram, float)
