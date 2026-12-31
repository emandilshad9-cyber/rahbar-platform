"""End-to-end tests for the gold history seed pipeline against PostgreSQL.

The loader's own session commits, which would pollute the shared development
database, so these tests drive the same `apply_rows` upsert logic inside the
transactional `db_session` fixture and roll everything back afterwards.
"""

from __future__ import annotations

import importlib.util
import sys
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app.api.v1.dependencies import get_db_session, get_fx_adapter, get_gold_adapter
from app.core.enums import PriceSource
from app.core.errors import AppError, ErrorCode
from app.core.security import VerifiedToken
from app.main import create_app
from app.repositories import gold_price_history_repository
from app.schemas.market import HistoryRange
from app.services import market_service
from app.services.adapters.fx_rate import MockFxAdapter
from app.services.adapters.gold_price import MockGoldAdapter

REPO_ROOT = Path(__file__).resolve().parents[3]
SEED_SCRIPT = REPO_ROOT / "data-pipeline" / "seed_gold_history.py"

CURRENT_URL = "/api/v1/market/gold/current"
HISTORY_URL = "/api/v1/market/gold/history"

FIXED_WINDOWS = ("7D", "30D", "90D", "180D", "365D")
ALL_WINDOWS = (*FIXED_WINDOWS, "SINCE_START")


def load_seed_module():
    """Import the loader by path, registering it for dataclass resolution."""
    spec = importlib.util.spec_from_file_location("seed_gold_history", SEED_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


seed = load_seed_module()


@dataclass
class FakeVerifier:
    """Fake token verifier for testing."""

    tokens: dict[str, VerifiedToken]

    def verify(self, token: str) -> VerifiedToken:
        """Verify a token against the configured tokens."""
        if token in self.tokens:
            return self.tokens[token]
        raise AppError(
            code=ErrorCode.UNAUTHENTICATED,
            status_code=401,
            headers={"WWW-Authenticate": "Bearer"},
        )


@pytest.fixture
def seed_rows():
    """Parse the committed dataset once per test."""
    return seed.load_rows(seed.DEFAULT_CSV)


def apply(session, rows):
    """Run the loader's upsert phase inside the test transaction."""
    return seed.apply_rows(session, gold_price_history_repository, PriceSource, rows)


def karachi_today() -> date:
    """Today's civil date in Asia/Karachi, the user-facing trading day."""
    return datetime.now(tz=ZoneInfo("Asia/Karachi")).date()


def anchored_to_today(rows):
    """Return the committed seed rows plus one row dated today in Asia/Karachi.

    The committed CSV ends on a fixed date, so asserting a cache hit for
    "today" would start failing the day after that date. This anchors the
    dataset to the current trading day in memory only: the committed
    gold_history_seed.csv and its SHA-256 manifest are never touched. Prices
    are copied from the final committed row, so they stay inside the loader's
    validated bounds.
    """
    today = karachi_today()
    if any(row.price_date == today for row in rows):
        return list(rows)
    return [*rows, replace(rows[-1], price_date=today)]


def row_count(session) -> int:
    today = market_service.local_today()
    return len(gold_price_history_repository.list_until(session, today + timedelta(days=400)))


@pytest.fixture
def market_app(settings_factory, db_session):
    """App sharing the test transaction, with deterministic providers."""
    settings = settings_factory(
        APP_ENV="test",
        DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
        FIREBASE_PROJECT_ID="test-project",
    )
    app = create_app(settings)
    app.state.token_verifier = FakeVerifier(
        tokens={"token-a": VerifiedToken(uid="uid-a", email="a@example.com", name="A")}
    )

    def override_get_db_session():
        yield db_session

    app.dependency_overrides[get_db_session] = override_get_db_session
    app.dependency_overrides[get_gold_adapter] = lambda: MockGoldAdapter(Decimal("3653.2350"))
    app.dependency_overrides[get_fx_adapter] = lambda: MockFxAdapter(Decimal("276.4888"))
    return app


@pytest.fixture
def client(market_app) -> TestClient:
    return TestClient(market_app, raise_server_exceptions=False)


def auth_header() -> dict[str, str]:
    return {"Authorization": "Bearer token-a"}


def sync(client: TestClient) -> None:
    assert client.post("/api/v1/auth/sync", headers=auth_header()).status_code == 200


@pytest.fixture(autouse=True)
def _clear_gold_history(db_session, request):
    from sqlalchemy import text

    if "test_rollback" not in request.node.name:
        db_session.execute(text("DELETE FROM gold_price_history"))
        db_session.flush()


class TestAtomicLoad:
    @pytest.mark.db
    def test_first_load_inserts_every_row(self, db_session, seed_rows) -> None:
        inserted, updated, skipped = apply(db_session, seed_rows)

        assert inserted == len(seed_rows)
        assert updated == 0
        assert skipped == 0
        assert row_count(db_session) == len(seed_rows)

    @pytest.mark.db
    def test_second_load_is_idempotent(self, db_session, seed_rows) -> None:
        apply(db_session, seed_rows)

        inserted, updated, skipped = apply(db_session, seed_rows)

        assert inserted == 0
        assert updated == len(seed_rows)
        assert skipped == 0
        assert row_count(db_session) == len(seed_rows)

    @pytest.mark.db
    def test_third_load_still_holds_the_same_row_count(self, db_session, seed_rows) -> None:
        for _ in range(3):
            apply(db_session, seed_rows)

        assert row_count(db_session) == len(seed_rows)

    @pytest.mark.db
    def test_stored_values_match_the_file(self, db_session, seed_rows) -> None:
        apply(db_session, seed_rows)
        last = seed_rows[-1]

        stored = gold_price_history_repository.get_by_date(db_session, last.price_date)

        assert stored is not None
        assert stored.pkr_per_gram == last.pkr_per_gram
        assert stored.usd_per_oz == last.usd_per_oz
        assert stored.usd_pkr == last.usd_pkr
        assert stored.source is PriceSource.SEED

    @pytest.mark.db
    def test_rollback_undoes_applied_rows(self, db_session, seed_rows) -> None:
        initial_count = row_count(db_session)
        inserted, _, _ = apply(db_session, seed_rows[:50])
        assert row_count(db_session) == initial_count + inserted

        db_session.rollback()

        assert row_count(db_session) == initial_count

    @pytest.mark.db
    def test_corrupt_file_is_rejected_before_any_write(self, db_session, tmp_path) -> None:
        bad = tmp_path / "bad.csv"
        bad.write_text(
            "price_date,usd_per_oz,usd_pkr,pkr_per_gram\n2026-01-01,3000,280,-1\n",
            encoding="utf-8",
        )

        initial_count = row_count(db_session)
        with pytest.raises(seed.ValidationError):
            seed.load_rows(bad)

        assert row_count(db_session) == initial_count


class TestLiveRowPreservation:
    @pytest.mark.db
    def test_live_row_is_never_overwritten(self, db_session, seed_rows) -> None:
        target = seed_rows[-1]
        gold_price_history_repository.upsert_by_date(
            db_session,
            price_date=target.price_date,
            pkr_per_gram=Decimal("99999.0000"),
            source=PriceSource.LIVE_API,
            usd_per_oz=Decimal("4000.0000"),
            usd_pkr=Decimal("300.0000"),
        )
        db_session.flush()

        inserted, updated, skipped = apply(db_session, seed_rows)

        assert skipped == 1
        assert inserted == len(seed_rows) - 1
        assert updated == 0

        preserved = gold_price_history_repository.get_by_date(db_session, target.price_date)
        assert preserved.source is PriceSource.LIVE_API
        assert preserved.pkr_per_gram == Decimal("99999.0000")

    @pytest.mark.db
    def test_manual_rows_are_also_preserved(self, db_session, seed_rows) -> None:
        target = seed_rows[10]
        gold_price_history_repository.upsert_by_date(
            db_session,
            price_date=target.price_date,
            pkr_per_gram=Decimal("12345.0000"),
            source=PriceSource.MANUAL,
        )
        db_session.flush()

        _, _, skipped = apply(db_session, seed_rows)

        assert skipped == 1
        kept = gold_price_history_repository.get_by_date(db_session, target.price_date)
        assert kept.source is PriceSource.MANUAL
        assert kept.pkr_per_gram == Decimal("12345.0000")

    @pytest.mark.db
    def test_seed_rows_are_refreshed_in_place(self, db_session, seed_rows) -> None:
        target = seed_rows[5]
        gold_price_history_repository.upsert_by_date(
            db_session,
            price_date=target.price_date,
            pkr_per_gram=Decimal("1500.0000"),
            source=PriceSource.SEED,
        )
        db_session.flush()

        _, updated, skipped = apply(db_session, seed_rows)

        assert skipped == 0
        assert updated == 1
        refreshed = gold_price_history_repository.get_by_date(db_session, target.price_date)
        assert refreshed.pkr_per_gram == target.pkr_per_gram


class TestChangeWindowsAreComputable:
    """After seeding, no window reports HISTORY_TOO_SHORT."""

    @pytest.mark.db
    def test_service_computes_every_window(self, db_session, seed_rows, settings_factory) -> None:
        apply(db_session, seed_rows)
        settings = settings_factory(
            DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
            FIREBASE_PROJECT_ID="test-project",
        )

        response = market_service.get_current_gold_price(
            db_session,
            settings,
            MockGoldAdapter(Decimal("3653.2350")),
            MockFxAdapter(Decimal("276.4888")),
        )

        assert [change.window for change in response.changes] == list(ALL_WINDOWS)
        for change in response.changes:
            assert change.available is True, change.window
            assert change.reason is None
            assert change.change_pct is not None

    @pytest.mark.db
    def test_high_and_low_are_populated(self, db_session, seed_rows, settings_factory) -> None:
        apply(db_session, seed_rows)
        settings = settings_factory(
            DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
            FIREBASE_PROJECT_ID="test-project",
        )

        response = market_service.get_current_gold_price(
            db_session,
            settings,
            MockGoldAdapter(Decimal("3653.2350")),
            MockFxAdapter(Decimal("276.4888")),
        )

        assert response.high_365d is not None
        assert response.low_365d is not None
        assert response.high_365d >= response.low_365d

    @pytest.mark.db
    def test_endpoint_reports_no_history_too_short(self, client, db_session, seed_rows) -> None:
        apply(db_session, seed_rows)
        sync(client)

        body = client.get(CURRENT_URL, headers=auth_header()).json()

        reasons = [change["reason"] for change in body["changes"]]
        assert reasons == [None] * len(ALL_WINDOWS)
        assert "HISTORY_TOO_SHORT" not in str(body)

    @pytest.mark.db
    def test_endpoint_returns_real_percentages(self, client, db_session, seed_rows) -> None:
        apply(db_session, seed_rows)
        sync(client)

        body = client.get(CURRENT_URL, headers=auth_header()).json()

        for change in body["changes"]:
            assert change["available"] is True, change["window"]
            assert isinstance(change["change_pct"], str)
            assert change["from_price"] is not None
            assert change["to_price"] is not None
            Decimal(change["change_pct"])

    @pytest.mark.db
    def test_endpoint_high_low_are_strings(self, client, db_session, seed_rows) -> None:
        apply(db_session, seed_rows)
        sync(client)

        body = client.get(CURRENT_URL, headers=auth_header()).json()

        assert isinstance(body["high_365d"], str)
        assert isinstance(body["low_365d"], str)
        assert Decimal(body["high_365d"]) >= Decimal(body["low_365d"])

    @pytest.mark.db
    def test_window_from_dates_match_the_lookback(self, db_session, seed_rows) -> None:
        apply(db_session, seed_rows)
        today = max(row.price_date for row in seed_rows)
        points = [
            market_service.gold_math.PricePoint(
                price_date=row.price_date, pkr_per_gram=row.pkr_per_gram
            )
            for row in seed_rows
        ]

        for window, days in (
            (market_service.gold_math.ChangeWindow.D7, 7),
            (market_service.gold_math.ChangeWindow.D365, 365),
        ):
            result = market_service.gold_math.compute_change(points, today, window)
            assert result.available is True
            assert result.from_date == today - timedelta(days=days)


class TestHistoryEndpointCoverage:
    """History endpoint tests anchored to seed dataset's last_date (2026-12-30).

    The committed seed CSV ends on 2026-12-30. These tests anchor market_service.local_today()
    to that date so 1M, 3M, 6M, and 1Y ranges don't rot as calendar days pass.
    """

    @pytest.fixture(autouse=True)
    def anchor_to_seed_last_date(self, monkeypatch):
        """Anchor market_service.local_today() to the seed dataset's last date."""
        # Seed dataset ends on 2026-12-30
        seed_last_date = date(2026, 12, 30)

        def mock_local_today(now=None):
            if now is None:
                return seed_last_date
            # If now is provided, still use real logic (for other tests)
            moment = now
            if moment.tzinfo is None:
                from datetime import UTC

                moment = moment.replace(tzinfo=UTC)
            return moment.astimezone(ZoneInfo("Asia/Karachi")).date()

        monkeypatch.setattr(market_service, "local_today", mock_local_today)

    @pytest.mark.db
    def test_one_year_range_returns_a_full_year(self, client, db_session, seed_rows) -> None:
        apply(db_session, seed_rows)
        sync(client)

        body = client.get(HISTORY_URL, headers=auth_header(), params={"range": "1Y"}).json()

        assert body["range"] == "1Y"
        assert body["count"] >= 365
        assert (
            datetime.fromisoformat(body["end_date"]).date()
            - datetime.fromisoformat(body["start_date"]).date()
        ).days >= 364

    @pytest.mark.db
    @pytest.mark.parametrize(
        ("range_value", "minimum"),
        [("1M", 28), ("3M", 89), ("6M", 179), ("1Y", 365), ("ALL", 400)],
    )
    def test_each_range_has_expected_coverage(
        self, client, db_session, seed_rows, range_value, minimum
    ) -> None:
        apply(db_session, seed_rows)
        sync(client)

        body = client.get(HISTORY_URL, headers=auth_header(), params={"range": range_value}).json()

        assert body["count"] >= minimum

    @pytest.mark.db
    def test_history_points_are_ascending_and_priced(self, client, db_session, seed_rows) -> None:
        apply(db_session, seed_rows)
        sync(client)

        body = client.get(HISTORY_URL, headers=auth_header(), params={"range": "1Y"}).json()
        dates = [point["date"] for point in body["points"]]

        assert dates == sorted(dates)
        for point in body["points"]:
            assert Decimal(point["pkr_per_tola"]) > 0
            assert Decimal(point["pkr_per_10g"]) > 0

    @pytest.mark.db
    def test_all_range_matches_the_seed_size(self, client, db_session, seed_rows) -> None:
        apply(db_session, seed_rows)
        sync(client)

        body = client.get(HISTORY_URL, headers=auth_header(), params={"range": "ALL"}).json()

        assert body["count"] == len(seed_rows)

    @pytest.mark.db
    def test_service_history_matches_endpoint(self, db_session, seed_rows) -> None:
        apply(db_session, seed_rows)

        result = market_service.get_gold_history(db_session, HistoryRange.ONE_YEAR)

        assert result.count >= 365
        assert result.start_date is not None
        assert result.end_date is not None


class TestSeededPriceServesCurrentEndpoint:
    @pytest.mark.db
    def test_fresh_seed_row_serves_from_cache(self, client, db_session, seed_rows) -> None:
        apply(db_session, anchored_to_today(seed_rows))
        sync(client)

        body = client.get(CURRENT_URL, headers=auth_header()).json()

        assert body["price_date"] == karachi_today().isoformat()
        assert body["source"] == "CACHE"
        assert body["is_stale"] is False
        assert Decimal(body["pkr_per_gram"]) > 0

    @pytest.mark.db
    def test_seeded_price_converts_to_tola_and_ten_grams(
        self, client, db_session, seed_rows
    ) -> None:
        apply(db_session, seed_rows)
        sync(client)

        body = client.get(CURRENT_URL, headers=auth_header()).json()
        per_gram = Decimal(body["pkr_per_gram"])

        assert Decimal(body["pkr_per_tola"]) > per_gram
        assert Decimal(body["pkr_per_10g"]) > per_gram

    @pytest.mark.db
    def test_no_price_unavailable_after_seeding(self, client, db_session, seed_rows) -> None:
        apply(db_session, seed_rows)
        sync(client)

        response = client.get(CURRENT_URL, headers=auth_header())

        assert response.status_code == 200
        assert "PRICE_UNAVAILABLE" not in response.text
