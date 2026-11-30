"""Unit tests for app.services.profile_service metrics and profile schemas."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.core.enums import Horizon, RiskTolerance
from app.schemas.profile import ProfileRequest, ProfileResponse
from app.services import profile_service

NOW = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)


def metrics(income: str, expenses: str, dependents: int, savings: str):
    return profile_service.compute_metrics(
        monthly_income=Decimal(income),
        monthly_expenses=Decimal(expenses),
        dependents=dependents,
        existing_savings=Decimal(savings),
    )


class TestInvestableSurplus:
    def test_positive_surplus(self):
        assert metrics("200000", "120000", 0, "0").investable_surplus == Decimal("80000")

    def test_zero_surplus_sets_liquidity_priority(self):
        result = metrics("100000", "100000", 0, "99999999")
        assert result.investable_surplus == Decimal("0")
        assert result.liquidity_priority is True

    def test_negative_surplus_is_allowed_and_flagged(self):
        result = metrics("50000", "80000", 0, "99999999")
        assert result.investable_surplus == Decimal("-30000")
        assert result.liquidity_priority is True

    def test_surplus_keeps_decimal_precision(self):
        result = metrics("100000.33", "50000.11", 0, "0")
        assert result.investable_surplus == Decimal("50000.22")


class TestEmergencyReserve:
    def test_no_dependents_is_three_months(self):
        assert metrics("1", "100000", 0, "0").recommended_emergency_reserve == Decimal("300000")

    def test_one_dependent_adds_half_month(self):
        assert metrics("1", "100000", 1, "0").recommended_emergency_reserve == Decimal("350000")

    def test_twenty_dependents_is_thirteen_months(self):
        assert metrics("1", "100000", 20, "0").recommended_emergency_reserve == Decimal("1300000")

    def test_odd_dependents_produce_half_month_precision(self):
        assert metrics("1", "1000.50", 3, "0").recommended_emergency_reserve == Decimal("4502.250")

    def test_zero_expenses_gives_zero_reserve(self):
        assert metrics("100000", "0", 5, "0").recommended_emergency_reserve == Decimal("0")


class TestEmergencyRatio:
    def test_ratio_is_none_when_reserve_is_zero(self):
        result = metrics("100000", "0", 0, "50000")
        assert result.emergency_ratio is None

    def test_zero_reserve_does_not_set_priority_when_surplus_positive(self):
        assert metrics("100000", "0", 0, "0").liquidity_priority is False

    def test_fully_funded_ratio_is_exactly_one(self):
        result = metrics("200000", "100000", 0, "300000")
        assert result.emergency_ratio == Decimal("1")
        assert result.liquidity_priority is False

    def test_underfunded_ratio_sets_priority(self):
        result = metrics("200000", "100000", 0, "299999.99")
        assert result.emergency_ratio < Decimal("1")
        assert result.liquidity_priority is True

    def test_overfunded_ratio_clears_priority(self):
        result = metrics("200000", "100000", 0, "600000")
        assert result.emergency_ratio == Decimal("2")
        assert result.liquidity_priority is False

    def test_zero_savings_gives_zero_ratio(self):
        result = metrics("200000", "100000", 0, "0")
        assert result.emergency_ratio == Decimal("0")
        assert result.liquidity_priority is True

    def test_repeating_ratio_keeps_full_precision(self):
        result = metrics("200000", "100000", 0, "100000")
        assert result.emergency_ratio == Decimal("100000") / Decimal("300000")
        assert result.emergency_ratio < Decimal("1")

    def test_comparison_uses_unrounded_value(self):
        result = metrics("200000", "100000", 0, "299999.999")
        assert result.emergency_ratio.quantize(Decimal("0.01")) == Decimal("1.00")
        assert result.liquidity_priority is True

    def test_boundary_just_above_one_clears_priority(self):
        result = metrics("200000", "100000", 0, "300000.01")
        assert result.liquidity_priority is False


class TestLiquidityPriority:
    @pytest.mark.parametrize(
        ("income", "expenses", "dependents", "savings", "expected"),
        [
            ("200000", "100000", 0, "300000", False),
            ("200000", "100000", 0, "0", True),
            ("100000", "100000", 0, "300000", True),
            ("50000", "80000", 2, "1000000", True),
            ("100000", "0", 0, "0", False),
            ("1", "0", 20, "0", False),
        ],
    )
    def test_combinations(self, income, expenses, dependents, savings, expected):
        assert metrics(income, expenses, dependents, savings).liquidity_priority is expected


class TestBoundaryValues:
    def test_maximum_allowed_values(self):
        result = metrics("100000000", "100000000", 20, "10000000000")
        assert result.investable_surplus == Decimal("0")
        assert result.recommended_emergency_reserve == Decimal("1300000000")
        assert result.liquidity_priority is True

    def test_smallest_positive_income(self):
        result = metrics("0.01", "0", 0, "0")
        assert result.investable_surplus == Decimal("0.01")
        assert result.liquidity_priority is False

    def test_very_large_savings_against_small_reserve(self):
        result = metrics("100000000", "0.01", 0, "10000000000")
        assert result.emergency_ratio > Decimal("1")
        assert result.liquidity_priority is False

    def test_no_float_artefacts(self):
        result = metrics("0.10", "0.20", 0, "0")
        assert result.investable_surplus == Decimal("-0.10")


class TestProfileRequestValidation:
    def valid_payload(self, **overrides):
        payload = {
            "monthly_income": "200000",
            "monthly_expenses": "100000",
            "dependents": 2,
            "existing_savings": "500000",
            "risk_tolerance": "MODERATE",
            "horizon": "LONG_TERM",
        }
        payload.update(overrides)
        return payload

    def test_valid_payload_parses_to_decimal_and_enums(self):
        request = ProfileRequest(**self.valid_payload())
        assert request.monthly_income == Decimal("200000")
        assert isinstance(request.monthly_income, Decimal)
        assert request.risk_tolerance is RiskTolerance.MODERATE
        assert request.horizon is Horizon.LONG_TERM

    @pytest.mark.parametrize("value", ["0", "-1", "100000001", "NaN", "Infinity"])
    def test_invalid_monthly_income_rejected(self, value):
        with pytest.raises(ValidationError):
            ProfileRequest(**self.valid_payload(monthly_income=value))

    @pytest.mark.parametrize("value", ["-1", "100000001", "NaN", "-Infinity"])
    def test_invalid_monthly_expenses_rejected(self, value):
        with pytest.raises(ValidationError):
            ProfileRequest(**self.valid_payload(monthly_expenses=value))

    def test_zero_expenses_allowed(self):
        assert ProfileRequest(**self.valid_payload(monthly_expenses="0")).monthly_expenses == 0

    def test_expenses_may_exceed_income(self):
        request = ProfileRequest(
            **self.valid_payload(monthly_income="50000", monthly_expenses="80000")
        )
        assert request.monthly_expenses > request.monthly_income

    @pytest.mark.parametrize("value", [-1, 21, "abc"])
    def test_invalid_dependents_rejected(self, value):
        with pytest.raises(ValidationError):
            ProfileRequest(**self.valid_payload(dependents=value))

    @pytest.mark.parametrize("value", [0, 20])
    def test_dependents_bounds_allowed(self, value):
        assert ProfileRequest(**self.valid_payload(dependents=value)).dependents == value

    @pytest.mark.parametrize("value", ["-1", "10000000001", "NaN"])
    def test_invalid_existing_savings_rejected(self, value):
        with pytest.raises(ValidationError):
            ProfileRequest(**self.valid_payload(existing_savings=value))

    @pytest.mark.parametrize("field", ["risk_tolerance", "horizon"])
    def test_invalid_enum_rejected(self, field):
        with pytest.raises(ValidationError):
            ProfileRequest(**self.valid_payload(**{field: "WRONG"}))

    def test_unknown_field_rejected(self):
        with pytest.raises(ValidationError):
            ProfileRequest(**self.valid_payload(user_id="abc"))

    @pytest.mark.parametrize(
        "field",
        [
            "monthly_income",
            "monthly_expenses",
            "dependents",
            "existing_savings",
            "risk_tolerance",
            "horizon",
        ],
    )
    def test_missing_field_rejected(self, field):
        payload = self.valid_payload()
        del payload[field]
        with pytest.raises(ValidationError):
            ProfileRequest(**payload)


class TestProfileResponseSerialization:
    def build(self, **overrides) -> ProfileResponse:
        data = {
            "monthly_income": Decimal("200000"),
            "monthly_expenses": Decimal("100000"),
            "dependents": 2,
            "existing_savings": Decimal("500000"),
            "risk_tolerance": RiskTolerance.MODERATE,
            "horizon": Horizon.LONG_TERM,
            "investable_surplus": Decimal("100000"),
            "recommended_emergency_reserve": Decimal("400000"),
            "emergency_ratio": Decimal("1.25"),
            "liquidity_priority": False,
            "updated_at": NOW,
        }
        data.update(overrides)
        return ProfileResponse(**data)

    def test_money_fields_serialize_as_two_decimal_strings(self):
        dumped = self.build().model_dump(mode="json")
        assert dumped["monthly_income"] == "200000.00"
        assert dumped["monthly_expenses"] == "100000.00"
        assert dumped["existing_savings"] == "500000.00"
        assert dumped["investable_surplus"] == "100000.00"
        assert dumped["recommended_emergency_reserve"] == "400000.00"
        assert dumped["emergency_ratio"] == "1.25"

    def test_negative_surplus_serializes_with_sign(self):
        dumped = self.build(investable_surplus=Decimal("-30000")).model_dump(mode="json")
        assert dumped["investable_surplus"] == "-30000.00"

    def test_none_ratio_serializes_as_null(self):
        dumped = self.build(emergency_ratio=None).model_dump(mode="json")
        assert dumped["emergency_ratio"] is None

    def test_repeating_ratio_rounds_half_up(self):
        ratio = Decimal("100000") / Decimal("300000")
        dumped = self.build(emergency_ratio=ratio).model_dump(mode="json")
        assert dumped["emergency_ratio"] == "0.33"

    def test_half_cent_rounds_up(self):
        dumped = self.build(investable_surplus=Decimal("0.005")).model_dump(mode="json")
        assert dumped["investable_surplus"] == "0.01"

    def test_non_money_fields_keep_native_types(self):
        dumped = self.build().model_dump(mode="json")
        assert dumped["dependents"] == 2
        assert dumped["liquidity_priority"] is False
        assert dumped["risk_tolerance"] == "MODERATE"
        assert dumped["horizon"] == "LONG_TERM"
        assert dumped["updated_at"].startswith("2026-11-30T12:00:00")
