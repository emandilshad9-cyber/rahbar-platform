"""Integration tests for macro API endpoints."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.enums import MacroRiskLevel, MacroSignalStatus, UserRole
from app.main import create_app
from app.schemas.auth import CurrentUser


@pytest.fixture
def test_settings(tmp_path) -> Settings:
    """Create test settings."""
    chroma_dir = tmp_path / "chroma"
    chroma_dir.mkdir()

    return Settings(
        APP_ENV="test",
        DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
        FIREBASE_PROJECT_ID="test-project",
        CHROMA_PERSIST_DIR=str(chroma_dir),
    )


@pytest.fixture
def app(test_settings: Settings) -> FastAPI:
    """Create test application."""
    return create_app(test_settings)


@pytest.fixture
def admin_user() -> CurrentUser:
    """Create admin user for testing."""
    return CurrentUser(
        id=uuid.uuid4(),
        auth_uid="admin-test-uid",
        email="admin@test.com",
        role=UserRole.ADMIN,
    )


@pytest.fixture
def regular_user() -> CurrentUser:
    """Create regular user for testing."""
    return CurrentUser(
        id=uuid.uuid4(),
        auth_uid="user-test-uid",
        email="user@test.com",
        role=UserRole.USER,
    )


def override_auth(user: CurrentUser):
    """Create a dependency override for authentication."""

    def _override():
        return user

    return _override


class TestPublicMacroEndpoints:
    """Tests for public macro endpoints."""

    def test_list_active_signals_no_auth_returns_200(self, app: FastAPI) -> None:
        """Public GET /macro/signals returns 200 without auth."""
        from app.api.v1.dependencies import get_db_session

        mock_session = MagicMock()

        def mock_get_db():
            yield mock_session

        app.dependency_overrides[get_db_session] = mock_get_db

        try:
            client = TestClient(app, raise_server_exceptions=False)

            with patch("app.services.macro_service.macro_signal_repository") as mock_repo:
                mock_repo.list_active.return_value = []

                response = client.get("/api/v1/macro/signals")

            assert response.status_code == 200
            data = response.json()
            assert "items" in data
            assert "overall_risk_level" in data
            assert data["overall_risk_level"] == "STABLE"

        finally:
            app.dependency_overrides.clear()

    def test_list_active_signals_returns_only_active_non_expired(self, app: FastAPI) -> None:
        """Public GET returns active non-expired signals with correct overall_risk_level."""
        from datetime import UTC, datetime

        from app.api.v1.dependencies import get_db_session

        mock_session = MagicMock()

        def mock_get_db():
            yield mock_session

        app.dependency_overrides[get_db_session] = mock_get_db

        mock_signal = MagicMock()
        mock_signal.id = uuid.uuid4()
        mock_signal.title = "Test Signal"
        mock_signal.summary = "Test summary"
        mock_signal.source_name = "Test Source"
        mock_signal.source_url = None
        mock_signal.risk_level = MacroRiskLevel.ELEVATED_VOLATILITY
        mock_signal.status = MacroSignalStatus.ACTIVE
        mock_signal.effective_date = datetime.now(tz=UTC).date()
        mock_signal.expiry_date = datetime.now(tz=UTC).date() + timedelta(days=30)
        mock_signal.created_by = uuid.uuid4()
        mock_signal.created_at = datetime.now(tz=UTC)

        try:
            client = TestClient(app, raise_server_exceptions=False)

            with patch("app.services.macro_service.macro_signal_repository") as mock_repo:
                mock_repo.list_active.return_value = [mock_signal]

                response = client.get("/api/v1/macro/signals")

            assert response.status_code == 200
            data = response.json()
            assert len(data["items"]) == 1
            assert data["overall_risk_level"] == "ELEVATED_VOLATILITY"

        finally:
            app.dependency_overrides.clear()


class TestAdminMacroRBAC:
    """Tests for admin macro endpoint RBAC."""

    def test_admin_get_unauthenticated_returns_401(self, app: FastAPI) -> None:
        """Admin GET /admin/macro/signals without auth returns 401."""
        client = TestClient(app, raise_server_exceptions=False)
        response = client.get("/api/v1/admin/macro/signals")
        assert response.status_code == 401

    def test_admin_post_unauthenticated_returns_401(self, app: FastAPI) -> None:
        """Admin POST /admin/macro/signals without auth returns 401."""
        client = TestClient(app, raise_server_exceptions=False)
        response = client.post("/api/v1/admin/macro/signals", json={})
        assert response.status_code == 401

    def test_admin_activate_unauthenticated_returns_401(self, app: FastAPI) -> None:
        """Admin POST activate without auth returns 401."""
        client = TestClient(app, raise_server_exceptions=False)
        response = client.post(f"/api/v1/admin/macro/signals/{uuid.uuid4()}/activate")
        assert response.status_code == 401

    def test_admin_archive_unauthenticated_returns_401(self, app: FastAPI) -> None:
        """Admin POST archive without auth returns 401."""
        client = TestClient(app, raise_server_exceptions=False)
        response = client.post(f"/api/v1/admin/macro/signals/{uuid.uuid4()}/archive")
        assert response.status_code == 401

    def test_admin_get_non_admin_returns_403(self, app: FastAPI, regular_user: CurrentUser) -> None:
        """Non-admin GET /admin/macro/signals returns 403."""
        from app.api.v1.dependencies import get_current_user

        app.dependency_overrides[get_current_user] = override_auth(regular_user)

        try:
            client = TestClient(app, raise_server_exceptions=False)
            response = client.get("/api/v1/admin/macro/signals")
            assert response.status_code == 403
        finally:
            app.dependency_overrides.clear()

    def test_admin_post_non_admin_returns_403(
        self, app: FastAPI, regular_user: CurrentUser
    ) -> None:
        """Non-admin POST /admin/macro/signals returns 403."""
        from app.api.v1.dependencies import get_current_user

        app.dependency_overrides[get_current_user] = override_auth(regular_user)

        try:
            client = TestClient(app, raise_server_exceptions=False)
            response = client.post("/api/v1/admin/macro/signals", json={})
            assert response.status_code == 403
        finally:
            app.dependency_overrides.clear()


class TestAdminMacroOperations:
    """Tests for admin macro operations."""

    def test_stage_signal_returns_201(self, app: FastAPI, admin_user: CurrentUser) -> None:
        """Admin POST /admin/macro/signals returns 201."""
        from datetime import UTC, datetime

        from app.api.v1.dependencies import get_current_user, get_db_session

        app.dependency_overrides[get_current_user] = override_auth(admin_user)

        mock_session = MagicMock()

        def mock_get_db():
            yield mock_session

        app.dependency_overrides[get_db_session] = mock_get_db

        mock_signal = MagicMock()
        mock_signal.id = uuid.uuid4()
        mock_signal.title = "Test Signal"
        mock_signal.summary = "A test macro signal"
        mock_signal.source_name = "Test Source"
        mock_signal.source_url = "https://example.com"
        mock_signal.risk_level = MacroRiskLevel.STABLE
        mock_signal.status = MacroSignalStatus.STAGED
        mock_signal.effective_date = datetime.now(tz=UTC).date()
        mock_signal.expiry_date = datetime.now(tz=UTC).date() + timedelta(days=30)
        mock_signal.created_by = admin_user.id
        mock_signal.created_at = datetime.now(tz=UTC)

        try:
            client = TestClient(app, raise_server_exceptions=False)

            with patch("app.services.macro_service.macro_signal_repository") as mock_repo:
                mock_repo.create_signal.return_value = mock_signal

                response = client.post(
                    "/api/v1/admin/macro/signals",
                    json={
                        "title": "Test Signal",
                        "summary": "A test macro signal",
                        "source_name": "Test Source",
                        "source_url": "https://example.com",
                        "risk_level": "STABLE",
                        "effective_date": str(datetime.now(tz=UTC).date()),
                        "expiry_date": str(datetime.now(tz=UTC).date() + timedelta(days=30)),
                    },
                )

            assert response.status_code == 201
            data = response.json()
            assert data["status"] == "STAGED"

        finally:
            app.dependency_overrides.clear()

    def test_stage_signal_invalid_dates_returns_422(
        self, app: FastAPI, admin_user: CurrentUser
    ) -> None:
        """Admin POST with expiry < effective returns 422."""
        from app.api.v1.dependencies import get_current_user, get_db_session

        app.dependency_overrides[get_current_user] = override_auth(admin_user)

        mock_session = MagicMock()

        def mock_get_db():
            yield mock_session

        app.dependency_overrides[get_db_session] = mock_get_db

        try:
            client = TestClient(app, raise_server_exceptions=False)
            response = client.post(
                "/api/v1/admin/macro/signals",
                json={
                    "title": "Test Signal",
                    "summary": "A test macro signal",
                    "source_name": "Test Source",
                    "risk_level": "STABLE",
                    "effective_date": str(datetime.now(tz=UTC).date() + timedelta(days=10)),
                    "expiry_date": str(datetime.now(tz=UTC).date()),
                },
            )
            assert response.status_code == 422

        finally:
            app.dependency_overrides.clear()

    def test_activate_signal_returns_200(self, app: FastAPI, admin_user: CurrentUser) -> None:
        """Admin POST activate returns 200."""
        from datetime import UTC, datetime

        from app.api.v1.dependencies import get_current_user, get_db_session

        app.dependency_overrides[get_current_user] = override_auth(admin_user)

        mock_session = MagicMock()

        def mock_get_db():
            yield mock_session

        app.dependency_overrides[get_db_session] = mock_get_db

        signal_id = uuid.uuid4()
        mock_signal = MagicMock()
        mock_signal.id = signal_id
        mock_signal.title = "Test Signal"
        mock_signal.summary = "Test summary"
        mock_signal.source_name = "Test Source"
        mock_signal.source_url = None
        mock_signal.risk_level = MacroRiskLevel.STABLE
        mock_signal.status = MacroSignalStatus.STAGED
        mock_signal.effective_date = datetime.now(tz=UTC).date()
        mock_signal.expiry_date = datetime.now(tz=UTC).date() + timedelta(days=30)
        mock_signal.created_by = admin_user.id
        mock_signal.created_at = datetime.now(tz=UTC)

        try:
            client = TestClient(app, raise_server_exceptions=False)

            with patch("app.services.macro_service.macro_signal_repository") as mock_repo:
                mock_repo.get_by_id.return_value = mock_signal

                def activate_side_effect(session, signal, new_status):
                    signal.status = new_status
                    return signal

                mock_repo.update_status.side_effect = activate_side_effect

                response = client.post(f"/api/v1/admin/macro/signals/{signal_id}/activate")

            assert response.status_code == 200
            assert response.json()["status"] == "ACTIVE"

        finally:
            app.dependency_overrides.clear()

    def test_archive_signal_returns_200(self, app: FastAPI, admin_user: CurrentUser) -> None:
        """Admin POST archive returns 200."""
        from datetime import UTC, datetime

        from app.api.v1.dependencies import get_current_user, get_db_session

        app.dependency_overrides[get_current_user] = override_auth(admin_user)

        mock_session = MagicMock()

        def mock_get_db():
            yield mock_session

        app.dependency_overrides[get_db_session] = mock_get_db

        signal_id = uuid.uuid4()
        mock_signal = MagicMock()
        mock_signal.id = signal_id
        mock_signal.title = "Test Signal"
        mock_signal.summary = "Test summary"
        mock_signal.source_name = "Test Source"
        mock_signal.source_url = None
        mock_signal.risk_level = MacroRiskLevel.STABLE
        mock_signal.status = MacroSignalStatus.ACTIVE
        mock_signal.effective_date = datetime.now(tz=UTC).date()
        mock_signal.expiry_date = datetime.now(tz=UTC).date() + timedelta(days=30)
        mock_signal.created_by = admin_user.id
        mock_signal.created_at = datetime.now(tz=UTC)

        try:
            client = TestClient(app, raise_server_exceptions=False)

            with patch("app.services.macro_service.macro_signal_repository") as mock_repo:
                mock_repo.get_by_id.return_value = mock_signal

                def archive_side_effect(session, signal, new_status):
                    signal.status = new_status
                    return signal

                mock_repo.update_status.side_effect = archive_side_effect

                response = client.post(f"/api/v1/admin/macro/signals/{signal_id}/archive")

            assert response.status_code == 200
            assert response.json()["status"] == "ARCHIVED"

        finally:
            app.dependency_overrides.clear()

    def test_activate_missing_signal_returns_404(
        self, app: FastAPI, admin_user: CurrentUser
    ) -> None:
        """Admin POST activate for missing signal returns 404."""
        from app.api.v1.dependencies import get_current_user, get_db_session

        app.dependency_overrides[get_current_user] = override_auth(admin_user)

        mock_session = MagicMock()

        def mock_get_db():
            yield mock_session

        app.dependency_overrides[get_db_session] = mock_get_db

        try:
            client = TestClient(app, raise_server_exceptions=False)

            with patch("app.services.macro_service.macro_signal_repository") as mock_repo:
                mock_repo.get_by_id.return_value = None

                response = client.post(f"/api/v1/admin/macro/signals/{uuid.uuid4()}/activate")

            assert response.status_code == 404

        finally:
            app.dependency_overrides.clear()
