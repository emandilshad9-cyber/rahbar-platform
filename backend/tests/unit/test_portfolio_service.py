"""Unit tests for portfolio conversions, valuation math and validation."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest

from app.core.enums import AssetClass, EntryUnit
from app.core.errors import AppError
from app.schemas.market import PriceOrigin
from app.schemas.portfolio import HoldingCreateRequest, HoldingWarning
from app.services import gold_math, portfolio_service
from app.services.adapters.fx_rate import MockFxAdapter
from app.services.adapters.gold_price import MockGoldAdapter

NOW = datetime(2026, 11, 30, 6, 0, tzinfo=UTC)
TODAY = date(2026, 11, 30)
USER_A = uuid.uuid4()
PRICE_PER_GRAM = Decimal("18000")


class FakeHolding:
    """Stand-in for a PortfolioHolding row."""

    def __init__(
        self,
        entered_quantity: Decimal,
        entered_unit: EntryUnit,
        entered_price_pkr: Decimal,
        purchase_date: date = TODAY,
        asset_class: AssetClass = AssetClass.GOLD,
        holding_id: uuid.UUID | None = None,
    ) -> None:
        self.id = holding_id or uuid.uuid4()
        self.user_id = USER_A
        self.asset_class = asset_class
        self.entered_quantity = entered_quantity
        self.entered_unit = entered_unit
        self.entered_price_pkr = entered_price_pkr
        self.quantity = gold_math.to_grams(entered_quantity, entered_unit)
        self.buy_price_pkr = gold_math.price_per_gram(entered_price_pkr, entered_unit)
        self.purchase_date = purchase_date
        self.created_at = NOW


class FakeHoldingRepo:
    """In-memory replacement for the holdings repository."""

    def __init__(self, holdings: list[FakeHolding] | None = None) -> None:
        self.holdings = holdings or []
        self.created: list[dict] = []
        self.deleted: list[uuid.UUID] = []

    def create(self, _session, **kwargs):
        holding = FakeHolding(
            entered_quantity=kwargs["entered_quantity"],
            entered_unit=kwargs["entered_unit"],
            entered_price_pkr=kwargs["entered_price_pkr"],
            purchase_date=kwargs["purchase_date"],
            asset_class=kwargs["asset_class"],
        )
        holding.quantity = kwargs["quantity"]
        holding.buy_price_pkr = kwargs["buy_price_pkr"]
        self.created.append(kwargs)
        self.holdings.append(holding)
        return holding

    def list_for_user(self, _session, user_id, limit=20, offset=0):
        owned = [h for h in self.holdings if h.user_id == user_id]
        return owned[offset : offset + limit]

    def count_for_user(self, _session, user_id):
        return len([h for h in self.holdings if h.user_id == user_id])

    def delete_for_user(self, _session, holding_id, user_id):
        for holding in self.holdings:
            if holding.id == holding_id and holding.user_id == user_id:
                self.holdings.remove(holding)
                self.deleted.append(holding_id)
                return True
        return False


class FakeBenchmarkRepo:
    """Benchmark history lookup used by the price-deviation check."""

    def __init__(self, pkr_per_gram: Decimal | None = None) -> None:
        self.pkr_per_gram = pkr_per_gram

    def get_on_or_before(self, _session, _cutoff):
        if self.pkr_per_gram is None:
            return None
        return type("Row", (), {"pkr_per_gram": self.pkr_per_gram})()


class FakeSession:
    def __init__(self) -> None:
        self.commits = 0

    def commit(self) -> None:
        self.commits += 1

    def flush(self) -> None:
        return None


@pytest.fixture
def settings(settings_factory):
    return settings_factory(
        DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
        FIREBASE_PROJECT_ID="test-project",
    )


@pytest.fixture
def repos(monkeypatch):
    holdings = FakeHoldingRepo()
    benchmark = FakeBenchmarkRepo()
    monkeypatch.setattr(portfolio_service, "portfolio_holding_repository", holdings)
    monkeypatch.setattr(portfolio_service, "gold_price_history_repository", benchmark)
    return holdings, benchmark


def stub_price(monkeypatch, price: Decimal = PRICE_PER_GRAM, stale: bool = False) -> None:
    """Replace the market price lookup with a fixed value."""

    def fake_current_price(_session, _settings, _gold, _fx, _now):
        from app.schemas.portfolio import PriceMeta

        meta = PriceMeta(
            pkr_per_gram=price,
            fetched_at=NOW,
            source=PriceOrigin.CACHE,
            is_stale=stale,
        )
        return price, meta

    monkeypatch.setattr(portfolio_service, "_current_price", fake_current_price)


def request(**overrides) -> HoldingCreateRequest:
    payload = {
        "quantity": Decimal("2"),
        "unit": EntryUnit.TOLA,
        "buy_price_pkr": Decimal("400000"),
        "purchase_date": TODAY,
    }
    payload.update(overrides)
    return HoldingCreateRequest(**payload)


def summary(session, settings, monkeypatch, price=PRICE_PER_GRAM, stale=False):
    stub_price(monkeypatch, price, stale)
    return portfolio_service.get_summary(
        session, USER_A, settings, MockGoldAdapter(), MockFxAdapter(), now=NOW
    )


class TestUnitConversion:
    def test_two_tola_converts_to_exact_grams(self, repos, settings):
        session = FakeSession()
        response = portfolio_service.add_holding(session, USER_A, request(), now=NOW)

        assert repos[0].created[0]["quantity"] == Decimal("23.3276076")
        assert response.holding.quantity_grams == Decimal("23.3276076")

    def test_ten_gram_unit_converts(self, repos, settings):
        portfolio_service.add_holding(
            FakeSession(),
            USER_A,
            request(quantity=Decimal("3"), unit=EntryUnit.TEN_GRAM),
            now=NOW,
        )

        assert repos[0].created[0]["quantity"] == Decimal("30")

    def test_gram_unit_is_identity(self, repos, settings):
        portfolio_service.add_holding(
            FakeSession(),
            USER_A,
            request(quantity=Decimal("50"), unit=EntryUnit.GRAM),
            now=NOW,
        )

        assert repos[0].created[0]["quantity"] == Decimal("50")

    def test_buy_price_is_normalised_per_gram(self, repos, settings):
        portfolio_service.add_holding(FakeSession(), USER_A, request(), now=NOW)
        stored = repos[0].created[0]

        assert stored["buy_price_pkr"] == Decimal("400000") / gold_math.TOLA_GRAMS
        assert stored["entered_price_pkr"] == Decimal("400000")
        assert stored["entered_unit"] is EntryUnit.TOLA

    def test_grams_to_tola_round_trip(self, repos, settings):
        response = portfolio_service.add_holding(FakeSession(), USER_A, request(), now=NOW)

        assert response.holding.quantity_tola == Decimal("2")

    def test_invested_is_exact_from_entered_values(self, repos, settings):
        response = portfolio_service.add_holding(FakeSession(), USER_A, request(), now=NOW)

        assert response.holding.total_invested == Decimal("800000")
        assert response.holding.model_dump(mode="json")["total_invested"] == "800000.00"


class TestCreateValidation:
    def test_future_purchase_date_is_rejected(self, repos, settings):
        with pytest.raises(AppError) as exc_info:
            portfolio_service.add_holding(
                FakeSession(), USER_A, request(purchase_date=TODAY + timedelta(days=1)), now=NOW
            )

        assert exc_info.value.status_code == 422
        assert exc_info.value.details[0].field == "purchase_date"

    def test_today_is_accepted(self, repos, settings):
        response = portfolio_service.add_holding(
            FakeSession(), USER_A, request(purchase_date=TODAY), now=NOW
        )

        assert response.holding.purchase_date == TODAY

    def test_past_date_is_accepted(self, repos, settings):
        past = TODAY - timedelta(days=400)
        response = portfolio_service.add_holding(
            FakeSession(), USER_A, request(purchase_date=past), now=NOW
        )

        assert response.holding.purchase_date == past

    def test_future_date_is_judged_in_karachi_time(self, repos, settings):
        late_utc = datetime(2026, 11, 30, 20, 0, tzinfo=UTC)

        response = portfolio_service.add_holding(
            FakeSession(), USER_A, request(purchase_date=date(2026, 12, 1)), now=late_utc
        )

        assert response.holding.purchase_date == date(2026, 12, 1)

    def test_quantity_above_grams_limit_is_rejected(self, repos, settings):
        with pytest.raises(AppError) as exc_info:
            portfolio_service.add_holding(
                FakeSession(),
                USER_A,
                request(quantity=Decimal("100001"), unit=EntryUnit.GRAM),
                now=NOW,
            )

        assert exc_info.value.status_code == 422
        assert exc_info.value.details[0].field == "quantity"

    def test_quantity_at_grams_limit_is_accepted(self, repos, settings):
        response = portfolio_service.add_holding(
            FakeSession(), USER_A, request(quantity=Decimal("100000"), unit=EntryUnit.GRAM), now=NOW
        )

        assert response.holding.quantity_grams == Decimal("100000")

    def test_tola_quantity_over_limit_is_rejected(self, repos, settings):
        with pytest.raises(AppError):
            portfolio_service.add_holding(
                FakeSession(),
                USER_A,
                request(quantity=Decimal("9000"), unit=EntryUnit.TOLA),
                now=NOW,
            )

    def test_unit_entry_unit_is_rejected(self, repos, settings):
        with pytest.raises(AppError) as exc_info:
            portfolio_service.add_holding(
                FakeSession(), USER_A, request(unit=EntryUnit.UNIT), now=NOW
            )

        assert exc_info.value.details[0].field == "unit"

    def test_non_gold_asset_class_is_rejected(self, repos, settings):
        with pytest.raises(AppError) as exc_info:
            portfolio_service.add_holding(
                FakeSession(), USER_A, request(asset_class=AssetClass.STOCK), now=NOW
            )

        assert exc_info.value.details[0].field == "asset_class"

    @pytest.mark.parametrize("value", [Decimal("0"), Decimal("-1")])
    def test_non_positive_quantity_rejected_by_schema(self, value):
        with pytest.raises(ValueError, match="greater than"):
            request(quantity=value)

    @pytest.mark.parametrize("value", [Decimal("0"), Decimal("-5")])
    def test_non_positive_price_rejected_by_schema(self, value):
        with pytest.raises(ValueError, match="greater than"):
            request(buy_price_pkr=value)

    def test_unknown_field_rejected_by_schema(self):
        with pytest.raises(ValueError, match="Extra inputs"):
            HoldingCreateRequest(
                quantity=Decimal("1"),
                unit=EntryUnit.GRAM,
                buy_price_pkr=Decimal("1"),
                purchase_date=TODAY,
                user_id="abc",
            )

    def test_commit_happens_once(self, repos, settings):
        session = FakeSession()
        portfolio_service.add_holding(session, USER_A, request(), now=NOW)

        assert session.commits == 1

    def test_rejected_request_does_not_commit(self, repos, settings):
        session = FakeSession()
        with pytest.raises(AppError):
            portfolio_service.add_holding(
                session, USER_A, request(purchase_date=TODAY + timedelta(days=5)), now=NOW
            )

        assert session.commits == 0
        assert repos[0].created == []


class TestPriceDeviationWarning:
    def test_no_warning_without_benchmark_row(self, repos, settings):
        response = portfolio_service.add_holding(FakeSession(), USER_A, request(), now=NOW)

        assert response.warnings == []

    def test_no_warning_when_price_is_close(self, repos, settings):
        repos[1].pkr_per_gram = Decimal("400000") / gold_math.TOLA_GRAMS

        response = portfolio_service.add_holding(FakeSession(), USER_A, request(), now=NOW)

        assert response.warnings == []

    def test_warning_when_price_far_above_benchmark(self, repos, settings):
        repos[1].pkr_per_gram = Decimal("10000")

        response = portfolio_service.add_holding(FakeSession(), USER_A, request(), now=NOW)

        assert response.warnings == [HoldingWarning.PRICE_DEVIATION]

    def test_warning_when_price_far_below_benchmark(self, repos, settings):
        repos[1].pkr_per_gram = Decimal("100000")

        response = portfolio_service.add_holding(FakeSession(), USER_A, request(), now=NOW)

        assert response.warnings == [HoldingWarning.PRICE_DEVIATION]

    def test_exactly_at_threshold_does_not_warn(self, repos, settings):
        repos[1].pkr_per_gram = Decimal("100")

        response = portfolio_service.add_holding(
            FakeSession(),
            USER_A,
            request(quantity=Decimal("1"), unit=EntryUnit.GRAM, buy_price_pkr=Decimal("125")),
            now=NOW,
        )

        assert response.warnings == []

    def test_just_above_threshold_warns(self, repos, settings):
        repos[1].pkr_per_gram = Decimal("100")

        response = portfolio_service.add_holding(
            FakeSession(),
            USER_A,
            request(quantity=Decimal("1"), unit=EntryUnit.GRAM, buy_price_pkr=Decimal("125.01")),
            now=NOW,
        )

        assert response.warnings == [HoldingWarning.PRICE_DEVIATION]

    def test_exact_lower_threshold_does_not_warn(self, repos, settings):
        repos[1].pkr_per_gram = Decimal("100")

        response = portfolio_service.add_holding(
            FakeSession(),
            USER_A,
            request(quantity=Decimal("1"), unit=EntryUnit.GRAM, buy_price_pkr=Decimal("75")),
            now=NOW,
        )

        assert response.warnings == []

    def test_holding_is_still_saved_with_a_warning(self, repos, settings):
        repos[1].pkr_per_gram = Decimal("1000")

        response = portfolio_service.add_holding(FakeSession(), USER_A, request(), now=NOW)

        assert response.warnings == [HoldingWarning.PRICE_DEVIATION]
        assert len(repos[0].created) == 1

    def test_zero_benchmark_is_skipped(self, repos, settings):
        repos[1].pkr_per_gram = Decimal("0")

        response = portfolio_service.add_holding(FakeSession(), USER_A, request(), now=NOW)

        assert response.warnings == []


class TestEmptyPortfolio:
    def test_zero_totals_and_no_price_meta(self, repos, settings, monkeypatch):
        result = summary(FakeSession(), settings, monkeypatch)

        assert result.total_invested == Decimal("0")
        assert result.current_value == Decimal("0")
        assert result.net_pl == Decimal("0")
        assert result.net_pl_pct is None
        assert result.total_grams == Decimal("0")
        assert result.total_tola == Decimal("0")
        assert result.holdings == []
        assert result.allocation == []
        assert result.price_meta is None
        assert result.holdings_count == 0

    def test_empty_portfolio_serializes_zeros_as_strings(self, repos, settings, monkeypatch):
        dumped = summary(FakeSession(), settings, monkeypatch).model_dump(mode="json")

        assert dumped["total_invested"] == "0.00"
        assert dumped["net_pl"] == "0.00"
        assert dumped["net_pl_pct"] is None

    def test_empty_portfolio_never_calls_the_price_provider(self, repos, settings, monkeypatch):
        def explode(*_args, **_kwargs):
            raise AssertionError("price provider must not be called")

        monkeypatch.setattr(portfolio_service, "_current_price", explode)
        result = portfolio_service.get_summary(
            FakeSession(), USER_A, settings, MockGoldAdapter(), MockFxAdapter(), now=NOW
        )

        assert result.holdings_count == 0


class TestValuationMath:
    def one_holding(self, repos, entered_price="400000"):
        repos[0].holdings.append(FakeHolding(Decimal("2"), EntryUnit.TOLA, Decimal(entered_price)))

    def test_gain_is_computed(self, repos, settings, monkeypatch):
        self.one_holding(repos, "400000")
        result = summary(FakeSession(), settings, monkeypatch, price=Decimal("40000"))

        expected_value = Decimal("40000") * Decimal("23.3276076")
        assert result.current_value == expected_value
        assert result.total_invested == Decimal("800000")
        assert result.net_pl == expected_value - Decimal("800000")
        assert result.net_pl > 0
        assert result.net_pl_pct > 0

    def test_loss_is_computed(self, repos, settings, monkeypatch):
        self.one_holding(repos, "400000")
        result = summary(FakeSession(), settings, monkeypatch, price=Decimal("20000"))

        assert result.net_pl < 0
        assert result.net_pl_pct < 0

    def test_zero_profit_when_price_matches_cost(self, repos, settings, monkeypatch):
        self.one_holding(repos, "400000")
        per_gram = Decimal("400000") / gold_math.TOLA_GRAMS

        result = summary(FakeSession(), settings, monkeypatch, price=per_gram)

        assert result.net_pl == Decimal("0")
        assert result.net_pl_pct == Decimal("0")
        assert result.model_dump(mode="json")["net_pl"] == "0.00"

    def test_golden_doubling_gives_100_percent(self, repos, settings, monkeypatch):
        repos[0].holdings.append(FakeHolding(Decimal("10"), EntryUnit.GRAM, Decimal("18000")))
        result = summary(FakeSession(), settings, monkeypatch, price=Decimal("36000"))

        assert result.total_invested == Decimal("180000")
        assert result.current_value == Decimal("360000")
        assert result.net_pl == Decimal("180000")
        assert result.net_pl_pct == Decimal("100")

    def test_percent_is_null_when_nothing_invested(self, repos, settings, monkeypatch):
        holding = FakeHolding(Decimal("1"), EntryUnit.GRAM, Decimal("1"))
        holding.entered_price_pkr = Decimal("0")
        repos[0].holdings.append(holding)

        result = summary(FakeSession(), settings, monkeypatch)

        assert result.total_invested == Decimal("0")
        assert result.net_pl_pct is None
        assert result.holdings[0].unrealised_return_pct is None

    def test_totals_sum_unrounded_values(self, repos, settings, monkeypatch):
        for _ in range(3):
            repos[0].holdings.append(FakeHolding(Decimal("1"), EntryUnit.GRAM, Decimal("0.005")))

        result = summary(FakeSession(), settings, monkeypatch)

        assert result.total_invested == Decimal("0.015")
        assert result.model_dump(mode="json")["total_invested"] == "0.02"

    def test_total_grams_and_tola(self, repos, settings, monkeypatch):
        repos[0].holdings.append(FakeHolding(Decimal("1"), EntryUnit.TOLA, Decimal("400000")))
        repos[0].holdings.append(FakeHolding(Decimal("10"), EntryUnit.GRAM, Decimal("40000")))

        result = summary(FakeSession(), settings, monkeypatch)

        assert result.total_grams == Decimal("11.6638038") + Decimal("10")
        assert result.total_tola == result.total_grams / gold_math.TOLA_GRAMS

    def test_per_holding_weights_sum_to_one_hundred(self, repos, settings, monkeypatch):
        repos[0].holdings.append(FakeHolding(Decimal("1"), EntryUnit.GRAM, Decimal("18000")))
        repos[0].holdings.append(FakeHolding(Decimal("3"), EntryUnit.GRAM, Decimal("18000")))

        result = summary(FakeSession(), settings, monkeypatch)
        weights = [h.portfolio_weight_pct for h in result.holdings]

        assert sum(weights) == Decimal("100")
        assert weights[0] == Decimal("25")

    def test_allocation_groups_by_asset_class(self, repos, settings, monkeypatch):
        repos[0].holdings.append(FakeHolding(Decimal("1"), EntryUnit.GRAM, Decimal("18000")))
        repos[0].holdings.append(FakeHolding(Decimal("1"), EntryUnit.GRAM, Decimal("18000")))

        result = summary(FakeSession(), settings, monkeypatch)

        assert len(result.allocation) == 1
        assert result.allocation[0].asset_class is AssetClass.GOLD
        assert result.allocation[0].weight_pct == Decimal("100")

    def test_price_meta_propagates_staleness(self, repos, settings, monkeypatch):
        self.one_holding(repos)
        result = summary(FakeSession(), settings, monkeypatch, stale=True)

        assert result.price_meta.is_stale is True
        assert result.price_meta.source is PriceOrigin.CACHE
        assert result.price_meta.pkr_per_gram == PRICE_PER_GRAM

    def test_all_money_fields_are_strings(self, repos, settings, monkeypatch):
        self.one_holding(repos)
        dumped = summary(FakeSession(), settings, monkeypatch).model_dump(mode="json")

        for field in ("total_invested", "current_value", "net_pl", "total_grams", "total_tola"):
            assert isinstance(dumped[field], str), field
        assert isinstance(dumped["net_pl_pct"], str)
        assert isinstance(dumped["holdings"][0]["current_value"], str)

    def test_disclaimer_is_present(self, repos, settings, monkeypatch):
        result = summary(FakeSession(), settings, monkeypatch)

        assert "indicative benchmark" in result.disclaimer.lower()
        assert "unrealised" in result.disclaimer.lower()


class TestPriceUnavailable:
    def test_price_failure_propagates_when_holdings_exist(self, repos, settings, monkeypatch):
        repos[0].holdings.append(FakeHolding(Decimal("1"), EntryUnit.GRAM, Decimal("18000")))

        def raise_unavailable(*_args, **_kwargs):
            from app.core.errors import ErrorCode

            raise AppError(code=ErrorCode.PRICE_UNAVAILABLE, status_code=503)

        monkeypatch.setattr(portfolio_service, "_current_price", raise_unavailable)

        with pytest.raises(AppError) as exc_info:
            portfolio_service.get_summary(
                FakeSession(), USER_A, settings, MockGoldAdapter(), MockFxAdapter(), now=NOW
            )

        assert exc_info.value.status_code == 503
        assert exc_info.value.code.value == "PRICE_UNAVAILABLE"


class TestDeleteHolding:
    def test_owner_can_delete(self, repos, settings, monkeypatch):
        holding = FakeHolding(Decimal("1"), EntryUnit.GRAM, Decimal("18000"))
        repos[0].holdings.append(holding)
        stub_price(monkeypatch)
        session = FakeSession()

        result = portfolio_service.delete_holding(
            session, USER_A, holding.id, settings, MockGoldAdapter(), MockFxAdapter(), now=NOW
        )

        assert repos[0].deleted == [holding.id]
        assert result.holdings_count == 0
        assert session.commits == 1

    def test_missing_holding_raises_not_found(self, repos, settings):
        with pytest.raises(AppError) as exc_info:
            portfolio_service.delete_holding(
                FakeSession(),
                USER_A,
                uuid.uuid4(),
                settings,
                MockGoldAdapter(),
                MockFxAdapter(),
                now=NOW,
            )

        assert exc_info.value.status_code == 404
        assert exc_info.value.code.value == "NOT_FOUND"

    def test_other_users_holding_raises_not_found(self, repos, settings):
        other = FakeHolding(Decimal("1"), EntryUnit.GRAM, Decimal("18000"))
        other.user_id = uuid.uuid4()
        repos[0].holdings.append(other)

        with pytest.raises(AppError) as exc_info:
            portfolio_service.delete_holding(
                FakeSession(),
                USER_A,
                other.id,
                settings,
                MockGoldAdapter(),
                MockFxAdapter(),
                now=NOW,
            )

        assert exc_info.value.status_code == 404
        assert repos[0].deleted == []
        assert other in repos[0].holdings

    def test_delete_returns_remaining_holdings(self, repos, settings, monkeypatch):
        keep = FakeHolding(Decimal("2"), EntryUnit.GRAM, Decimal("18000"))
        remove = FakeHolding(Decimal("1"), EntryUnit.GRAM, Decimal("18000"))
        repos[0].holdings.extend([keep, remove])
        stub_price(monkeypatch)

        result = portfolio_service.delete_holding(
            FakeSession(), USER_A, remove.id, settings, MockGoldAdapter(), MockFxAdapter(), now=NOW
        )

        assert result.holdings_count == 1
        assert result.holdings[0].id == keep.id


class TestListHoldings:
    def test_pagination_limits_results(self, repos, settings, monkeypatch):
        for _ in range(5):
            repos[0].holdings.append(FakeHolding(Decimal("1"), EntryUnit.GRAM, Decimal("18000")))
        stub_price(monkeypatch)

        page = portfolio_service.list_holdings(
            FakeSession(),
            USER_A,
            settings,
            MockGoldAdapter(),
            MockFxAdapter(),
            limit=2,
            offset=0,
            now=NOW,
        )

        assert page.total == 5
        assert len(page.items) == 2
        assert page.limit == 2
        assert page.offset == 0

    def test_offset_past_end_returns_empty_page(self, repos, settings, monkeypatch):
        repos[0].holdings.append(FakeHolding(Decimal("1"), EntryUnit.GRAM, Decimal("18000")))
        stub_price(monkeypatch)

        page = portfolio_service.list_holdings(
            FakeSession(),
            USER_A,
            settings,
            MockGoldAdapter(),
            MockFxAdapter(),
            limit=10,
            offset=50,
            now=NOW,
        )

        assert page.total == 1
        assert page.items == []

    def test_empty_portfolio_page(self, repos, settings, monkeypatch):
        def explode(*_args, **_kwargs):
            raise AssertionError("price provider must not be called")

        monkeypatch.setattr(portfolio_service, "_current_price", explode)

        page = portfolio_service.list_holdings(
            FakeSession(), USER_A, settings, MockGoldAdapter(), MockFxAdapter(), now=NOW
        )

        assert page.total == 0
        assert page.items == []
