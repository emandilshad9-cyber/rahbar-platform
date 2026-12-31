"""Integration tests for the gold market endpoints."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.api.v1.dependencies import get_db_session, get_fx_adapter, get_gold_adapter
from app.core.enums import PriceSource
from app.core.errors import AppError, ErrorCode
from app.core.security import VerifiedToken
from app.main import create_app
from app.repositories import gold_price_history_repository
from app.services.adapters.fx_rate import MockFxAdapter
from app.services.adapters.gold_price import MockGoldAdapter
from app.services.adapters.provider_http import ProviderError

USD_PER_OZ = Decimal("2000")
USD_PKR = Decimal("280")

CURRENT_URL = "/api/v1/market/gold/current"
HISTORY_URL = "/api/v1/market/gold/history"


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


class FailingGoldAdapter:
    """Always fails, to exercise the fallback chain."""

    def fetch(self):
        raise ProviderError("metals.dev")


@pytest.fixture
def fake_verifier() -> FakeVerifier:
    return FakeVerifier(
        tokens={
            "valid-token-a": VerifiedToken(uid="uid-a", email="a@example.com", name="User A"),
        }
    )


@pytest.fixture
def market_app(settings_factory, fake_verifier, db_session):
    """App sharing the test transaction, with mock market providers."""
    settings = settings_factory(
        APP_ENV="test",
        DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
        FIREBASE_PROJECT_ID="test-project",
    )
    app = create_app(settings)
    app.state.token_verifier = fake_verifier

    def override_get_db_session():
        yield db_session

    app.dependency_overrides[get_db_session] = override_get_db_session
    app.dependency_overrides[get_gold_adapter] = lambda: MockGoldAdapter(USD_PER_OZ)
    app.dependency_overrides[get_fx_adapter] = lambda: MockFxAdapter(USD_PKR)
    return app


@pytest.fixture
def client(market_app) -> TestClient:
    return TestClient(market_app, raise_server_exceptions=False)


def auth_header(bearer: str = "valid-token-a") -> dict[str, str]:
    return {"Authorization": f"Bearer {bearer}"}


def sync(client: TestClient) -> None:
    response = client.post("/api/v1/auth/sync", headers=auth_header())
    assert response.status_code == 200


def seed(db_session, price_date: date, pkr_per_gram: str, source=PriceSource.SEED) -> None:
    gold_price_history_repository.upsert_by_date(
        db_session,
        price_date=price_date,
        pkr_per_gram=Decimal(pkr_per_gram),
        source=source,
    )


def karachi_today() -> date:
    from app.services.market_service import local_today

    return local_today()


@pytest.fixture(autouse=True)
def _clear_gold_history(db_session):
    from sqlalchemy import text

    db_session.execute(text("DELETE FROM gold_price_history"))
    db_session.flush()


class TestMarketAuthentication:
    @pytest.mark.db
    def test_current_without_token_returns_401(self, client) -> None:
        response = client.get(CURRENT_URL)

        assert response.status_code == 401
        assert response.json()["error"]["code"] == "UNAUTHENTICATED"

    @pytest.mark.db
    def test_history_without_token_returns_401(self, client) -> None:
        response = client.get(HISTORY_URL)

        assert response.status_code == 401
        assert response.json()["error"]["code"] == "UNAUTHENTICATED"

    @pytest.mark.db
    def test_invalid_token_returns_401(self, client) -> None:
        response = client.get(CURRENT_URL, headers=auth_header("nope"))

        assert response.status_code == 401

    @pytest.mark.db
    def test_valid_token_without_synced_user_returns_401(self, client) -> None:
        response = client.get(CURRENT_URL, headers=auth_header())

        assert response.status_code == 401


class TestCurrentPriceEndpoint:
    @pytest.mark.db
    def test_live_fetch_persists_and_returns_benchmarks(self, client, db_session) -> None:
        sync(client)

        response = client.get(CURRENT_URL, headers=auth_header())

        assert response.status_code == 200
        body = response.json()
        assert body["source"] == "LIVE_API"
        assert body["is_stale"] is False
        assert body["pkr_per_tola"] == "210000.00"
        assert body["usd_per_oz"] == "2000.00"
        assert body["usd_pkr"] == "280.00"

        stored = gold_price_history_repository.get_by_date(db_session, karachi_today())
        assert stored is not None
        assert stored.source is PriceSource.LIVE_API

    @pytest.mark.db
    def test_response_contains_every_contract_field(self, client) -> None:
        sync(client)

        body = client.get(CURRENT_URL, headers=auth_header()).json()

        for field in (
            "pkr_per_tola",
            "pkr_per_10g",
            "pkr_per_gram",
            "usd_per_oz",
            "usd_pkr",
            "price_date",
            "fetched_at",
            "source",
            "is_stale",
            "changes",
            "high_365d",
            "low_365d",
            "disclaimer",
        ):
            assert field in body, field

    @pytest.mark.db
    def test_money_fields_are_json_strings(self, client) -> None:
        sync(client)

        body = client.get(CURRENT_URL, headers=auth_header()).json()

        for field in ("pkr_per_tola", "pkr_per_10g", "pkr_per_gram", "usd_per_oz", "usd_pkr"):
            assert isinstance(body[field], str), field

    @pytest.mark.db
    def test_disclaimer_is_returned(self, client) -> None:
        sync(client)

        body = client.get(CURRENT_URL, headers=auth_header()).json()

        assert "indicative benchmark" in body["disclaimer"].lower()
        assert "sarafa" in body["disclaimer"].lower()

    @pytest.mark.db
    def test_second_call_is_served_from_cache(self, client) -> None:
        sync(client)
        first = client.get(CURRENT_URL, headers=auth_header()).json()

        second = client.get(CURRENT_URL, headers=auth_header()).json()

        assert first["source"] == "LIVE_API"
        assert second["source"] == "CACHE"
        assert second["is_stale"] is False
        assert second["pkr_per_gram"] == first["pkr_per_gram"]

    @pytest.mark.db
    def test_changes_include_all_windows(self, client) -> None:
        sync(client)

        body = client.get(CURRENT_URL, headers=auth_header()).json()

        assert [c["window"] for c in body["changes"]] == [
            "7D",
            "30D",
            "90D",
            "180D",
            "365D",
            "SINCE_START",
        ]

    @pytest.mark.db
    def test_analytics_use_seeded_history(self, client, db_session) -> None:
        sync(client)
        today = karachi_today()
        seed(db_session, today - timedelta(days=7), "17000")
        seed(db_session, today - timedelta(days=30), "16000")

        body = client.get(CURRENT_URL, headers=auth_header()).json()
        seven = next(c for c in body["changes"] if c["window"] == "7D")

        assert seven["available"] is True
        assert seven["from_price"] == "17000.00"
        assert seven["change_pct"] is not None
        assert body["high_365d"] is not None


class TestFallbackChainOverHttp:
    @pytest.mark.db
    def test_provider_failure_serves_stale_history_not_500(self, market_app, db_session) -> None:
        market_app.dependency_overrides[get_gold_adapter] = FailingGoldAdapter
        client = TestClient(market_app, raise_server_exceptions=False)
        sync(client)
        seed(db_session, karachi_today() - timedelta(days=4), "15500")

        response = client.get(CURRENT_URL, headers=auth_header())

        assert response.status_code == 200
        body = response.json()
        assert body["source"] == "HISTORY_FALLBACK"
        assert body["is_stale"] is True
        assert body["pkr_per_gram"] == "15500.00"
        assert body["usd_per_oz"] is None

    @pytest.mark.db
    def test_provider_failure_with_empty_database_returns_503(self, market_app) -> None:
        market_app.dependency_overrides[get_gold_adapter] = FailingGoldAdapter
        client = TestClient(market_app, raise_server_exceptions=False)
        sync(client)

        response = client.get(CURRENT_URL, headers=auth_header())

        assert response.status_code == 503
        body = response.json()
        assert body["error"]["code"] == "PRICE_UNAVAILABLE"
        assert "request_id" in body["error"]

    @pytest.mark.db
    def test_stale_today_row_is_labelled_cache(self, market_app, db_session) -> None:
        market_app.dependency_overrides[get_gold_adapter] = FailingGoldAdapter
        client = TestClient(market_app, raise_server_exceptions=False)
        sync(client)
        today = karachi_today()
        row = gold_price_history_repository.upsert_by_date(
            db_session,
            price_date=today,
            pkr_per_gram=Decimal("14000"),
            source=PriceSource.SEED,
        )
        row.created_at = datetime.now(tz=UTC) - timedelta(days=3)
        db_session.flush()

        body = client.get(CURRENT_URL, headers=auth_header()).json()

        assert body["source"] == "CACHE"
        assert body["is_stale"] is True


class TestHistoryEndpoint:
    @pytest.mark.db
    def test_default_range_is_one_month(self, client, db_session) -> None:
        sync(client)
        seed(db_session, karachi_today(), "18000")

        body = client.get(HISTORY_URL, headers=auth_header()).json()

        assert body["range"] == "1M"
        assert body["count"] == 1

    @pytest.mark.db
    @pytest.mark.parametrize("range_value", ["1M", "3M", "6M", "1Y", "ALL"])
    def test_every_valid_range_is_accepted(self, client, db_session, range_value) -> None:
        sync(client)
        seed(db_session, karachi_today(), "18000")

        response = client.get(HISTORY_URL, headers=auth_header(), params={"range": range_value})

        assert response.status_code == 200
        assert response.json()["range"] == range_value

    @pytest.mark.db
    def test_invalid_range_returns_422(self, client) -> None:
        sync(client)

        response = client.get(HISTORY_URL, headers=auth_header(), params={"range": "5Y"})

        assert response.status_code == 422
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"

    @pytest.mark.db
    def test_points_are_ascending_and_contain_contract_fields(self, client, db_session) -> None:
        sync(client)
        today = karachi_today()
        seed(db_session, today - timedelta(days=2), "17000")
        seed(db_session, today - timedelta(days=1), "17500")
        seed(db_session, today, "18000")

        body = client.get(HISTORY_URL, headers=auth_header()).json()

        assert body["count"] == 3
        dates = [p["date"] for p in body["points"]]
        assert dates == sorted(dates)
        for point in body["points"]:
            assert set(point) == {"date", "pkr_per_tola", "pkr_per_10g"}
            assert isinstance(point["pkr_per_tola"], str)

    @pytest.mark.db
    def test_range_excludes_older_rows(self, client, db_session) -> None:
        sync(client)
        today = karachi_today()
        seed(db_session, today, "18000")
        seed(db_session, today - timedelta(days=200), "12000")

        one_month = client.get(HISTORY_URL, headers=auth_header(), params={"range": "1M"}).json()
        all_rows = client.get(HISTORY_URL, headers=auth_header(), params={"range": "ALL"}).json()

        assert one_month["count"] == 1
        assert all_rows["count"] == 2

    @pytest.mark.db
    def test_empty_history_returns_empty_series(self, client) -> None:
        sync(client)

        body = client.get(HISTORY_URL, headers=auth_header()).json()

        assert body["count"] == 0
        assert body["points"] == []
        assert body["start_date"] is None

    @pytest.mark.db
    def test_tola_conversion_matches_per_gram(self, client, db_session) -> None:
        sync(client)
        seed(db_session, karachi_today(), "1000")

        point = client.get(HISTORY_URL, headers=auth_header()).json()["points"][0]

        assert point["pkr_per_tola"] == "11663.80"
        assert point["pkr_per_10g"] == "10000.00"

    @pytest.mark.db
    def test_history_includes_disclaimer(self, client, db_session) -> None:
        sync(client)
        seed(db_session, karachi_today(), "18000")

        body = client.get(HISTORY_URL, headers=auth_header()).json()

        assert "indicative benchmark" in body["disclaimer"].lower()


class TestMethodRules:
    @pytest.mark.db
    def test_post_to_current_is_not_allowed(self, client) -> None:
        sync(client)

        response = client.post(CURRENT_URL, headers=auth_header())

        assert response.status_code == 405
        assert response.json()["error"]["code"] == "METHOD_NOT_ALLOWED"

    @pytest.mark.db
    def test_post_to_history_is_not_allowed(self, client) -> None:
        sync(client)

        response = client.post(HISTORY_URL, headers=auth_header())

        assert response.status_code == 405
