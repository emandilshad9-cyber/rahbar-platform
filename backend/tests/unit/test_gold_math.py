"""Unit tests for app.services.gold_math (pure Decimal, no I/O)."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.core.enums import EntryUnit
from app.models.gold_price_history import GoldPriceHistory
from app.services import gold_math as gm
from app.services.gold_math import (
    TOLA_GRAMS,
    TROY_OUNCE_GRAMS,
    ChangeWindow,
    PricePoint,
    UnavailableReason,
)

TODAY = date(2026, 11, 29)
USD_PER_OZ = Decimal("2000")
USD_PKR = Decimal("280")
TINY = Decimal("1e-18")


def point(days_ago: int, price: str) -> PricePoint:
    return PricePoint(price_date=TODAY - timedelta(days=days_ago), pkr_per_gram=Decimal(price))


def daily_history(days: int, start_price: int = 1000) -> list[PricePoint]:
    return [point(days - i, str(start_price + i)) for i in range(days + 1)]


class TestConstants:
    def test_exact_constant_values(self):
        assert TROY_OUNCE_GRAMS == Decimal("31.1034768")
        assert TOLA_GRAMS == Decimal("11.6638038")
        assert isinstance(TROY_OUNCE_GRAMS, Decimal)
        assert isinstance(TOLA_GRAMS, Decimal)

    def test_one_tola_is_exactly_0_375_troy_ounces(self):
        assert TROY_OUNCE_GRAMS * Decimal("0.375") == TOLA_GRAMS

    def test_unit_factors(self):
        assert gm.UNIT_GRAMS == {
            EntryUnit.TOLA: Decimal("11.6638038"),
            EntryUnit.GRAM: Decimal("1"),
            EntryUnit.TEN_GRAM: Decimal("10"),
        }
        assert EntryUnit.UNIT not in gm.UNIT_GRAMS


class TestBenchmarkPrices:
    def test_pkr_per_tola_golden_value_is_exact(self):
        result = gm.pkr_per_tola(USD_PER_OZ, USD_PKR)
        assert result == Decimal("210000")
        assert result == USD_PER_OZ * USD_PKR * Decimal("0.375")
        assert str(gm.round_money(result)) == "210000.00"

    def test_pkr_per_gram_golden_value(self):
        result = gm.pkr_per_gram(USD_PER_OZ, USD_PKR)
        assert abs(result * TROY_OUNCE_GRAMS - Decimal("560000")) < TINY
        assert abs(result - Decimal("210000") / TOLA_GRAMS) < TINY
        assert result.quantize(Decimal("0.0001")) == Decimal("18004.4181")
        assert str(gm.round_money(result)) == "18004.42"

    def test_pkr_per_10g_golden_value(self):
        result = gm.pkr_per_10g(USD_PER_OZ, USD_PKR)
        assert abs(result - Decimal("210000") / TOLA_GRAMS * 10) < TINY
        assert abs(result - gm.pkr_per_gram(USD_PER_OZ, USD_PKR) * 10) < TINY
        assert str(gm.round_money(result)) == "180044.18"

    def test_tola_equals_gram_price_times_tola_grams(self):
        per_gram = gm.pkr_per_gram(USD_PER_OZ, USD_PKR)
        assert abs(per_gram * TOLA_GRAMS - gm.pkr_per_tola(USD_PER_OZ, USD_PKR)) < TINY

    def test_zero_inputs_give_zero(self):
        assert gm.pkr_per_gram(Decimal("0"), USD_PKR) == 0
        assert gm.pkr_per_tola(USD_PER_OZ, Decimal("0")) == 0
        assert gm.pkr_per_10g(Decimal("0"), Decimal("0")) == 0

    def test_very_large_values(self):
        usd = Decimal("1000000000")
        fx = Decimal("1000000")
        assert gm.pkr_per_tola(usd, fx) == usd * fx * Decimal("0.375")
        assert abs(gm.pkr_per_gram(usd, fx) * TROY_OUNCE_GRAMS - usd * fx) < Decimal("1e-6")

    def test_very_small_values(self):
        usd = Decimal("0.0001")
        fx = Decimal("0.0001")
        assert gm.pkr_per_tola(usd, fx) == Decimal("0.00000000375")
        assert str(gm.round_money(gm.pkr_per_tola(usd, fx))) == "0.00"

    @pytest.mark.parametrize("func", [gm.pkr_per_gram, gm.pkr_per_tola, gm.pkr_per_10g])
    @pytest.mark.parametrize(
        ("usd", "fx"),
        [
            (2000.0, Decimal("280")),
            (Decimal("2000"), 280.0),
            (2000, Decimal("280")),
            (True, USD_PKR),
        ],
    )
    def test_non_decimal_inputs_raise_type_error(self, func, usd, fx):
        with pytest.raises(TypeError):
            func(usd, fx)


class TestUnitConversion:
    def test_two_tola_in_grams_is_exact(self):
        assert gm.to_grams(Decimal("2"), EntryUnit.TOLA) == Decimal("23.3276076")

    def test_ten_gram_and_gram(self):
        assert gm.to_grams(Decimal("1"), EntryUnit.TEN_GRAM) == Decimal("10")
        assert gm.to_grams(Decimal("1"), EntryUnit.GRAM) == Decimal("1")

    def test_zero_quantity(self):
        assert gm.to_grams(Decimal("0"), EntryUnit.TOLA) == 0

    def test_very_small_and_very_large_quantity(self):
        assert gm.to_grams(Decimal("0.00000001"), EntryUnit.TOLA) == Decimal("0.000000116638038")
        assert gm.to_grams(Decimal("1000000000"), EntryUnit.TEN_GRAM) == Decimal("10000000000")

    def test_unit_is_rejected_for_gold(self):
        with pytest.raises(ValueError, match="UNIT"):
            gm.to_grams(Decimal("1"), EntryUnit.UNIT)
        with pytest.raises(ValueError, match="UNIT"):
            gm.price_per_gram(Decimal("1"), EntryUnit.UNIT)

    @pytest.mark.parametrize("unit", ["TOLA", None, 1])
    def test_non_enum_unit_raises_type_error(self, unit):
        with pytest.raises(TypeError):
            gm.to_grams(Decimal("1"), unit)
        with pytest.raises(TypeError):
            gm.price_per_gram(Decimal("1"), unit)

    def test_float_quantity_and_price_raise_type_error(self):
        with pytest.raises(TypeError):
            gm.to_grams(2.0, EntryUnit.TOLA)
        with pytest.raises(TypeError):
            gm.price_per_gram(400000.0, EntryUnit.TOLA)

    def test_price_per_gram_by_unit(self):
        assert gm.price_per_gram(Decimal("1800"), EntryUnit.TEN_GRAM) == Decimal("180")
        assert gm.price_per_gram(Decimal("18000"), EntryUnit.GRAM) == Decimal("18000")
        per_gram = gm.price_per_gram(Decimal("210000"), EntryUnit.TOLA)
        assert abs(per_gram - gm.pkr_per_gram(USD_PER_OZ, USD_PKR)) < TINY

    def test_canonical_values_reproduce_invested_amount(self):
        grams = gm.to_grams(Decimal("2"), EntryUnit.TOLA)
        per_gram = gm.price_per_gram(Decimal("400000"), EntryUnit.TOLA)
        assert str(gm.round_money(grams * per_gram)) == "800000.00"
        assert Decimal("2") * Decimal("400000") == Decimal("800000")


class TestRoundMoney:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            ("0", "0.00"),
            ("0.005", "0.01"),
            ("0.004", "0.00"),
            ("0.0049999", "0.00"),
            ("2.675", "2.68"),
            ("1.005", "1.01"),
            ("-0.005", "-0.01"),
            ("-2.675", "-2.68"),
            ("123.4", "123.40"),
            ("99999999999999.995", "100000000000000.00"),
        ],
    )
    def test_round_half_up_two_decimals(self, value, expected):
        assert str(gm.round_money(Decimal(value))) == expected

    def test_no_binary_float_artefacts(self):
        total = Decimal("0.1") + Decimal("0.2")
        assert total == Decimal("0.3")
        assert str(gm.round_money(total)) == "0.30"

    def test_result_has_two_decimal_places(self):
        assert gm.round_money(Decimal("7")).as_tuple().exponent == -2

    @pytest.mark.parametrize("value", [0.1, 1, "1.00", None])
    def test_non_decimal_raises_type_error(self, value):
        with pytest.raises(TypeError):
            gm.round_money(value)


class TestFindOnOrBefore:
    def test_empty_history(self):
        assert gm.find_on_or_before([], TODAY) is None

    def test_exact_date_match(self):
        points = [point(10, "100"), point(7, "105"), point(0, "110")]
        assert gm.find_on_or_before(points, TODAY - timedelta(days=7)) == points[1]

    def test_between_rows_uses_earlier_row(self):
        points = [point(10, "100"), point(5, "105"), point(0, "110")]
        assert gm.find_on_or_before(points, TODAY - timedelta(days=7)) == points[0]

    def test_target_before_first_row(self):
        points = [point(5, "100"), point(0, "110")]
        assert gm.find_on_or_before(points, TODAY - timedelta(days=6)) is None

    def test_target_after_last_row(self):
        points = [point(5, "100"), point(3, "110")]
        assert gm.find_on_or_before(points, TODAY) == points[1]

    @pytest.mark.parametrize("target", ["2026-11-29", None, 20261129])
    def test_non_date_target_raises_type_error(self, target):
        with pytest.raises(TypeError):
            gm.find_on_or_before([point(0, "1")], target)


class TestComputeChange:
    def test_seven_day_golden_example(self):
        points = [point(7, "100"), point(0, "110")]
        result = gm.compute_change(points, TODAY, ChangeWindow.D7)
        assert result.available is True
        assert result.reason is None
        assert result.window is ChangeWindow.D7
        assert result.from_date == TODAY - timedelta(days=7)
        assert result.from_price == Decimal("100")
        assert result.to_price == Decimal("110")
        assert result.change_pct == Decimal("10")

    def test_window_between_rows_uses_earlier_row(self):
        points = [point(9, "80"), point(5, "90"), point(0, "100")]
        result = gm.compute_change(points, TODAY, ChangeWindow.D7)
        assert result.available is True
        assert result.from_date == TODAY - timedelta(days=9)
        assert result.from_price == Decimal("80")
        assert result.change_pct == Decimal("25")

    def test_today_missing_uses_latest_row_on_or_before_today(self):
        points = [point(9, "100"), point(2, "120")]
        result = gm.compute_change(points, TODAY, ChangeWindow.D7)
        assert result.to_price == Decimal("120")
        assert result.from_price == Decimal("100")
        assert result.change_pct == Decimal("20")

    def test_target_before_first_row_is_unavailable(self):
        points = [point(6, "100"), point(0, "110")]
        result = gm.compute_change(points, TODAY, ChangeWindow.D7)
        assert result.available is False
        assert result.reason is UnavailableReason.HISTORY_TOO_SHORT
        assert result.from_date is None
        assert result.from_price is None
        assert result.to_price is None
        assert result.change_pct is None

    @pytest.mark.parametrize("window", list(ChangeWindow))
    def test_one_row_history_is_unavailable_for_every_window(self, window):
        result = gm.compute_change([point(0, "100")], TODAY, window)
        assert result.available is False
        assert result.reason is UnavailableReason.HISTORY_TOO_SHORT

    @pytest.mark.parametrize("window", list(ChangeWindow))
    def test_empty_history_is_unavailable_for_every_window(self, window):
        result = gm.compute_change([], TODAY, window)
        assert result.available is False
        assert result.reason is UnavailableReason.NO_HISTORY

    def test_only_future_rows_is_no_history(self):
        points = [point(-1, "100"), point(-2, "110")]
        result = gm.compute_change(points, TODAY, ChangeWindow.SINCE_START)
        assert result.reason is UnavailableReason.NO_HISTORY

    def test_future_rows_are_ignored(self):
        points = [point(7, "100"), point(0, "110"), point(-3, "999")]
        result = gm.compute_change(points, TODAY, ChangeWindow.D7)
        assert result.to_price == Decimal("110")
        assert result.change_pct == Decimal("10")

    def test_two_rows_on_consecutive_days(self):
        points = [point(1, "200"), point(0, "201")]
        seven = gm.compute_change(points, TODAY, ChangeWindow.D7)
        since = gm.compute_change(points, TODAY, ChangeWindow.SINCE_START)
        assert seven.available is False
        assert seven.reason is UnavailableReason.HISTORY_TOO_SHORT
        assert since.available is True
        assert since.from_date == TODAY - timedelta(days=1)
        assert since.change_pct == Decimal("0.5")

    @pytest.mark.parametrize(
        ("window", "days"),
        [
            (ChangeWindow.D7, 7),
            (ChangeWindow.D30, 30),
            (ChangeWindow.D90, 90),
            (ChangeWindow.D180, 180),
            (ChangeWindow.D365, 365),
        ],
    )
    def test_each_fixed_window_on_long_history(self, window, days):
        points = daily_history(400)
        result = gm.compute_change(points, TODAY, window)
        from_price = Decimal(1000 + 400 - days)
        assert result.available is True
        assert result.from_date == TODAY - timedelta(days=days)
        assert result.from_price == from_price
        assert result.to_price == Decimal("1400")
        assert result.change_pct == (Decimal("1400") - from_price) / from_price * 100

    @pytest.mark.parametrize(
        ("window", "days"),
        [
            (ChangeWindow.D7, 7),
            (ChangeWindow.D30, 30),
            (ChangeWindow.D90, 90),
            (ChangeWindow.D180, 180),
            (ChangeWindow.D365, 365),
        ],
    )
    def test_each_fixed_window_one_day_short_is_unavailable(self, window, days):
        points = daily_history(days - 1)
        result = gm.compute_change(points, TODAY, window)
        assert result.available is False
        assert result.reason is UnavailableReason.HISTORY_TOO_SHORT

    def test_since_start_uses_first_row(self):
        points = daily_history(400)
        result = gm.compute_change(points, TODAY, ChangeWindow.SINCE_START)
        assert result.available is True
        assert result.from_date == TODAY - timedelta(days=400)
        assert result.from_price == Decimal("1000")
        assert result.change_pct == Decimal("40")

    def test_zero_from_price_does_not_divide_by_zero(self):
        points = [point(7, "0"), point(0, "110")]
        result = gm.compute_change(points, TODAY, ChangeWindow.D7)
        assert result.available is False
        assert result.reason is UnavailableReason.ZERO_BASE_PRICE
        assert result.change_pct is None

    def test_negative_change(self):
        points = [point(30, "200"), point(0, "150")]
        result = gm.compute_change(points, TODAY, ChangeWindow.D30)
        assert result.change_pct == Decimal("-25")

    def test_zero_change(self):
        points = [point(7, "100"), point(0, "100")]
        assert gm.compute_change(points, TODAY, ChangeWindow.D7).change_pct == 0

    def test_very_large_values(self):
        points = [point(7, "99999999999999.9999"), point(0, "199999999999999.9998")]
        result = gm.compute_change(points, TODAY, ChangeWindow.D7)
        assert result.change_pct == Decimal("100")

    def test_very_small_values(self):
        points = [point(7, "0.0001"), point(0, "0.0003")]
        result = gm.compute_change(points, TODAY, ChangeWindow.D7)
        assert result.change_pct == Decimal("200")

    def test_repeating_fraction_rounds_half_up_at_presentation(self):
        points = [point(7, "300"), point(0, "400")]
        result = gm.compute_change(points, TODAY, ChangeWindow.D7)
        assert str(gm.round_money(result.change_pct)) == "33.33"
        points = [point(7, "300"), point(0, "500")]
        result = gm.compute_change(points, TODAY, ChangeWindow.D7)
        assert str(gm.round_money(result.change_pct)) == "66.67"

    def test_float_price_in_history_raises_type_error(self):
        points = [
            PricePoint(price_date=TODAY - timedelta(days=7), pkr_per_gram=100.0),
            point(0, "110"),
        ]
        with pytest.raises(TypeError):
            gm.compute_change(points, TODAY, ChangeWindow.D7)

    def test_invalid_window_raises_type_error(self):
        with pytest.raises(TypeError):
            gm.compute_change([point(0, "1")], TODAY, "7D")

    def test_invalid_today_raises_type_error(self):
        with pytest.raises(TypeError):
            gm.compute_change([point(0, "1")], "2026-11-29", ChangeWindow.D7)


class TestComputeAllChanges:
    def test_returns_every_window_in_order(self):
        results = gm.compute_all_changes(daily_history(10), TODAY)
        assert [r.window for r in results] == list(ChangeWindow)
        assert [r.available for r in results] == [True, False, False, False, False, True]

    def test_empty_history(self):
        results = gm.compute_all_changes([], TODAY)
        assert len(results) == 6
        assert all(r.reason is UnavailableReason.NO_HISTORY for r in results)


class TestHighLow365d:
    def test_empty_history(self):
        result = gm.high_low_365d([], TODAY)
        assert result.high is None
        assert result.low is None

    def test_single_row(self):
        result = gm.high_low_365d([point(0, "100")], TODAY)
        assert result.high == Decimal("100")
        assert result.low == Decimal("100")

    def test_boundaries_are_inclusive_and_outside_rows_excluded(self):
        points = [
            point(366, "1"),
            point(365, "50"),
            point(100, "300"),
            point(0, "120"),
            point(-1, "9999"),
        ]
        result = gm.high_low_365d(points, TODAY)
        assert result.high == Decimal("300")
        assert result.low == Decimal("50")

    def test_only_rows_older_than_365_days(self):
        result = gm.high_low_365d([point(400, "100"), point(366, "200")], TODAY)
        assert result.high is None
        assert result.low is None

    def test_float_price_raises_type_error(self):
        points = [PricePoint(price_date=TODAY, pkr_per_gram=100.0)]
        with pytest.raises(TypeError):
            gm.high_low_365d(points, TODAY)

    def test_invalid_today_raises_type_error(self):
        with pytest.raises(TypeError):
            gm.high_low_365d([], None)


class TestHistoryUniqueness:
    def test_price_date_is_unique_by_design(self):
        unique_indexes = [
            index
            for index in GoldPriceHistory.__table__.indexes
            if index.unique and any("price_date" in str(expr) for expr in index.expressions)
        ]
        assert len(unique_indexes) == 1
