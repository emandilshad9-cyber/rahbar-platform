"""Unit tests for the gold market service: TTL cache, fallback chain and analytics."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest

from app.core.enums import PriceSource
from app.core.errors import AppError
from app.schemas.market import HistoryRange, PriceOrigin
from app.services import gold_math, market_service
from app.services.adapters.fx_rate import MockFxAdapter
from app.services.adapters.gold_price import MockGoldAdapter
from app.services.adapters.provider_http import ProviderError

NOW = datetime(2026, 11, 30, 6, 0, tzinfo=UTC)
TODAY = date(2026, 11, 30)
USD_PER_OZ = Decimal("3653.235")
USD_PKR = Decimal("276.488833")


class FakeRow:
    """Stand-in for a GoldPriceHistory row."""

    def __init__(
        self,
        price_date: date,
        pkr_per_gram: Decimal,
        created_at: datetime,
        usd_per_oz: Decimal | None = None,
        usd_pkr: Decimal | None = None,
        source: PriceSource = PriceSource.LIVE_API,
    ) -> None:
        self.price_date = price_date
        self.pkr_per_gram = pkr_per_gram
        self.created_at = created_at
        self.usd_per_oz = usd_per_oz
        self.usd_pkr = usd_pkr
        self.source = source


class FakeRepo:
    """In-memory replacement for the gold price history repository."""

    def __init__(self, rows: list[FakeRow] | None = None) -> None:
        self.rows = sorted(rows or [], key=lambda r: r.price_date)
        self.upserts: list[FakeRow] = []

    def get_by_date(self, _session, price_date):
        return next((r for r in self.rows if r.price_date == price_date), None)

    def get_latest(self, _session):
        return self.rows[-1] if self.rows else None

    def list_until(self, _session, end_date):
        return [r for r in self.rows if r.price_date <= end_date]

    def list_between(self, _session, start_date, end_date):
        return [r for r in self.rows if start_date <= r.price_date <= end_date]

    def upsert_by_date(
        self, _session, price_date, pkr_per_gram, source, usd_per_oz=None, usd_pkr=None
    ):
        row = FakeRow(price_date, pkr_per_gram, NOW, usd_per_oz, usd_pkr, source)
        self.rows = sorted(
            [r for r in self.rows if r.price_date != price_date] + [row],
            key=lambda r: r.price_date,
        )
        self.upserts.append(row)
        return row


class FakeSession:
    """Records commit and flush calls."""

    def __init__(self) -> None:
        self.commits = 0
        self.flushes = 0

    def commit(self) -> None:
        self.commits += 1

    def flush(self) -> None:
        self.flushes += 1


class FailingGoldAdapter:
    def fetch(self):
        raise ProviderError("metals.dev")


class FailingFxAdapter:
    def fetch(self):
        raise ProviderError("open.er-api.com")


@pytest.fixture
def settings(settings_factory):
    return settings_factory(
        DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
        FIREBASE_PROJECT_ID="test-project",
        GOLD_PRICE_TTL_SECONDS=28800,
    )


@pytest.fixture
def repo(monkeypatch):
    fake = FakeRepo()
    monkeypatch.setattr(market_service, "gold_price_history_repository", fake)
    return fake


def call_current(settings, gold=None, fx=None, session=None):
    return market_service.get_current_gold_price(
        session or FakeSession(),
        settings,
        gold or MockGoldAdapter(USD_PER_OZ),
        fx or MockFxAdapter(USD_PKR),
        now=NOW,
    )


class TestLocalToday:
    def test_utc_morning_is_same_day_in_karachi(self):
        assert market_service.local_today(datetime(2026, 11, 30, 6, 0, tzinfo=UTC)) == TODAY

    def test_utc_late_evening_rolls_to_next_karachi_day(self):
        assert market_service.local_today(datetime(2026, 11, 30, 20, 0, tzinfo=UTC)) == date(
            2026, 12, 1
        )

    def test_naive_datetime_is_treated_as_utc(self):
        assert market_service.local_today(datetime(2026, 11, 30, 6, 0)) == TODAY


class TestLivePath:
    def test_live_fetch_computes_and_persists(self, settings, repo):
        session = FakeSession()
        response = call_current(settings, session=session)

        assert response.source is PriceOrigin.LIVE_API
        assert response.is_stale is False
        assert response.price_date == TODAY
        assert len(repo.upserts) == 1
        assert repo.upserts[0].source is PriceSource.LIVE_API
        assert session.commits == 1

    def test_live_values_match_gold_math(self, settings, repo):
        response = call_current(settings)

        assert response.pkr_per_gram == gold_math.pkr_per_gram(USD_PER_OZ, USD_PKR)
        assert response.pkr_per_tola == gold_math.pkr_per_tola(USD_PER_OZ, USD_PKR)
        assert response.pkr_per_10g == gold_math.pkr_per_10g(USD_PER_OZ, USD_PKR)
        assert response.usd_per_oz == USD_PER_OZ
        assert response.usd_pkr == USD_PKR

    def test_persisted_price_is_per_gram(self, settings, repo):
        call_current(settings)

        assert repo.upserts[0].pkr_per_gram == gold_math.pkr_per_gram(USD_PER_OZ, USD_PKR)
        assert repo.upserts[0].usd_per_oz == USD_PER_OZ
        assert repo.upserts[0].usd_pkr == USD_PKR

    def test_golden_value_for_known_inputs(self, settings, repo):
        response = market_service.get_current_gold_price(
            FakeSession(),
            settings,
            MockGoldAdapter(Decimal("2000")),
            MockFxAdapter(Decimal("280")),
            now=NOW,
        )

        assert response.pkr_per_tola == Decimal("210000")
        assert response.model_dump(mode="json")["pkr_per_tola"] == "210000.00"

    def test_all_money_fields_are_strings_in_json(self, settings, repo):
        dumped = call_current(settings).model_dump(mode="json")

        for field in ("pkr_per_tola", "pkr_per_10g", "pkr_per_gram", "usd_per_oz", "usd_pkr"):
            assert isinstance(dumped[field], str), field

    def test_disclaimer_is_present(self, settings, repo):
        response = call_current(settings)

        assert "indicative benchmark" in response.disclaimer.lower()
        assert "not licensed investment advice" in response.disclaimer.lower()
        assert "no forecasts" in response.disclaimer.lower()


class TestTtlCache:
    def test_fresh_row_is_served_from_cache_without_calling_providers(self, settings, monkeypatch):
        fresh = FakeRow(TODAY, Decimal("18000"), NOW - timedelta(seconds=10))
        monkeypatch.setattr(market_service, "gold_price_history_repository", FakeRepo([fresh]))

        response = call_current(settings, gold=FailingGoldAdapter(), fx=FailingFxAdapter())

        assert response.source is PriceOrigin.CACHE
        assert response.is_stale is False
        assert response.pkr_per_gram == Decimal("18000")

    def test_row_at_exact_ttl_boundary_is_still_fresh(self, settings, monkeypatch):
        boundary = FakeRow(TODAY, Decimal("18000"), NOW - timedelta(seconds=28800))
        monkeypatch.setattr(market_service, "gold_price_history_repository", FakeRepo([boundary]))

        response = call_current(settings, gold=FailingGoldAdapter(), fx=FailingFxAdapter())

        assert response.source is PriceOrigin.CACHE
        assert response.is_stale is False

    def test_expired_row_triggers_a_live_fetch(self, settings, monkeypatch):
        expired = FakeRow(TODAY, Decimal("18000"), NOW - timedelta(seconds=28801))
        repo = FakeRepo([expired])
        monkeypatch.setattr(market_service, "gold_price_history_repository", repo)

        response = call_current(settings)

        assert response.source is PriceOrigin.LIVE_API
        assert len(repo.upserts) == 1

    def test_shorter_ttl_is_honoured(self, settings_factory, monkeypatch):
        settings = settings_factory(
            DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
            FIREBASE_PROJECT_ID="test-project",
            GOLD_PRICE_TTL_SECONDS=60,
        )
        row = FakeRow(TODAY, Decimal("18000"), NOW - timedelta(seconds=61))
        monkeypatch.setattr(market_service, "gold_price_history_repository", FakeRepo([row]))

        assert call_current(settings).source is PriceOrigin.LIVE_API

    def test_yesterday_row_is_not_a_cache_hit(self, settings, monkeypatch):
        yesterday = FakeRow(TODAY - timedelta(days=1), Decimal("18000"), NOW)
        monkeypatch.setattr(market_service, "gold_price_history_repository", FakeRepo([yesterday]))

        assert call_current(settings).source is PriceOrigin.LIVE_API

    def test_naive_created_at_is_treated_as_utc(self, settings, monkeypatch):
        row = FakeRow(TODAY, Decimal("18000"), datetime(2026, 11, 30, 5, 59))
        monkeypatch.setattr(market_service, "gold_price_history_repository", FakeRepo([row]))

        assert call_current(settings, gold=FailingGoldAdapter()).source is PriceOrigin.CACHE


class TestFallbackChain:
    def test_gold_provider_failure_serves_stale_today_row(self, settings, monkeypatch):
        stale = FakeRow(TODAY, Decimal("17000"), NOW - timedelta(days=2))
        monkeypatch.setattr(market_service, "gold_price_history_repository", FakeRepo([stale]))

        response = call_current(settings, gold=FailingGoldAdapter())

        assert response.source is PriceOrigin.CACHE
        assert response.is_stale is True
        assert response.pkr_per_gram == Decimal("17000")

    def test_fx_provider_failure_serves_history_fallback(self, settings, monkeypatch):
        old = FakeRow(TODAY - timedelta(days=5), Decimal("16000"), NOW - timedelta(days=5))
        monkeypatch.setattr(market_service, "gold_price_history_repository", FakeRepo([old]))

        response = call_current(settings, fx=FailingFxAdapter())

        assert response.source is PriceOrigin.HISTORY_FALLBACK
        assert response.is_stale is True
        assert response.price_date == TODAY - timedelta(days=5)

    def test_fallback_does_not_persist_anything(self, settings, monkeypatch):
        old = FakeRow(TODAY - timedelta(days=5), Decimal("16000"), NOW)
        repo = FakeRepo([old])
        monkeypatch.setattr(market_service, "gold_price_history_repository", repo)
        session = FakeSession()

        call_current(settings, gold=FailingGoldAdapter(), session=session)

        assert repo.upserts == []
        assert session.commits == 0

    def test_seed_row_fallback_has_no_usd_fields(self, settings, monkeypatch):
        seed = FakeRow(
            TODAY - timedelta(days=3),
            Decimal("15000"),
            NOW,
            source=PriceSource.SEED,
        )
        monkeypatch.setattr(market_service, "gold_price_history_repository", FakeRepo([seed]))

        response = call_current(settings, gold=FailingGoldAdapter())

        assert response.usd_per_oz is None
        assert response.usd_pkr is None
        assert response.pkr_per_tola == Decimal("15000") * gold_math.TOLA_GRAMS
        dumped = response.model_dump(mode="json")
        assert dumped["usd_per_oz"] is None

    def test_empty_database_raises_price_unavailable(self, settings, repo):
        with pytest.raises(AppError) as exc_info:
            call_current(settings, gold=FailingGoldAdapter())

        assert exc_info.value.code.value == "PRICE_UNAVAILABLE"
        assert exc_info.value.status_code == 503

    def test_provider_failure_never_raises_internal_error(self, settings, monkeypatch):
        row = FakeRow(TODAY - timedelta(days=1), Decimal("16000"), NOW)
        monkeypatch.setattr(market_service, "gold_price_history_repository", FakeRepo([row]))

        response = call_current(settings, gold=FailingGoldAdapter(), fx=FailingFxAdapter())

        assert response.source is PriceOrigin.HISTORY_FALLBACK


class TestCurrentAnalytics:
    def build_history(self, monkeypatch, days: int):
        rows = [
            FakeRow(TODAY - timedelta(days=days - i), Decimal(1000 + i), NOW)
            for i in range(days + 1)
        ]
        repo = FakeRepo(rows)
        monkeypatch.setattr(market_service, "gold_price_history_repository", repo)
        return repo

    def test_changes_cover_every_window(self, settings, monkeypatch):
        self.build_history(monkeypatch, 400)
        response = call_current(settings, gold=FailingGoldAdapter())

        assert [c.window for c in response.changes] == [
            "7D",
            "30D",
            "90D",
            "180D",
            "365D",
            "SINCE_START",
        ]

    def test_seven_day_change_is_computed(self, settings, monkeypatch):
        self.build_history(monkeypatch, 400)
        response = call_current(settings, gold=FailingGoldAdapter())
        seven = next(c for c in response.changes if c.window == "7D")

        assert seven.available is True
        assert seven.from_date == TODAY - timedelta(days=7)
        assert seven.reason is None

    def test_short_history_marks_windows_unavailable(self, settings, monkeypatch):
        self.build_history(monkeypatch, 3)
        response = call_current(settings, gold=FailingGoldAdapter())
        seven = next(c for c in response.changes if c.window == "7D")

        assert seven.available is False
        assert seven.reason == "HISTORY_TOO_SHORT"
        assert seven.change_pct is None

    def test_high_and_low_come_from_365_day_window(self, settings, monkeypatch):
        self.build_history(monkeypatch, 400)
        response = call_current(settings, gold=FailingGoldAdapter())

        assert response.high_365d == Decimal("1400")
        assert response.low_365d == Decimal("1035")

    def test_empty_analytics_when_single_row(self, settings, monkeypatch):
        monkeypatch.setattr(
            market_service,
            "gold_price_history_repository",
            FakeRepo([FakeRow(TODAY, Decimal("18000"), NOW)]),
        )
        response = call_current(settings, gold=FailingGoldAdapter())

        assert response.high_365d == Decimal("18000")
        assert all(c.available is False for c in response.changes)

    def test_change_percentages_are_strings_in_json(self, settings, monkeypatch):
        self.build_history(monkeypatch, 400)
        dumped = call_current(settings, gold=FailingGoldAdapter()).model_dump(mode="json")
        seven = next(c for c in dumped["changes"] if c["window"] == "7D")

        assert isinstance(seven["change_pct"], str)
        assert isinstance(dumped["high_365d"], str)


class TestHistoryEndpointLogic:
    def seed(self, monkeypatch, days: int):
        rows = [
            FakeRow(TODAY - timedelta(days=days - i), Decimal(1000 + i), NOW)
            for i in range(days + 1)
        ]
        monkeypatch.setattr(market_service, "gold_price_history_repository", FakeRepo(rows))

    @pytest.mark.parametrize(
        ("history_range", "expected"),
        [
            (HistoryRange.ONE_MONTH, 31),
            (HistoryRange.THREE_MONTHS, 91),
            (HistoryRange.SIX_MONTHS, 181),
            (HistoryRange.ONE_YEAR, 366),
            (HistoryRange.ALL, 401),
        ],
    )
    def test_range_window_sizes(self, monkeypatch, history_range, expected):
        self.seed(monkeypatch, 400)
        response = market_service.get_gold_history(FakeSession(), history_range, now=NOW)

        assert response.count == expected
        assert len(response.points) == expected

    def test_points_are_ascending_by_date(self, monkeypatch):
        self.seed(monkeypatch, 40)
        response = market_service.get_gold_history(
            FakeSession(), HistoryRange.ONE_MONTH, now=NOW
        )
        dates = [p.date for p in response.points]

        assert dates == sorted(dates)
        assert response.start_date == dates[0]
        assert response.end_date == dates[-1]

    def test_tola_and_10g_derive_from_per_gram(self, monkeypatch):
        self.seed(monkeypatch, 1)
        response = market_service.get_gold_history(FakeSession(), HistoryRange.ALL, now=NOW)
        point = response.points[-1]

        assert point.pkr_per_tola == point_per_gram(response) * gold_math.TOLA_GRAMS
        assert point.pkr_per_10g == point_per_gram(response) * gold_math.TEN_GRAMS

    def test_empty_history_returns_no_points(self, monkeypatch):
        monkeypatch.setattr(market_service, "gold_price_history_repository", FakeRepo([]))
        response = market_service.get_gold_history(FakeSession(), HistoryRange.ALL, now=NOW)

        assert response.count == 0
        assert response.points == []
        assert response.start_date is None
        assert response.end_date is None

    def test_money_is_serialized_as_strings(self, monkeypatch):
        self.seed(monkeypatch, 2)
        dumped = market_service.get_gold_history(
            FakeSession(), HistoryRange.ALL, now=NOW
        ).model_dump(mode="json")

        assert isinstance(dumped["points"][0]["pkr_per_tola"], str)
        assert isinstance(dumped["points"][0]["pkr_per_10g"], str)
        assert dumped["range"] == "ALL"

    def test_disclaimer_present_on_history(self, monkeypatch):
        self.seed(monkeypatch, 2)
        response = market_service.get_gold_history(FakeSession(), HistoryRange.ALL, now=NOW)

        assert "indicative benchmark" in response.disclaimer.lower()


def point_per_gram(response) -> Decimal:
    """Recover the per-gram price from a response point for assertion purposes."""
    return response.points[-1].pkr_per_tola / gold_math.TOLA_GRAMS
