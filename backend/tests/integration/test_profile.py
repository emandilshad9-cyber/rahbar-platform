"""Integration tests for the financial profile endpoints."""

from __future__ import annotations

from dataclasses import dataclass

import pytest
from fastapi.testclient import TestClient

from app.api.v1.dependencies import get_db_session
from app.core.errors import AppError, ErrorCode
from app.core.security import VerifiedToken
from app.main import create_app

VALID_PAYLOAD = {
    "monthly_income": "200000",
    "monthly_expenses": "100000",
    "dependents": 2,
    "existing_savings": "500000",
    "risk_tolerance": "MODERATE",
    "horizon": "LONG_TERM",
}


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
def fake_verifier() -> FakeVerifier:
    """Create a fake token verifier with two distinct users."""
    return FakeVerifier(
        tokens={
            "valid-token-a": VerifiedToken(uid="uid-a", email="a@example.com", name="User A"),
            "valid-token-b": VerifiedToken(uid="uid-b", email="b@example.com", name="User B"),
        }
    )


@pytest.fixture
def auth_client(settings_factory, fake_verifier, db_session) -> TestClient:
    """Create a test client sharing the test's database session."""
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

    return TestClient(app, raise_server_exceptions=False)


def auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def sync(client: TestClient, token: str) -> str:
    """Create the user behind a token and return its user_id."""
    response = client.post("/api/v1/auth/sync", headers=auth_header(token))
    assert response.status_code == 200
    return response.json()["user_id"]


class TestProfileAuthentication:
    """Unauthenticated and unsynced access is rejected."""

    @pytest.mark.db
    def test_get_without_authorization_header_returns_401(self, auth_client) -> None:
        response = auth_client.get("/api/v1/profile")

        assert response.status_code == 401
        assert response.json()["error"]["code"] == "UNAUTHENTICATED"
        assert "WWW-Authenticate" in response.headers

    @pytest.mark.db
    def test_put_without_authorization_header_returns_401(self, auth_client) -> None:
        response = auth_client.put("/api/v1/profile", json=VALID_PAYLOAD)

        assert response.status_code == 401
        assert response.json()["error"]["code"] == "UNAUTHENTICATED"

    @pytest.mark.db
    def test_invalid_token_returns_401(self, auth_client) -> None:
        response = auth_client.get("/api/v1/profile", headers=auth_header("bogus"))

        assert response.status_code == 401
        assert response.json()["error"]["code"] == "UNAUTHENTICATED"

    @pytest.mark.db
    def test_non_bearer_scheme_returns_401(self, auth_client) -> None:
        response = auth_client.get(
            "/api/v1/profile", headers={"Authorization": "Basic dXNlcjpwYXNz"}
        )

        assert response.status_code == 401

    @pytest.mark.db
    def test_valid_token_without_synced_user_returns_401(self, auth_client) -> None:
        response = auth_client.get("/api/v1/profile", headers=auth_header("valid-token-a"))

        assert response.status_code == 401
        assert response.json()["error"]["code"] == "UNAUTHENTICATED"


class TestGetProfile:
    """GET /api/v1/profile."""

    @pytest.mark.db
    def test_initial_get_returns_404(self, auth_client) -> None:
        sync(auth_client, "valid-token-a")

        response = auth_client.get("/api/v1/profile", headers=auth_header("valid-token-a"))

        assert response.status_code == 404
        body = response.json()
        assert body["error"]["code"] == "NOT_FOUND"
        assert "request_id" in body["error"]

    @pytest.mark.db
    def test_get_after_put_returns_saved_profile(self, auth_client) -> None:
        sync(auth_client, "valid-token-a")
        auth_client.put("/api/v1/profile", headers=auth_header("valid-token-a"), json=VALID_PAYLOAD)

        response = auth_client.get("/api/v1/profile", headers=auth_header("valid-token-a"))

        assert response.status_code == 200
        body = response.json()
        assert body["monthly_income"] == "200000.00"
        assert body["dependents"] == 2
        assert body["risk_tolerance"] == "MODERATE"
        assert body["horizon"] == "LONG_TERM"

    @pytest.mark.db
    def test_response_never_exposes_internal_fields(self, auth_client) -> None:
        sync(auth_client, "valid-token-a")
        auth_client.put("/api/v1/profile", headers=auth_header("valid-token-a"), json=VALID_PAYLOAD)

        body = auth_client.get("/api/v1/profile", headers=auth_header("valid-token-a")).json()

        assert "user_id" not in body
        assert "id" not in body
        assert "auth_uid" not in body


class TestPutProfile:
    """PUT /api/v1/profile."""

    @pytest.mark.db
    def test_put_creates_profile_and_returns_metrics(self, auth_client) -> None:
        sync(auth_client, "valid-token-a")

        response = auth_client.put(
            "/api/v1/profile", headers=auth_header("valid-token-a"), json=VALID_PAYLOAD
        )

        assert response.status_code == 200
        body = response.json()
        assert body["investable_surplus"] == "100000.00"
        assert body["recommended_emergency_reserve"] == "400000.00"
        assert body["emergency_ratio"] == "1.25"
        assert body["liquidity_priority"] is False
        assert body["updated_at"] is not None

    @pytest.mark.db
    def test_money_values_are_json_strings(self, auth_client) -> None:
        sync(auth_client, "valid-token-a")

        body = auth_client.put(
            "/api/v1/profile", headers=auth_header("valid-token-a"), json=VALID_PAYLOAD
        ).json()

        for field in (
            "monthly_income",
            "monthly_expenses",
            "existing_savings",
            "investable_surplus",
            "recommended_emergency_reserve",
            "emergency_ratio",
        ):
            assert isinstance(body[field], str), field

    @pytest.mark.db
    def test_put_twice_updates_in_place(self, auth_client) -> None:
        sync(auth_client, "valid-token-a")
        auth_client.put("/api/v1/profile", headers=auth_header("valid-token-a"), json=VALID_PAYLOAD)

        updated = dict(VALID_PAYLOAD, monthly_income="300000", dependents=4, horizon="SHORT_TERM")
        response = auth_client.put(
            "/api/v1/profile", headers=auth_header("valid-token-a"), json=updated
        )

        assert response.status_code == 200
        body = response.json()
        assert body["monthly_income"] == "300000.00"
        assert body["dependents"] == 4
        assert body["horizon"] == "SHORT_TERM"
        assert body["investable_surplus"] == "200000.00"
        assert body["recommended_emergency_reserve"] == "500000.00"

        after = auth_client.get("/api/v1/profile", headers=auth_header("valid-token-a")).json()
        assert after["monthly_income"] == "300000.00"
        assert after["dependents"] == 4

    @pytest.mark.db
    def test_negative_surplus_sets_liquidity_priority(self, auth_client) -> None:
        sync(auth_client, "valid-token-a")

        payload = dict(VALID_PAYLOAD, monthly_income="50000", monthly_expenses="80000")
        body = auth_client.put(
            "/api/v1/profile", headers=auth_header("valid-token-a"), json=payload
        ).json()

        assert body["investable_surplus"] == "-30000.00"
        assert body["liquidity_priority"] is True

    @pytest.mark.db
    def test_zero_expenses_returns_null_ratio(self, auth_client) -> None:
        sync(auth_client, "valid-token-a")

        payload = dict(VALID_PAYLOAD, monthly_expenses="0")
        body = auth_client.put(
            "/api/v1/profile", headers=auth_header("valid-token-a"), json=payload
        ).json()

        assert body["recommended_emergency_reserve"] == "0.00"
        assert body["emergency_ratio"] is None
        assert body["liquidity_priority"] is False

    @pytest.mark.db
    def test_boundary_values_accepted(self, auth_client) -> None:
        sync(auth_client, "valid-token-a")

        payload = {
            "monthly_income": "100000000",
            "monthly_expenses": "0",
            "dependents": 20,
            "existing_savings": "10000000000",
            "risk_tolerance": "CONSERVATIVE",
            "horizon": "MEDIUM_TERM",
        }
        response = auth_client.put(
            "/api/v1/profile", headers=auth_header("valid-token-a"), json=payload
        )

        assert response.status_code == 200
        assert response.json()["investable_surplus"] == "100000000.00"


class TestPutValidation:
    """Invalid payloads return 422 with the standard error body."""

    @pytest.mark.db
    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("monthly_income", "0"),
            ("monthly_income", "-1"),
            ("monthly_income", "100000001"),
            ("monthly_expenses", "-1"),
            ("monthly_expenses", "100000001"),
            ("dependents", -1),
            ("dependents", 21),
            ("existing_savings", "-1"),
            ("existing_savings", "10000000001"),
            ("risk_tolerance", "AGGRESSIVE"),
            ("horizon", "FOREVER"),
        ],
    )
    def test_out_of_range_values_return_422(self, auth_client, field, value) -> None:
        sync(auth_client, "valid-token-a")

        payload = dict(VALID_PAYLOAD, **{field: value})
        response = auth_client.put(
            "/api/v1/profile", headers=auth_header("valid-token-a"), json=payload
        )

        assert response.status_code == 422
        body = response.json()
        assert body["error"]["code"] == "VALIDATION_ERROR"
        assert any(d["field"].endswith(field) for d in body["error"]["details"])

    @pytest.mark.db
    def test_missing_field_returns_422(self, auth_client) -> None:
        sync(auth_client, "valid-token-a")
        payload = dict(VALID_PAYLOAD)
        del payload["horizon"]

        response = auth_client.put(
            "/api/v1/profile", headers=auth_header("valid-token-a"), json=payload
        )

        assert response.status_code == 422
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"

    @pytest.mark.db
    def test_unknown_field_returns_422(self, auth_client) -> None:
        sync(auth_client, "valid-token-a")

        payload = dict(VALID_PAYLOAD, role="ADMIN")
        response = auth_client.put(
            "/api/v1/profile", headers=auth_header("valid-token-a"), json=payload
        )

        assert response.status_code == 422

    @pytest.mark.db
    def test_empty_body_returns_422(self, auth_client) -> None:
        sync(auth_client, "valid-token-a")

        response = auth_client.put("/api/v1/profile", headers=auth_header("valid-token-a"), json={})

        assert response.status_code == 422

    @pytest.mark.db
    def test_non_numeric_money_returns_422(self, auth_client) -> None:
        sync(auth_client, "valid-token-a")

        payload = dict(VALID_PAYLOAD, monthly_income="abc")
        response = auth_client.put(
            "/api/v1/profile", headers=auth_header("valid-token-a"), json=payload
        )

        assert response.status_code == 422

    @pytest.mark.db
    def test_failed_validation_does_not_create_profile(self, auth_client) -> None:
        sync(auth_client, "valid-token-a")
        auth_client.put(
            "/api/v1/profile",
            headers=auth_header("valid-token-a"),
            json=dict(VALID_PAYLOAD, monthly_income="-5"),
        )

        response = auth_client.get("/api/v1/profile", headers=auth_header("valid-token-a"))

        assert response.status_code == 404

    @pytest.mark.db
    def test_post_is_not_allowed(self, auth_client) -> None:
        sync(auth_client, "valid-token-a")

        response = auth_client.post(
            "/api/v1/profile", headers=auth_header("valid-token-a"), json=VALID_PAYLOAD
        )

        assert response.status_code == 405
        assert response.json()["error"]["code"] == "METHOD_NOT_ALLOWED"


class TestTwoUserIsolation:
    """A user can never read or modify another user's profile."""

    @pytest.mark.db
    def test_user_b_cannot_read_user_a_profile(self, auth_client) -> None:
        sync(auth_client, "valid-token-a")
        sync(auth_client, "valid-token-b")
        auth_client.put("/api/v1/profile", headers=auth_header("valid-token-a"), json=VALID_PAYLOAD)

        response = auth_client.get("/api/v1/profile", headers=auth_header("valid-token-b"))

        assert response.status_code == 404
        assert response.json()["error"]["code"] == "NOT_FOUND"

    @pytest.mark.db
    def test_user_b_put_does_not_modify_user_a_profile(self, auth_client) -> None:
        sync(auth_client, "valid-token-a")
        sync(auth_client, "valid-token-b")
        auth_client.put("/api/v1/profile", headers=auth_header("valid-token-a"), json=VALID_PAYLOAD)

        b_payload = dict(VALID_PAYLOAD, monthly_income="999999", dependents=7)
        b_response = auth_client.put(
            "/api/v1/profile", headers=auth_header("valid-token-b"), json=b_payload
        )
        assert b_response.status_code == 200
        assert b_response.json()["monthly_income"] == "999999.00"

        a_body = auth_client.get("/api/v1/profile", headers=auth_header("valid-token-a")).json()
        assert a_body["monthly_income"] == "200000.00"
        assert a_body["dependents"] == 2

    @pytest.mark.db
    def test_each_user_keeps_an_independent_profile(self, auth_client) -> None:
        sync(auth_client, "valid-token-a")
        sync(auth_client, "valid-token-b")

        auth_client.put(
            "/api/v1/profile",
            headers=auth_header("valid-token-a"),
            json=dict(VALID_PAYLOAD, monthly_income="111111"),
        )
        auth_client.put(
            "/api/v1/profile",
            headers=auth_header("valid-token-b"),
            json=dict(VALID_PAYLOAD, monthly_income="222222"),
        )

        a_body = auth_client.get("/api/v1/profile", headers=auth_header("valid-token-a")).json()
        b_body = auth_client.get("/api/v1/profile", headers=auth_header("valid-token-b")).json()

        assert a_body["monthly_income"] == "111111.00"
        assert b_body["monthly_income"] == "222222.00"

    @pytest.mark.db
    def test_body_cannot_override_the_owner(self, auth_client) -> None:
        user_a_id = sync(auth_client, "valid-token-a")
        sync(auth_client, "valid-token-b")

        response = auth_client.put(
            "/api/v1/profile",
            headers=auth_header("valid-token-b"),
            json=dict(VALID_PAYLOAD, user_id=user_a_id),
        )

        assert response.status_code == 422
        assert (
            auth_client.get("/api/v1/profile", headers=auth_header("valid-token-a")).status_code
            == 404
        )
