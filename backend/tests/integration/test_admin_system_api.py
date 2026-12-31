"""Integration tests for admin system health API."""

from __future__ import annotations

import uuid
from unittest.mock import MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.enums import UserRole
from app.main import create_app
from app.repositories.shariah_vector_repository import VectorStoreError
from app.schemas.auth import CurrentUser


@pytest.fixture
def test_settings(tmp_path) -> Settings:
    """Create test settings with temporary directory."""
    chroma_dir = tmp_path / "chroma"
    chroma_dir.mkdir()

    return Settings(
        APP_ENV="test",
        DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
        FIREBASE_PROJECT_ID="test-project",
        CHROMA_PERSIST_DIR=str(chroma_dir),
    )


@pytest.fixture
def app(test_settings) -> FastAPI:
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


class TestAuthenticationAndRBAC:
    """Test authentication and role-based access control."""

    def test_unauthenticated_request_returns_401(self, app):
        """Unauthenticated requests should return 401."""
        client = TestClient(app, raise_server_exceptions=False)
        response = client.get("/api/v1/admin/system/health")
        assert response.status_code == 401

    def test_non_admin_user_returns_403(self, app, regular_user):
        """Non-admin users should receive 403 Forbidden."""
        from app.api.v1.dependencies import get_current_user

        app.dependency_overrides[get_current_user] = override_auth(regular_user)

        try:
            client = TestClient(app, raise_server_exceptions=False)
            response = client.get("/api/v1/admin/system/health")
            assert response.status_code == 403
        finally:
            app.dependency_overrides.clear()


class TestSystemHealthEndpoint:
    """Test system health endpoint functionality."""

    def test_health_ok_with_all_components_healthy(self, app, admin_user):
        """Admin gets 200 with ok status when all components healthy."""
        from app.api.v1.dependencies import get_current_user, get_db_session, get_vector_store

        app.dependency_overrides[get_current_user] = override_auth(admin_user)

        mock_session = MagicMock()

        def mock_get_db():
            yield mock_session

        app.dependency_overrides[get_db_session] = mock_get_db

        mock_vector_store = MagicMock()
        mock_vector_store.count.return_value = 42
        app.dependency_overrides[get_vector_store] = lambda: mock_vector_store

        try:
            client = TestClient(app, raise_server_exceptions=False)

            with (
                patch("app.services.admin_health_service.health_repository") as mock_health,
                patch("app.services.admin_health_service.user_repository") as mock_user,
                patch("app.services.admin_health_service.chat_session_repository") as mock_sess,
                patch("app.services.admin_health_service.chat_message_repository") as mock_msg,
                patch("app.services.admin_health_service.admin_document_repository") as mock_doc,
            ):
                mock_health.ping.return_value = True
                mock_user.count_all.return_value = 10
                mock_sess.count_all.return_value = 25
                mock_msg.count_all.return_value = 100
                mock_msg.count_by_audit_status.return_value = 5
                mock_doc.count_active_by_source_type.return_value = 3
                mock_doc.count_by_status.return_value = 2

                response = client.get("/api/v1/admin/system/health")

            assert response.status_code == 200
            data = response.json()

            assert data["overall_status"] == "ok"

            assert data["metrics"]["total_users"] == 10
            assert data["metrics"]["active_sessions"] == 25
            assert data["metrics"]["total_messages"] == 100
            assert data["metrics"]["pending_audits"] == 5
            assert data["metrics"]["knowledge_sources"] == 3
            assert data["metrics"]["draft_sources"] == 2

            assert len(data["components"]) == 2

            db_component = next(c for c in data["components"] if c["name"] == "database")
            assert db_component["status"] == "ok"
            assert "last_checked" in db_component
            assert "details" not in db_component

            vector_component = next(c for c in data["components"] if c["name"] == "vector_store")
            assert vector_component["status"] == "ok"
            assert "last_checked" in vector_component
            assert vector_component["details"]["chunk_count"] == 42
            assert "store_type" in vector_component["details"]

        finally:
            app.dependency_overrides.clear()

    def test_health_degraded_when_vector_store_fails(self, app, admin_user):
        """Admin gets 200 with degraded status when vector store fails."""
        from app.api.v1.dependencies import get_current_user, get_db_session, get_vector_store

        app.dependency_overrides[get_current_user] = override_auth(admin_user)

        mock_session = MagicMock()

        def mock_get_db():
            yield mock_session

        app.dependency_overrides[get_db_session] = mock_get_db

        mock_vector_store = MagicMock()
        mock_vector_store.count.side_effect = VectorStoreError("store unavailable")
        app.dependency_overrides[get_vector_store] = lambda: mock_vector_store

        try:
            client = TestClient(app, raise_server_exceptions=False)

            with (
                patch("app.services.admin_health_service.health_repository") as mock_health,
                patch("app.services.admin_health_service.user_repository") as mock_user,
                patch("app.services.admin_health_service.chat_session_repository") as mock_sess,
                patch("app.services.admin_health_service.chat_message_repository") as mock_msg,
                patch("app.services.admin_health_service.admin_document_repository") as mock_doc,
            ):
                mock_health.ping.return_value = True
                mock_user.count_all.return_value = 5
                mock_sess.count_all.return_value = 10
                mock_msg.count_all.return_value = 50
                mock_msg.count_by_audit_status.return_value = 3
                mock_doc.count_active_by_source_type.return_value = 1
                mock_doc.count_by_status.return_value = 0

                response = client.get("/api/v1/admin/system/health")

            assert response.status_code == 200
            data = response.json()

            assert data["overall_status"] == "degraded"

            assert data["metrics"]["total_users"] == 5
            assert data["metrics"]["active_sessions"] == 10
            assert data["metrics"]["total_messages"] == 50
            assert data["metrics"]["pending_audits"] == 3
            assert data["metrics"]["knowledge_sources"] == 1
            assert data["metrics"]["draft_sources"] == 0

            db_component = next(c for c in data["components"] if c["name"] == "database")
            assert db_component["status"] == "ok"

            vector_component = next(c for c in data["components"] if c["name"] == "vector_store")
            assert vector_component["status"] == "failed"
            assert vector_component["details"]["error_type"] == "VectorStoreError"

        finally:
            app.dependency_overrides.clear()

    def test_health_down_when_database_fails(self, app, admin_user):
        """Admin gets 200 with down status when database fails."""
        from app.api.v1.dependencies import get_current_user, get_db_session, get_vector_store

        app.dependency_overrides[get_current_user] = override_auth(admin_user)

        mock_session = MagicMock()

        def mock_get_db():
            yield mock_session

        app.dependency_overrides[get_db_session] = mock_get_db

        mock_vector_store = MagicMock()
        mock_vector_store.count.return_value = 10
        app.dependency_overrides[get_vector_store] = lambda: mock_vector_store

        try:
            client = TestClient(app, raise_server_exceptions=False)

            with (
                patch("app.services.admin_health_service.health_repository") as mock_health,
                patch("app.services.admin_health_service.user_repository") as mock_user,
                patch("app.services.admin_health_service.chat_session_repository") as mock_sess,
                patch("app.services.admin_health_service.chat_message_repository") as mock_msg,
                patch("app.services.admin_health_service.admin_document_repository") as mock_doc,
            ):
                mock_health.ping.return_value = False

                response = client.get("/api/v1/admin/system/health")

                mock_user.count_all.assert_not_called()
                mock_sess.count_all.assert_not_called()
                mock_msg.count_all.assert_not_called()
                mock_msg.count_by_audit_status.assert_not_called()
                mock_doc.count_active_by_source_type.assert_not_called()
                mock_doc.count_by_status.assert_not_called()

            assert response.status_code == 200
            data = response.json()

            assert data["overall_status"] == "down"

            assert data["metrics"]["total_users"] == 0
            assert data["metrics"]["active_sessions"] == 0
            assert data["metrics"]["total_messages"] == 0
            assert data["metrics"]["pending_audits"] == 0
            assert data["metrics"]["knowledge_sources"] == 0
            assert data["metrics"]["draft_sources"] == 0

            db_component = next(c for c in data["components"] if c["name"] == "database")
            assert db_component["status"] == "failed"

        finally:
            app.dependency_overrides.clear()
