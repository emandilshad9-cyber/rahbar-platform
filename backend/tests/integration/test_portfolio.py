"""Integration tests for the portfolio endpoints."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.api.v1.dependencies import get_db_session, get_fx_adapter, get_gold_adapter
from app.core.errors import AppError, ErrorCode
from app.core.security import VerifiedToken
from app.main import create_app
from app.services.adapters.fx_rate import MockFxAdapter
from app.services.adapters.gold_price import MockGoldAdapter
from app.services.adapters.provider_http import ProviderError
from app.services.market_service import local_today

USD_PER_OZ = Decimal("2000")
USD_PKR = Decimal("280")

PORTFOLIO_URL = "/api/v1/portfolio"
HOLDINGS_URL = "/api/v1/portfolio/holdings"
SUMMARY_URL = "/api/v1/portfolio/summary"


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
    """Always fails, so the price fallback chain is exercised."""

    def fetch(self):
        raise ProviderError("metals.dev")


@pytest.fixture
def fake_verifier() -> FakeVerifier:
    return FakeVerifier(
        tokens={
            "valid-token-a": VerifiedToken(uid="uid-a", email="a@example.com", name="User A"),
            "valid-token-b": VerifiedToken(uid="uid-b", email="b@example.com", name="User B"),
        }
    )


@pytest.fixture
def portfolio_app(settings_factory, fake_verifier, db_session):
    """App sharing the test transaction, with deterministic market providers."""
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
def client(portfolio_app) -> TestClient:
    return TestClient(portfolio_app, raise_server_exceptions=False)


def auth_header(bearer: str = "valid-token-a") -> dict[str, str]:
    return {"Authorization": f"Bearer {bearer}"}


def sync(client: TestClient, bearer: str = "valid-token-a") -> str:
    response = client.post("/api/v1/auth/sync", headers=auth_header(bearer))
    assert response.status_code == 200
    return response.json()["user_id"]


def payload(**overrides) -> dict:
    body = {
        "quantity": "2",
        "unit": "TOLA",
        "buy_price_pkr": "400000",
        "purchase_date": str(local_today()),
    }
    body.update(overrides)
    return body


def add(client: TestClient, bearer: str = "valid-token-a", **overrides) -> dict:
    response = client.post(HOLDINGS_URL, headers=auth_header(bearer), json=payload(**overrides))
    assert response.status_code == 201, response.text
    return response.json()


class TestPortfolioAuthentication:
    @pytest.mark.db
    def test_get_portfolio_without_token_returns_401(self, client) -> None:
        response = client.get(PORTFOLIO_URL)

        assert response.status_code == 401
        assert response.json()["error"]["code"] == "UNAUTHENTICATED"

    @pytest.mark.db
    def test_post_holding_without_token_returns_401(self, client) -> None:
        response = client.post(HOLDINGS_URL, json=payload())

        assert response.status_code == 401

    @pytest.mark.db
    def test_delete_without_token_returns_401(self, client) -> None:
        response = client.delete(f"{HOLDINGS_URL}/{uuid.uuid4()}")

        assert response.status_code == 401

    @pytest.mark.db
    def test_list_holdings_without_token_returns_401(self, client) -> None:
        assert client.get(HOLDINGS_URL).status_code == 401

    @pytest.mark.db
    def test_invalid_token_returns_401(self, client) -> None:
        response = client.get(PORTFOLIO_URL, headers=auth_header("bogus"))

        assert response.status_code == 401

    @pytest.mark.db
    def test_valid_token_without_synced_user_returns_401(self, client) -> None:
        response = client.get(PORTFOLIO_URL, headers=auth_header())

        assert response.status_code == 401


class TestCreateHolding:
    @pytest.mark.db
    def test_create_returns_201_with_canonical_values(self, client) -> None:
        sync(client)

        body = add(client)

        assert body["holding"]["entered_quantity"] == "2.00"
        assert body["holding"]["entered_unit"] == "TOLA"
        assert body["holding"]["quantity_grams"] == "23.33"
        assert body["holding"]["quantity_tola"] == "2.00"
        assert body["holding"]["total_invested"] == "800000.00"
        assert body["warnings"] == []

    @pytest.mark.db
    def test_created_holding_appears_in_summary(self, client) -> None:
        sync(client)
        add(client)

        body = client.get(PORTFOLIO_URL, headers=auth_header()).json()

        assert body["holdings_count"] == 1
        assert body["total_invested"] == "800000.00"

    @pytest.mark.db
    @pytest.mark.parametrize(
        ("unit", "quantity", "expected_grams"),
        [("TOLA", "1", "11.66"), ("GRAM", "25", "25.00"), ("TEN_GRAM", "3", "30.00")],
    )
    def test_each_unit_is_converted(self, client, unit, quantity, expected_grams) -> None:
        sync(client)

        body = add(client, unit=unit, quantity=quantity)

        assert body["holding"]["quantity_grams"] == expected_grams

    @pytest.mark.db
    def test_money_fields_are_strings(self, client) -> None:
        sync(client)

        holding = add(client)["holding"]

        for field in (
            "entered_quantity",
            "entered_price_pkr",
            "quantity_grams",
            "quantity_tola",
            "buy_price_per_gram",
            "total_invested",
        ):
            assert isinstance(holding[field], str), field

    @pytest.mark.db
    def test_past_purchase_date_is_accepted(self, client) -> None:
        sync(client)

        body = add(client, purchase_date=str(local_today() - timedelta(days=30)))

        assert body["holding"]["purchase_date"] == str(local_today() - timedelta(days=30))


class TestCreateValidation:
    @pytest.mark.db
    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("quantity", "0"),
            ("quantity", "-1"),
            ("buy_price_pkr", "0"),
            ("buy_price_pkr", "-100"),
            ("unit", "UNIT"),
            ("unit", "KILO"),
            ("purchase_date", "not-a-date"),
        ],
    )
    def test_invalid_values_return_422(self, client, field, value) -> None:
        sync(client)

        response = client.post(HOLDINGS_URL, headers=auth_header(), json=payload(**{field: value}))

        assert response.status_code == 422
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"

    @pytest.mark.db
    def test_future_purchase_date_returns_422(self, client) -> None:
        sync(client)

        response = client.post(
            HOLDINGS_URL,
            headers=auth_header(),
            json=payload(purchase_date=str(local_today() + timedelta(days=1))),
        )

        assert response.status_code == 422
        body = response.json()
        assert body["error"]["code"] == "VALIDATION_ERROR"
        assert any(d["field"] == "purchase_date" for d in body["error"]["details"])

    @pytest.mark.db
    def test_quantity_over_grams_limit_returns_422(self, client) -> None:
        sync(client)

        response = client.post(
            HOLDINGS_URL, headers=auth_header(), json=payload(unit="GRAM", quantity="100001")
        )

        assert response.status_code == 422
        assert any(d["field"] == "quantity" for d in response.json()["error"]["details"])

    @pytest.mark.db
    def test_non_gold_asset_class_returns_422(self, client) -> None:
        sync(client)

        response = client.post(
            HOLDINGS_URL, headers=auth_header(), json=payload(asset_class="STOCK")
        )

        assert response.status_code == 422

    @pytest.mark.db
    def test_unknown_field_returns_422(self, client) -> None:
        sync(client)

        response = client.post(HOLDINGS_URL, headers=auth_header(), json=payload(user_id="x"))

        assert response.status_code == 422

    @pytest.mark.db
    def test_missing_field_returns_422(self, client) -> None:
        sync(client)
        body = payload()
        del body["unit"]

        assert client.post(HOLDINGS_URL, headers=auth_header(), json=body).status_code == 422

    @pytest.mark.db
    def test_rejected_holding_is_not_persisted(self, client) -> None:
        sync(client)
        client.post(
            HOLDINGS_URL,
            headers=auth_header(),
            json=payload(purchase_date=str(local_today() + timedelta(days=2))),
        )

        body = client.get(PORTFOLIO_URL, headers=auth_header()).json()

        assert body["holdings_count"] == 0


class TestPortfolioSummary:
    @pytest.mark.db
    def test_empty_portfolio_returns_zeros(self, client) -> None:
        sync(client)

        body = client.get(PORTFOLIO_URL, headers=auth_header()).json()

        assert body["total_invested"] == "0.00"
        assert body["current_value"] == "0.00"
        assert body["net_pl"] == "0.00"
        assert body["net_pl_pct"] is None
        assert body["total_grams"] == "0.00"
        assert body["holdings"] == []
        assert body["allocation"] == []
        assert body["price_meta"] is None

    @pytest.mark.db
    def test_summary_alias_matches_portfolio_endpoint(self, client) -> None:
        sync(client)
        add(client)

        first = client.get(PORTFOLIO_URL, headers=auth_header()).json()
        second = client.get(SUMMARY_URL, headers=auth_header()).json()

        assert first["total_invested"] == second["total_invested"]
        assert first["holdings_count"] == second["holdings_count"]

    @pytest.mark.db
    def test_valuation_and_profit_are_computed(self, client) -> None:
        sync(client)
        add(client, unit="GRAM", quantity="10", buy_price_pkr="10000")

        body = client.get(PORTFOLIO_URL, headers=auth_header()).json()

        assert body["total_invested"] == "100000.00"
        assert body["current_value"] == "180044.18"
        assert body["net_pl"] == "80044.18"
        assert Decimal(body["net_pl_pct"]) > 0
        assert body["price_meta"]["is_stale"] is False

    @pytest.mark.db
    def test_loss_is_reported_with_negative_sign(self, client) -> None:
        sync(client)
        add(client, unit="GRAM", quantity="1", buy_price_pkr="50000")

        body = client.get(PORTFOLIO_URL, headers=auth_header()).json()

        assert body["net_pl"].startswith("-")
        assert Decimal(body["net_pl_pct"]) < 0

    @pytest.mark.db
    def test_weights_and_allocation(self, client) -> None:
        sync(client)
        add(client, unit="GRAM", quantity="1", buy_price_pkr="18000")
        add(client, unit="GRAM", quantity="3", buy_price_pkr="18000")

        body = client.get(PORTFOLIO_URL, headers=auth_header()).json()
        weights = [Decimal(h["portfolio_weight_pct"]) for h in body["holdings"]]

        assert sum(weights) == Decimal("100.00")
        assert body["allocation"][0]["asset_class"] == "GOLD"
        assert body["allocation"][0]["weight_pct"] == "100.00"

    @pytest.mark.db
    def test_totals_across_mixed_units(self, client) -> None:
        sync(client)
        add(client, unit="TOLA", quantity="1", buy_price_pkr="400000")
        add(client, unit="GRAM", quantity="10", buy_price_pkr="35000")

        body = client.get(PORTFOLIO_URL, headers=auth_header()).json()

        assert body["holdings_count"] == 2
        assert body["total_grams"] == "21.66"
        assert body["total_invested"] == "750000.00"

    @pytest.mark.db
    def test_summary_includes_disclaimer(self, client) -> None:
        sync(client)

        body = client.get(PORTFOLIO_URL, headers=auth_header()).json()

        assert "indicative benchmark" in body["disclaimer"].lower()

    @pytest.mark.db
    def test_price_unavailable_returns_503_when_holdings_exist(
        self, portfolio_app, db_session
    ) -> None:
        client = TestClient(portfolio_app, raise_server_exceptions=False)
        sync(client)
        add(client)
        portfolio_app.dependency_overrides[get_gold_adapter] = FailingGoldAdapter
        from app.models.gold_price_history import GoldPriceHistory

        db_session.query(GoldPriceHistory).delete()
        db_session.flush()

        response = client.get(PORTFOLIO_URL, headers=auth_header())

        assert response.status_code == 503
        assert response.json()["error"]["code"] == "PRICE_UNAVAILABLE"

    @pytest.mark.db
    def test_empty_portfolio_succeeds_even_without_price(self, portfolio_app) -> None:
        portfolio_app.dependency_overrides[get_gold_adapter] = FailingGoldAdapter
        client = TestClient(portfolio_app, raise_server_exceptions=False)
        sync(client)

        response = client.get(PORTFOLIO_URL, headers=auth_header())

        assert response.status_code == 200
        assert response.json()["holdings_count"] == 0


class TestListHoldings:
    @pytest.mark.db
    def test_pagination(self, client) -> None:
        sync(client)
        for _ in range(3):
            add(client, unit="GRAM", quantity="1", buy_price_pkr="18000")

        body = client.get(HOLDINGS_URL, headers=auth_header(), params={"limit": 2}).json()

        assert body["total"] == 3
        assert len(body["items"]) == 2
        assert body["limit"] == 2

    @pytest.mark.db
    def test_invalid_pagination_returns_422(self, client) -> None:
        sync(client)

        assert (
            client.get(HOLDINGS_URL, headers=auth_header(), params={"limit": 0}).status_code == 422
        )
        assert (
            client.get(HOLDINGS_URL, headers=auth_header(), params={"limit": 101}).status_code
            == 422
        )

    @pytest.mark.db
    def test_empty_list(self, client) -> None:
        sync(client)

        body = client.get(HOLDINGS_URL, headers=auth_header()).json()

        assert body["total"] == 0
        assert body["items"] == []


class TestDeleteHolding:
    @pytest.mark.db
    def test_owner_delete_returns_updated_summary(self, client) -> None:
        sync(client)
        holding_id = add(client)["holding"]["id"]

        response = client.delete(f"{HOLDINGS_URL}/{holding_id}", headers=auth_header())

        assert response.status_code == 200
        body = response.json()
        assert body["holdings_count"] == 0
        assert body["total_invested"] == "0.00"

    @pytest.mark.db
    def test_deleted_holding_is_gone(self, client) -> None:
        sync(client)
        holding_id = add(client)["holding"]["id"]
        client.delete(f"{HOLDINGS_URL}/{holding_id}", headers=auth_header())

        body = client.get(PORTFOLIO_URL, headers=auth_header()).json()

        assert body["holdings_count"] == 0

    @pytest.mark.db
    def test_delete_keeps_other_holdings(self, client) -> None:
        sync(client)
        keep = add(client, unit="GRAM", quantity="5", buy_price_pkr="18000")["holding"]["id"]
        remove = add(client, unit="GRAM", quantity="1", buy_price_pkr="18000")["holding"]["id"]

        body = client.delete(f"{HOLDINGS_URL}/{remove}", headers=auth_header()).json()

        assert body["holdings_count"] == 1
        assert body["holdings"][0]["id"] == keep

    @pytest.mark.db
    def test_unknown_holding_returns_404(self, client) -> None:
        sync(client)

        response = client.delete(f"{HOLDINGS_URL}/{uuid.uuid4()}", headers=auth_header())

        assert response.status_code == 404
        assert response.json()["error"]["code"] == "NOT_FOUND"

    @pytest.mark.db
    def test_malformed_uuid_returns_422(self, client) -> None:
        sync(client)

        assert client.delete(f"{HOLDINGS_URL}/not-a-uuid", headers=auth_header()).status_code == 422

    @pytest.mark.db
    def test_double_delete_returns_404(self, client) -> None:
        sync(client)
        holding_id = add(client)["holding"]["id"]
        client.delete(f"{HOLDINGS_URL}/{holding_id}", headers=auth_header())

        response = client.delete(f"{HOLDINGS_URL}/{holding_id}", headers=auth_header())

        assert response.status_code == 404


class TestTwoUserIsolation:
    @pytest.mark.db
    def test_user_b_cannot_see_user_a_holdings(self, client) -> None:
        sync(client, "valid-token-a")
        sync(client, "valid-token-b")
        add(client, "valid-token-a")

        body = client.get(PORTFOLIO_URL, headers=auth_header("valid-token-b")).json()

        assert body["holdings_count"] == 0
        assert body["total_invested"] == "0.00"

    @pytest.mark.db
    def test_user_b_cannot_list_user_a_holdings(self, client) -> None:
        sync(client, "valid-token-a")
        sync(client, "valid-token-b")
        add(client, "valid-token-a")

        body = client.get(HOLDINGS_URL, headers=auth_header("valid-token-b")).json()

        assert body["total"] == 0
        assert body["items"] == []

    @pytest.mark.db
    def test_user_b_cannot_delete_user_a_holding(self, client) -> None:
        sync(client, "valid-token-a")
        sync(client, "valid-token-b")
        holding_id = add(client, "valid-token-a")["holding"]["id"]

        response = client.delete(
            f"{HOLDINGS_URL}/{holding_id}", headers=auth_header("valid-token-b")
        )

        assert response.status_code == 404
        assert response.json()["error"]["code"] == "NOT_FOUND"

        owner_view = client.get(PORTFOLIO_URL, headers=auth_header("valid-token-a")).json()
        assert owner_view["holdings_count"] == 1

    @pytest.mark.db
    def test_each_user_sees_only_their_own_totals(self, client) -> None:
        sync(client, "valid-token-a")
        sync(client, "valid-token-b")
        add(client, "valid-token-a", unit="GRAM", quantity="1", buy_price_pkr="10000")
        add(client, "valid-token-b", unit="GRAM", quantity="2", buy_price_pkr="20000")

        a_body = client.get(PORTFOLIO_URL, headers=auth_header("valid-token-a")).json()
        b_body = client.get(PORTFOLIO_URL, headers=auth_header("valid-token-b")).json()

        assert a_body["total_invested"] == "10000.00"
        assert b_body["total_invested"] == "40000.00"

    @pytest.mark.db
    def test_other_user_holding_is_not_readable_by_id(self, client) -> None:
        sync(client, "valid-token-a")
        sync(client, "valid-token-b")
        holding_id = add(client, "valid-token-a")["holding"]["id"]

        b_holdings = client.get(HOLDINGS_URL, headers=auth_header("valid-token-b")).json()

        assert all(item["id"] != holding_id for item in b_holdings["items"])


class TestMethodRules:
    @pytest.mark.db
    def test_delete_on_collection_is_not_allowed(self, client) -> None:
        sync(client)

        response = client.delete(HOLDINGS_URL, headers=auth_header())

        assert response.status_code == 405
        assert response.json()["error"]["code"] == "METHOD_NOT_ALLOWED"

    @pytest.mark.db
    def test_post_on_portfolio_root_is_not_allowed(self, client) -> None:
        sync(client)

        assert client.post(PORTFOLIO_URL, headers=auth_header()).status_code == 405


class TestPriceDeviationWarningOverHttp:
    @pytest.mark.db
    def test_warning_returned_when_price_far_from_benchmark(self, client, db_session) -> None:
        sync(client)
        from app.core.enums import PriceSource
        from app.repositories import gold_price_history_repository

        purchase_day = local_today() - timedelta(days=1)
        gold_price_history_repository.upsert_by_date(
            db_session,
            price_date=purchase_day,
            pkr_per_gram=Decimal("18000"),
            source=PriceSource.SEED,
        )
        db_session.flush()

        response = client.post(
            HOLDINGS_URL,
            headers=auth_header(),
            json=payload(
                unit="GRAM",
                quantity="1",
                buy_price_pkr="40000",
                purchase_date=str(purchase_day),
            ),
        )

        assert response.status_code == 201
        assert response.json()["warnings"] == ["PRICE_DEVIATION"]

    @pytest.mark.db
    def test_no_warning_when_price_is_near_benchmark(self, client, db_session) -> None:
        sync(client)
        from app.core.enums import PriceSource
        from app.repositories import gold_price_history_repository

        purchase_day = local_today() - timedelta(days=1)
        gold_price_history_repository.upsert_by_date(
            db_session,
            price_date=purchase_day,
            pkr_per_gram=Decimal("18000"),
            source=PriceSource.SEED,
        )
        db_session.flush()

        response = client.post(
            HOLDINGS_URL,
            headers=auth_header(),
            json=payload(
                unit="GRAM",
                quantity="1",
                buy_price_pkr="18500",
                purchase_date=str(purchase_day),
            ),
        )

        assert response.json()["warnings"] == []


class TestDateBoundary:
    @pytest.mark.db
    def test_today_in_karachi_is_accepted(self, client) -> None:
        sync(client)

        response = client.post(
            HOLDINGS_URL, headers=auth_header(), json=payload(purchase_date=str(local_today()))
        )

        assert response.status_code == 201

    @pytest.mark.db
    def test_epoch_old_date_is_accepted(self, client) -> None:
        sync(client)

        response = client.post(
            HOLDINGS_URL, headers=auth_header(), json=payload(purchase_date=str(date(2000, 1, 1)))
        )

        assert response.status_code == 201
