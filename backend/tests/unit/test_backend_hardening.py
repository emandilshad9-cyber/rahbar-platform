"""Backend hardening suite: generator reproducibility + gold_math edge cases.

These tests cover the deliverables of the backend hardening pass:

* `data-pipeline/generate_seed_data.py`: same inputs produce byte-identical
  output, the CSV matches the schema loaded by `seed_gold_history.py`, every
  date is ascending and every price is a positive Decimal, and the generated
  file passes the seed loader's validation gate end-to-end.
* `app/services/gold_math.py`: pure-Decimal edge cases around zero cost bases,
  weighted averages across holdings in different entry units, sub-tola gram
  conversions, and negative unrealised profit and loss.
"""

from __future__ import annotations

import csv
import importlib.util
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from types import ModuleType

import pytest

from app.core.enums import EntryUnit
from app.services import gold_math as gm

REPO_ROOT = Path(__file__).resolve().parents[3]
GENERATOR_SCRIPT = REPO_ROOT / "data-pipeline" / "generate_seed_data.py"
SEED_SCRIPT = REPO_ROOT / "data-pipeline" / "seed_gold_history.py"
COMMITTED_CSV = REPO_ROOT / "data-pipeline" / "gold_history_seed.csv"

EXPECTED_HEADER = ["price_date", "usd_per_oz", "usd_pkr", "pkr_per_gram"]


def _load_script(module_name: str, script_path: Path) -> ModuleType:
    """Import a top-level script file as a module (data-pipeline is not a package)."""
    spec = importlib.util.spec_from_file_location(module_name, script_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load spec for {script_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


gen = _load_script("generate_seed_data", GENERATOR_SCRIPT)
seed = _load_script("seed_gold_history_hardening", SEED_SCRIPT)


def _run_generator(output: Path, days: int, seed_value: int) -> None:
    exit_code = gen.main(["--output", str(output), "--days", str(days), "--seed", str(seed_value)])
    assert exit_code == 0


def _read_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


class TestGeneratorDeterminism:
    """`generate_seed_data.py` must be deterministic and loader-compatible."""

    def test_same_seed_same_days_is_byte_identical(self, tmp_path: Path) -> None:
        out_a = tmp_path / "a.csv"
        out_b = tmp_path / "b.csv"

        _run_generator(out_a, days=30, seed_value=42)
        _run_generator(out_b, days=30, seed_value=42)

        assert out_a.read_bytes() == out_b.read_bytes()

    def test_different_seeds_produce_different_output(self, tmp_path: Path) -> None:
        out_a = tmp_path / "a.csv"
        out_b = tmp_path / "b.csv"

        _run_generator(out_a, days=30, seed_value=1)
        _run_generator(out_b, days=30, seed_value=2)

        assert out_a.read_bytes() != out_b.read_bytes()

    def test_output_header_matches_seed_loader_schema(self, tmp_path: Path) -> None:
        out = tmp_path / "schema.csv"

        _run_generator(out, days=5, seed_value=0)

        first_line = out.read_text(encoding="utf-8").splitlines()[0]
        assert first_line == ",".join(EXPECTED_HEADER)
        assert seed.EXPECTED_HEADER == EXPECTED_HEADER

    def test_dates_are_strictly_ascending_and_consecutive(self, tmp_path: Path) -> None:
        out = tmp_path / "ascending.csv"

        _run_generator(out, days=50, seed_value=7)

        dates = [date.fromisoformat(row["price_date"]) for row in _read_rows(out)]
        assert len(dates) == 50
        for previous, current in zip(dates[:-1], dates[1:], strict=True):
            assert current > previous
            assert (current - previous) == timedelta(days=1)

    def test_every_price_is_a_positive_decimal(self, tmp_path: Path) -> None:
        out = tmp_path / "positive.csv"

        _run_generator(out, days=40, seed_value=13)

        for row in _read_rows(out):
            for column in ("usd_per_oz", "usd_pkr", "pkr_per_gram"):
                value = Decimal(row[column])
                assert isinstance(value, Decimal)
                assert value.is_finite()
                assert value > 0

    def test_generated_file_is_loadable_by_seed_pipeline(self, tmp_path: Path) -> None:
        out = tmp_path / "loadable.csv"

        _run_generator(out, days=60, seed_value=99)
        parsed = seed.load_rows(out)

        assert len(parsed) == 60
        assert parsed[0].price_date < parsed[-1].price_date
        for row in parsed:
            assert isinstance(row.pkr_per_gram, Decimal)
            assert row.pkr_per_gram > 0

    def test_file_uses_lf_endings_without_bom(self, tmp_path: Path) -> None:
        out = tmp_path / "linefeed.csv"

        _run_generator(out, days=5, seed_value=3)
        raw = out.read_bytes()

        assert b"\r\n" not in raw
        assert not raw.startswith(b"\xef\xbb\xbf")

    def test_generator_does_not_touch_committed_csv(self, tmp_path: Path) -> None:
        committed_digest = COMMITTED_CSV.read_bytes()
        out = tmp_path / "scratch.csv"

        _run_generator(out, days=10, seed_value=5)

        assert COMMITTED_CSV.read_bytes() == committed_digest
        assert out.resolve() != COMMITTED_CSV.resolve()


class TestGoldMathEdgeCases:
    """`gold_math` primitives must handle boundary cases with pure Decimal."""

    def test_zero_base_price_in_compute_change_is_reported_as_unavailable(self) -> None:
        today = date(2026, 12, 1)
        points = [
            gm.PricePoint(price_date=today - timedelta(days=7), pkr_per_gram=Decimal("0")),
            gm.PricePoint(price_date=today, pkr_per_gram=Decimal("25000")),
        ]

        result = gm.compute_change(points, today, gm.ChangeWindow.D7)

        assert result.available is False
        assert result.reason is gm.UnavailableReason.ZERO_BASE_PRICE
        assert result.change_pct is None

    def test_zero_cost_basis_holding_raises_on_naive_percentage_return(self) -> None:
        grams = gm.to_grams(Decimal("5"), EntryUnit.GRAM)
        zero_buy = gm.price_per_gram(Decimal("0"), EntryUnit.GRAM)
        current = gm.price_per_gram(Decimal("25000"), EntryUnit.GRAM)

        cost_basis = grams * zero_buy
        current_value = grams * current

        assert cost_basis == Decimal("0")
        assert current_value > 0
        assert isinstance(current_value - cost_basis, Decimal)
        with pytest.raises(ArithmeticError):
            _ = (current_value - cost_basis) / cost_basis * gm.HUNDRED

    def test_multi_holding_weighted_average_preserves_decimal_precision(self) -> None:
        h1_grams = gm.to_grams(Decimal("10"), EntryUnit.GRAM)
        h2_grams = gm.to_grams(Decimal("2"), EntryUnit.TOLA)
        h3_grams = gm.to_grams(Decimal("1"), EntryUnit.TEN_GRAM)

        h1_pg = gm.price_per_gram(Decimal("25000"), EntryUnit.GRAM)
        h2_pg = gm.price_per_gram(Decimal("290000"), EntryUnit.TOLA)
        h3_pg = gm.price_per_gram(Decimal("230000"), EntryUnit.TEN_GRAM)

        total_cost = h1_grams * h1_pg + h2_grams * h2_pg + h3_grams * h3_pg
        total_grams = h1_grams + h2_grams + h3_grams
        weighted = total_cost / total_grams

        for value in (h1_grams, h2_grams, h3_grams, h1_pg, h2_pg, h3_pg, weighted):
            assert isinstance(value, Decimal)

        assert weighted > 0
        assert min(h1_pg, h2_pg, h3_pg) <= weighted <= max(h1_pg, h2_pg, h3_pg)

        reconstructed = (weighted * total_grams).quantize(Decimal("0.01"))
        assert reconstructed == total_cost.quantize(Decimal("0.01"))

    def test_sub_tola_gram_conversion_is_precise(self) -> None:
        quarter_tola = gm.to_grams(Decimal("0.25"), EntryUnit.TOLA)
        thousandth_tola = gm.to_grams(Decimal("0.001"), EntryUnit.TOLA)
        one_masha = gm.to_grams(Decimal("1") / Decimal("12"), EntryUnit.TOLA)

        assert quarter_tola == gm.TOLA_GRAMS * Decimal("0.25")
        assert quarter_tola == Decimal("2.91595095")
        assert thousandth_tola == Decimal("0.0116638038")
        assert isinstance(thousandth_tola, Decimal)
        assert thousandth_tola > 0
        assert one_masha * Decimal("12") == gm.TOLA_GRAMS

    def test_negative_unrealised_pl_uses_decimal_arithmetic(self) -> None:
        quantity_grams = gm.to_grams(Decimal("10"), EntryUnit.GRAM)
        buy_pg = gm.price_per_gram(Decimal("25000"), EntryUnit.GRAM)
        current_pg = gm.price_per_gram(Decimal("22000"), EntryUnit.GRAM)

        cost_basis = quantity_grams * buy_pg
        current_value = quantity_grams * current_pg
        pnl = current_value - cost_basis
        pnl_pct = pnl / cost_basis * gm.HUNDRED

        assert isinstance(pnl, Decimal)
        assert isinstance(pnl_pct, Decimal)
        assert pnl == Decimal("-30000")
        assert pnl_pct == Decimal("-12")
        assert pnl < 0
