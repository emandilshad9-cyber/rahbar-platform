"""Integration tests for authentication endpoints."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

import pytest
from fastapi import APIRouter, Depends
from fastapi.testclient import TestClient

from app.api.v1.dependencies import get_current_user, get_db_session, require_role
from app.core.enums import Horizon, RiskTolerance, UserRole
from app.core.errors import AppError, ErrorCode
from app.core.security import VerifiedToken
from app.main import create_app
from app.repositories import financial_profile_repository
from app.schemas.auth import CurrentUser


@dataclass
class FakeVerifier:
    """Fake token verifier for testing."""

    tokens: dict[str, VerifiedToken]
    raise_error: AppError | None = None

    def verify(self, token: str) -> VerifiedToken:
        """Verify a token against the configured tokens."""
        if self.raise_error:
            raise self.raise_error
        if token in self.tokens:
            return self.tokens[token]
        raise AppError(
            code=ErrorCode.UNAUTHENTICATED,
            status_code=401,
            headers={"WWW-Authenticate": "Bearer"},
        )


@pytest.fixture
def fake_verifier() -> FakeVerifier:
    """Create a fake token verifier."""
    return FakeVerifier(
        tokens={
            "valid-token-a": VerifiedToken(uid="uid-a", email="a@example.com", name="User A"),
            "valid-token-b": VerifiedToken(uid="uid-b", email="b@example.com", name="User B"),
            "valid-token-no-email": VerifiedToken(uid="uid-no-email", email=None, name=None),
        }
    )


@pytest.fixture
def auth_client(settings_factory, fake_verifier, db_session) -> TestClient:
    """Create test client with fake token verifier and shared db_session.

    This fixture overrides get_db_session so the app uses the SAME connection
    and transaction as the test. This prevents deadlocks where the app's INSERT
    would block waiting for the test's uncommitted transaction.
    """
    settings = settings_factory(
        APP_ENV="test",
        DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
        FIREBASE_PROJECT_ID="test-project",
    )
    app = create_app(settings)
    app.state.token_verifier = fake_verifier

    # Override get_db_session to yield the test's db_session
    def override_get_db_session():
        yield db_session

    app.dependency_overrides[get_db_session] = override_get_db_session

    return TestClient(app, raise_server_exceptions=False)


class TestAuthSyncEndpoint:
    """Tests for POST /api/v1/auth/sync."""

    @pytest.mark.db
    def test_missing_authorization_header_returns_401(self, auth_client) -> None:
        """Missing Authorization header returns 401."""
        response = auth_client.post("/api/v1/auth/sync")

        assert response.status_code == 401
        body = response.json()
        assert body["error"]["code"] == "UNAUTHENTICATED"
        assert "request_id" in body["error"]
        assert "X-Request-ID" in response.headers

    @pytest.mark.db
    def test_basic_auth_scheme_returns_401(self, auth_client) -> None:
        """Basic auth scheme returns 401."""
        response = auth_client.post(
            "/api/v1/auth/sync",
            headers={"Authorization": "Basic dXNlcjpwYXNz"},
        )

        assert response.status_code == 401
        body = response.json()
        assert body["error"]["code"] == "UNAUTHENTICATED"

    @pytest.mark.db
    def test_bearer_with_empty_token_returns_401(self, auth_client) -> None:
        """Bearer with empty token returns 401."""
        response = auth_client.post(
            "/api/v1/auth/sync",
            headers={"Authorization": "Bearer "},
        )

        assert response.status_code == 401
        body = response.json()
        assert body["error"]["code"] == "UNAUTHENTICATED"

    @pytest.mark.db
    def test_bearer_with_whitespace_only_returns_401(self, auth_client) -> None:
        """Bearer with whitespace only returns 401."""
        response = auth_client.post(
            "/api/v1/auth/sync",
            headers={"Authorization": "Bearer    "},
        )

        assert response.status_code == 401

    @pytest.mark.db
    def test_invalid_token_returns_401(self, auth_client) -> None:
        """Invalid token returns 401."""
        response = auth_client.post(
            "/api/v1/auth/sync",
            headers={"Authorization": "Bearer invalid-token"},
        )

        assert response.status_code == 401
        body = response.json()
        assert body["error"]["code"] == "UNAUTHENTICATED"
        assert "WWW-Authenticate" in response.headers

    @pytest.mark.db
    def test_valid_token_creates_user(self, auth_client) -> None:
        """Valid token creates user and returns sync response."""
        response = auth_client.post(
            "/api/v1/auth/sync",
            headers={"Authorization": "Bearer valid-token-a"},
        )

        assert response.status_code == 200
        body = response.json()
        assert "user_id" in body
        assert body["email"] == "a@example.com"
        assert body["role"] == "USER"
        assert body["has_profile"] is False
        assert "auth_uid" not in body

    @pytest.mark.db
    def test_second_sync_returns_same_user(self, auth_client) -> None:
        """Second sync with same uid returns the same user_id."""
        response1 = auth_client.post(
            "/api/v1/auth/sync",
            headers={"Authorization": "Bearer valid-token-a"},
        )
        user_id_1 = response1.json()["user_id"]

        response2 = auth_client.post(
            "/api/v1/auth/sync",
            headers={"Authorization": "Bearer valid-token-a"},
        )
        user_id_2 = response2.json()["user_id"]

        assert user_id_1 == user_id_2

    @pytest.mark.db
    def test_changed_email_updates_user(self, settings_factory, db_session) -> None:
        """Changed email updates the user record."""
        verifier = FakeVerifier(
            tokens={
                "token-v1": VerifiedToken(
                    uid="change-email-uid", email="old@example.com", name="Old"
                ),
            }
        )
        settings = settings_factory(
            APP_ENV="test",
            DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
            FIREBASE_PROJECT_ID="test-project",
        )
        app = create_app(settings)
        app.state.token_verifier = verifier

        def override_get_db_session():
            yield db_session

        app.dependency_overrides[get_db_session] = override_get_db_session
        client = TestClient(app, raise_server_exceptions=False)

        response1 = client.post(
            "/api/v1/auth/sync",
            headers={"Authorization": "Bearer token-v1"},
        )
        assert response1.json()["email"] == "old@example.com"

        verifier.tokens["token-v2"] = VerifiedToken(
            uid="change-email-uid", email="new@example.com", name="New"
        )

        response2 = client.post(
            "/api/v1/auth/sync",
            headers={"Authorization": "Bearer token-v2"},
        )
        assert response2.json()["email"] == "new@example.com"
        assert response1.json()["user_id"] == response2.json()["user_id"]

    @pytest.mark.db
    def test_admin_user_stays_admin(self, settings_factory, db_session) -> None:
        """Admin user keeps ADMIN role after sync."""
        verifier = FakeVerifier(
            tokens={
                "admin-token": VerifiedToken(
                    uid="admin-uid", email="admin@example.com", name="Admin"
                ),
            }
        )
        settings = settings_factory(
            APP_ENV="test",
            DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
            FIREBASE_PROJECT_ID="test-project",
        )
        app = create_app(settings)
        app.state.token_verifier = verifier

        def override_get_db_session():
            yield db_session

        app.dependency_overrides[get_db_session] = override_get_db_session
        client = TestClient(app, raise_server_exceptions=False)

        response1 = client.post(
            "/api/v1/auth/sync",
            headers={"Authorization": "Bearer admin-token"},
        )
        user_id = response1.json()["user_id"]

        from sqlalchemy import text

        db_session.execute(
            text("UPDATE users SET role = 'ADMIN' WHERE id = :user_id"),
            {"user_id": user_id},
        )
        db_session.flush()

        response2 = client.post(
            "/api/v1/auth/sync",
            headers={"Authorization": "Bearer admin-token"},
        )
        assert response2.json()["role"] == "ADMIN"

    @pytest.mark.db
    def test_has_profile_true_after_profile_created(self, settings_factory, db_session) -> None:
        """has_profile becomes true after financial profile is created."""
        verifier = FakeVerifier(
            tokens={
                "profile-token": VerifiedToken(
                    uid="profile-uid", email="profile@example.com", name="Profile"
                ),
            }
        )
        settings = settings_factory(
            APP_ENV="test",
            DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
            FIREBASE_PROJECT_ID="test-project",
        )
        app = create_app(settings)
        app.state.token_verifier = verifier

        def override_get_db_session():
            yield db_session

        app.dependency_overrides[get_db_session] = override_get_db_session
        client = TestClient(app, raise_server_exceptions=False)

        response1 = client.post(
            "/api/v1/auth/sync",
            headers={"Authorization": "Bearer profile-token"},
        )
        assert response1.json()["has_profile"] is False

        import uuid

        user_id = uuid.UUID(response1.json()["user_id"])
        financial_profile_repository.create(
            db_session,
            user_id,
            Decimal("50000"),
            Decimal("30000"),
            2,
            Decimal("100000"),
            RiskTolerance.MODERATE,
            Horizon.MEDIUM_TERM,
        )
        db_session.flush()

        response2 = client.post(
            "/api/v1/auth/sync",
            headers={"Authorization": "Bearer profile-token"},
        )
        assert response2.json()["has_profile"] is True

    @pytest.mark.db
    def test_token_without_email_works(self, auth_client) -> None:
        """Token without email field works."""
        response = auth_client.post(
            "/api/v1/auth/sync",
            headers={"Authorization": "Bearer valid-token-no-email"},
        )

        assert response.status_code == 200
        body = response.json()
        assert body["email"] is None

    @pytest.mark.db
    def test_repeated_sync_no_duplicate(self, settings_factory, db_session) -> None:
        """Two rapid syncs with the same uid don't create duplicate rows."""
        verifier = FakeVerifier(
            tokens={
                "repeated-token": VerifiedToken(
                    uid="repeated-uid", email="repeated@example.com", name="Repeated"
                ),
            }
        )
        settings = settings_factory(
            APP_ENV="test",
            DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
            FIREBASE_PROJECT_ID="test-project",
        )
        app = create_app(settings)
        app.state.token_verifier = verifier

        def override_get_db_session():
            yield db_session

        app.dependency_overrides[get_db_session] = override_get_db_session
        client = TestClient(app, raise_server_exceptions=False)

        response1 = client.post(
            "/api/v1/auth/sync",
            headers={"Authorization": "Bearer repeated-token"},
        )
        response2 = client.post(
            "/api/v1/auth/sync",
            headers={"Authorization": "Bearer repeated-token"},
        )

        assert response1.json()["user_id"] == response2.json()["user_id"]

        from sqlalchemy import text

        count_result = db_session.execute(
            text("SELECT COUNT(*) FROM users WHERE auth_uid = :auth_uid"),
            {"auth_uid": "repeated-uid"},
        )
        count = count_result.scalar()
        assert count == 1

    @pytest.mark.db
    def test_service_unavailable_on_key_fetch_error(self, settings_factory, db_session) -> None:
        """CertificateFetchError returns 503 SERVICE_UNAVAILABLE."""
        verifier = FakeVerifier(
            tokens={},
            raise_error=AppError(
                code=ErrorCode.SERVICE_UNAVAILABLE,
                status_code=503,
            ),
        )
        settings = settings_factory(
            APP_ENV="test",
            DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
            FIREBASE_PROJECT_ID="test-project",
        )
        app = create_app(settings)
        app.state.token_verifier = verifier

        def override_get_db_session():
            yield db_session

        app.dependency_overrides[get_db_session] = override_get_db_session
        client = TestClient(app, raise_server_exceptions=False)

        response = client.post(
            "/api/v1/auth/sync",
            headers={"Authorization": "Bearer any-token"},
        )

        assert response.status_code == 503
        body = response.json()
        assert body["error"]["code"] == "SERVICE_UNAVAILABLE"

    @pytest.mark.db
    def test_unconfigured_verifier_returns_500_internal_error(
        self, settings_factory, db_session
    ) -> None:
        """When app.state.token_verifier is None, auth sync returns 500 INTERNAL_ERROR."""
        settings = settings_factory(
            APP_ENV="test",
            DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
            FIREBASE_PROJECT_ID="test-project",
        )
        app = create_app(settings)
        # Explicitly do NOT set app.state.token_verifier (or set it to None)
        app.state.token_verifier = None

        def override_get_db_session():
            yield db_session

        app.dependency_overrides[get_db_session] = override_get_db_session
        client = TestClient(app, raise_server_exceptions=False)

        response = client.post(
            "/api/v1/auth/sync",
            headers={"Authorization": "Bearer some.valid.looking.token"},
        )

        # Must be 500 INTERNAL_ERROR, never 200
        assert response.status_code == 500
        body = response.json()
        assert body["error"]["code"] == "INTERNAL_ERROR"
        # Must not leak internal details
        assert "token_verifier" not in body["error"].get("message", "").lower()
        assert "None" not in body["error"].get("message", "")


class TestRoleGuard:
    """Tests for role-based access control."""

    @pytest.fixture
    def role_test_app(self, settings_factory, db_session) -> TestClient:
        """Create app with test-only routes for role testing."""
        settings = settings_factory(
            APP_ENV="test",
            DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
            FIREBASE_PROJECT_ID="test-project",
        )
        app = create_app(settings)

        def override_get_db_session():
            yield db_session

        app.dependency_overrides[get_db_session] = override_get_db_session

        test_router = APIRouter(prefix="/test")

        admin_checker = require_role(UserRole.ADMIN)
        user_checker = require_role(UserRole.USER, UserRole.ADMIN)

        @test_router.get("/admin-only")
        def admin_route(user: CurrentUser = Depends(admin_checker)):
            return {"message": "admin access", "user_id": str(user.id)}

        @test_router.get("/user-route")
        def user_route(user: CurrentUser = Depends(user_checker)):
            return {"message": "user access", "user_id": str(user.id)}

        app.include_router(test_router, prefix="/api/v1")

        return app

    @pytest.mark.db
    def test_no_token_returns_401(self, role_test_app, db_session) -> None:
        """Missing token returns 401 on protected route."""
        verifier = FakeVerifier(tokens={})
        role_test_app.state.token_verifier = verifier
        client = TestClient(role_test_app, raise_server_exceptions=False)

        response = client.get("/api/v1/test/admin-only")

        assert response.status_code == 401
        body = response.json()
        assert body["error"]["code"] == "UNAUTHENTICATED"

    @pytest.mark.db
    def test_user_on_admin_route_returns_403(self, role_test_app, db_session) -> None:
        """USER role on admin-only route returns 403."""
        verifier = FakeVerifier(
            tokens={
                "user-token": VerifiedToken(
                    uid="user-role-uid", email="user@example.com", name="User"
                ),
            }
        )
        role_test_app.state.token_verifier = verifier
        client = TestClient(role_test_app, raise_server_exceptions=False)

        client.post(
            "/api/v1/auth/sync",
            headers={"Authorization": "Bearer user-token"},
        )

        response = client.get(
            "/api/v1/test/admin-only",
            headers={"Authorization": "Bearer user-token"},
        )

        assert response.status_code == 403
        body = response.json()
        assert body["error"]["code"] == "FORBIDDEN"

    @pytest.mark.db
    def test_admin_on_admin_route_allowed(self, role_test_app, db_session) -> None:
        """ADMIN role on admin-only route is allowed."""
        verifier = FakeVerifier(
            tokens={
                "admin-token": VerifiedToken(
                    uid="admin-role-uid", email="admin@example.com", name="Admin"
                ),
            }
        )
        role_test_app.state.token_verifier = verifier
        client = TestClient(role_test_app, raise_server_exceptions=False)

        sync_response = client.post(
            "/api/v1/auth/sync",
            headers={"Authorization": "Bearer admin-token"},
        )
        user_id = sync_response.json()["user_id"]

        from sqlalchemy import text

        db_session.execute(
            text("UPDATE users SET role = 'ADMIN' WHERE id = :user_id"),
            {"user_id": user_id},
        )
        db_session.flush()

        response = client.get(
            "/api/v1/test/admin-only",
            headers={"Authorization": "Bearer admin-token"},
        )

        assert response.status_code == 200
        assert response.json()["message"] == "admin access"


class TestTenantIsolation:
    """Tests for tenant isolation scaffold."""

    @pytest.fixture
    def isolation_app(self, settings_factory, db_session) -> TestClient:
        """Create app with test route for tenant isolation."""
        from app.repositories import portfolio_holding_repository

        settings = settings_factory(
            APP_ENV="test",
            DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
            FIREBASE_PROJECT_ID="test-project",
        )
        app = create_app(settings)

        def override_get_db_session():
            yield db_session

        app.dependency_overrides[get_db_session] = override_get_db_session

        test_router = APIRouter(prefix="/test")

        @test_router.get("/my-holdings")
        def list_my_holdings(
            user: CurrentUser = Depends(get_current_user),
            session=Depends(get_db_session),
        ):
            holdings = portfolio_holding_repository.list_for_user(session, user.id)
            return {"holdings": [{"id": str(h.id)} for h in holdings]}

        app.include_router(test_router, prefix="/api/v1")

        return app

    @pytest.fixture
    def two_users_fixture(self, isolation_app, db_session):
        """Create two users A and B with tokens."""
        from datetime import UTC, datetime

        from app.core.enums import AssetClass, EntryUnit
        from app.repositories import portfolio_holding_repository

        verifier = FakeVerifier(
            tokens={
                "token-a": VerifiedToken(uid="iso-uid-a", email="a@example.com", name="User A"),
                "token-b": VerifiedToken(uid="iso-uid-b", email="b@example.com", name="User B"),
            }
        )
        isolation_app.state.token_verifier = verifier
        client = TestClient(isolation_app, raise_server_exceptions=False)

        resp_a = client.post("/api/v1/auth/sync", headers={"Authorization": "Bearer token-a"})
        resp_b = client.post("/api/v1/auth/sync", headers={"Authorization": "Bearer token-b"})

        import uuid

        user_a_id = uuid.UUID(resp_a.json()["user_id"])
        user_b_id = uuid.UUID(resp_b.json()["user_id"])

        holding_a = portfolio_holding_repository.create(
            db_session,
            user_a_id,
            AssetClass.GOLD,
            Decimal("10"),
            Decimal("15000"),
            Decimal("10"),
            Decimal("15000"),
            EntryUnit.GRAM,
            datetime.now(tz=UTC).date(),
        )
        holding_b = portfolio_holding_repository.create(
            db_session,
            user_b_id,
            AssetClass.GOLD,
            Decimal("5"),
            Decimal("16000"),
            Decimal("5"),
            Decimal("16000"),
            EntryUnit.GRAM,
            datetime.now(tz=UTC).date(),
        )
        db_session.flush()

        return {
            "client": client,
            "user_a_id": user_a_id,
            "user_b_id": user_b_id,
            "holding_a_id": holding_a.id,
            "holding_b_id": holding_b.id,
        }

    @pytest.mark.db
    def test_user_a_sees_only_own_holdings(self, two_users_fixture) -> None:
        """User A sees only their own holdings."""
        client = two_users_fixture["client"]
        holding_a_id = two_users_fixture["holding_a_id"]
        holding_b_id = two_users_fixture["holding_b_id"]

        response = client.get(
            "/api/v1/test/my-holdings",
            headers={"Authorization": "Bearer token-a"},
        )

        assert response.status_code == 200
        holdings = response.json()["holdings"]
        holding_ids = [h["id"] for h in holdings]
        assert str(holding_a_id) in holding_ids
        assert str(holding_b_id) not in holding_ids

    @pytest.mark.db
    def test_user_b_sees_only_own_holdings(self, two_users_fixture) -> None:
        """User B sees only their own holdings."""
        client = two_users_fixture["client"]
        holding_a_id = two_users_fixture["holding_a_id"]
        holding_b_id = two_users_fixture["holding_b_id"]

        response = client.get(
            "/api/v1/test/my-holdings",
            headers={"Authorization": "Bearer token-b"},
        )

        assert response.status_code == 200
        holdings = response.json()["holdings"]
        holding_ids = [h["id"] for h in holdings]
        assert str(holding_b_id) in holding_ids
        assert str(holding_a_id) not in holding_ids


class TestGetCurrentUserDependency:
    """Tests for get_current_user dependency."""

    @pytest.mark.db
    def test_valid_token_no_user_row_returns_401(self, settings_factory, db_session) -> None:
        """Valid token but no user row returns 401."""
        verifier = FakeVerifier(
            tokens={
                "orphan-token": VerifiedToken(
                    uid="orphan-uid", email="orphan@example.com", name="Orphan"
                ),
            }
        )
        settings = settings_factory(
            APP_ENV="test",
            DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
            FIREBASE_PROJECT_ID="test-project",
        )
        app = create_app(settings)
        app.state.token_verifier = verifier

        def override_get_db_session():
            yield db_session

        app.dependency_overrides[get_db_session] = override_get_db_session

        test_router = APIRouter(prefix="/test")

        @test_router.get("/protected")
        def protected_route(user: CurrentUser = Depends(get_current_user)):
            return {"user_id": str(user.id)}

        app.include_router(test_router, prefix="/api/v1")

        client = TestClient(app, raise_server_exceptions=False)

        response = client.get(
            "/api/v1/test/protected",
            headers={"Authorization": "Bearer orphan-token"},
        )

        assert response.status_code == 401
        body = response.json()
        assert body["error"]["code"] == "UNAUTHENTICATED"
