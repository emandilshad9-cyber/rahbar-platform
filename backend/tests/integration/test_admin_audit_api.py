"""Integration tests for admin audit API."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.enums import AuditStatus, MessageSender, UserRole
from app.main import create_app
from app.models.chat_message import ChatMessage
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


def make_mock_message(
    sender: MessageSender = MessageSender.AI,
    retrieved_sources: dict[str, Any] | None = None,
    guard_flags: dict[str, Any] | None = None,
    audit_status: AuditStatus = AuditStatus.PENDING,
    reviewer_notes: str | None = None,
) -> ChatMessage:
    """Create a mock ChatMessage for testing."""
    msg = MagicMock(spec=ChatMessage)
    msg.id = uuid.uuid4()
    msg.session_id = uuid.uuid4()
    msg.sender = sender
    msg.content = "Test message content"
    msg.audit_status = audit_status
    msg.reviewer_notes = reviewer_notes
    msg.retrieved_sources = retrieved_sources
    msg.guard_flags = guard_flags
    msg.created_at = datetime.now(tz=UTC)
    return msg


class TestAuthenticationAndRBAC:
    """Test authentication and role-based access control."""

    def test_unauthenticated_get_returns_401(self, app: FastAPI) -> None:
        """Unauthenticated GET requests should return 401."""
        client = TestClient(app, raise_server_exceptions=False)
        response = client.get("/api/v1/admin/audit/messages")
        assert response.status_code == 401

    def test_unauthenticated_patch_returns_401(self, app: FastAPI) -> None:
        """Unauthenticated PATCH requests should return 401."""
        client = TestClient(app, raise_server_exceptions=False)
        response = client.patch(
            f"/api/v1/admin/audit/messages/{uuid.uuid4()}",
            json={"audit_status": "VERIFIED_COMPLIANT"},
        )
        assert response.status_code == 401

    def test_non_admin_get_returns_403(self, app: FastAPI, regular_user: CurrentUser) -> None:
        """Non-admin users should receive 403 Forbidden on GET."""
        from app.api.v1.dependencies import get_current_user

        app.dependency_overrides[get_current_user] = override_auth(regular_user)

        try:
            client = TestClient(app, raise_server_exceptions=False)
            response = client.get("/api/v1/admin/audit/messages")
            assert response.status_code == 403
        finally:
            app.dependency_overrides.clear()

    def test_non_admin_patch_returns_403(self, app: FastAPI, regular_user: CurrentUser) -> None:
        """Non-admin users should receive 403 Forbidden on PATCH."""
        from app.api.v1.dependencies import get_current_user

        app.dependency_overrides[get_current_user] = override_auth(regular_user)

        try:
            client = TestClient(app, raise_server_exceptions=False)
            response = client.patch(
                f"/api/v1/admin/audit/messages/{uuid.uuid4()}",
                json={"audit_status": "VERIFIED_COMPLIANT"},
            )
            assert response.status_code == 403
        finally:
            app.dependency_overrides.clear()


class TestListAuditMessages:
    """Test GET /admin/audit/messages endpoint."""

    def test_admin_get_returns_200_with_correct_shape(
        self, app: FastAPI, admin_user: CurrentUser
    ) -> None:
        """Admin gets 200 with correct response shape."""
        from app.api.v1.dependencies import get_current_user, get_db_session

        app.dependency_overrides[get_current_user] = override_auth(admin_user)

        mock_session = MagicMock()

        def mock_get_db():
            yield mock_session

        app.dependency_overrides[get_db_session] = mock_get_db

        mock_msg = make_mock_message(
            sender=MessageSender.AI,
            retrieved_sources={
                "chunks": [
                    {
                        "chunk_id": "chunk-1",
                        "source_title": "AAOIFI Standard 57",
                        "standard_reference": "SS-57",
                        "section": "Section 3.1",
                        "similarity": "0.85",
                        "review_status": "DRAFT",
                    }
                ]
            },
            guard_flags={"flags": ["FLAG_A", "FLAG_B"]},
        )
        user_email = "testuser@example.com"

        try:
            client = TestClient(app, raise_server_exceptions=False)

            with patch("app.services.admin_audit_service.chat_message_repository") as mock_repo:
                mock_repo.list_for_audit.return_value = ([(mock_msg, user_email)], 1)

                response = client.get("/api/v1/admin/audit/messages")

            assert response.status_code == 200
            data = response.json()

            assert "items" in data
            assert "total" in data
            assert "limit" in data
            assert "offset" in data
            assert data["total"] == 1
            assert data["limit"] == 20
            assert data["offset"] == 0

            item = data["items"][0]
            assert item["message_id"] == str(mock_msg.id)
            assert item["session_id"] == str(mock_msg.session_id)
            assert item["sender"] == "ASSISTANT"
            assert item["content"] == "Test message content"
            assert item["audit_status"] == "PENDING"
            assert item["user_email"] == "testuser@example.com"
            assert len(item["cited_sources"]) == 1
            assert item["cited_sources"][0]["chunk_id"] == "chunk-1"
            assert item["cited_sources"][0]["snippet"] == ""
            assert item["cited_sources"][0]["shariah_certified"] is False
            assert item["guard_flags"] == ["FLAG_A", "FLAG_B"]

        finally:
            app.dependency_overrides.clear()

    def test_admin_get_with_query_params(self, app: FastAPI, admin_user: CurrentUser) -> None:
        """Admin GET forwards exact params to repo and echoes limit/offset."""
        from app.api.v1.dependencies import get_current_user, get_db_session

        app.dependency_overrides[get_current_user] = override_auth(admin_user)

        mock_session = MagicMock()

        def mock_get_db():
            yield mock_session

        app.dependency_overrides[get_db_session] = mock_get_db

        try:
            client = TestClient(app, raise_server_exceptions=False)

            with patch("app.services.admin_audit_service.chat_message_repository") as mock_repo:
                mock_repo.list_for_audit.return_value = ([], 0)

                response = client.get(
                    "/api/v1/admin/audit/messages?limit=5&offset=10&status=PENDING"
                )

            assert response.status_code == 200
            data = response.json()
            assert data["limit"] == 5
            assert data["offset"] == 10

            mock_repo.list_for_audit.assert_called_once_with(
                mock_session, limit=5, offset=10, audit_status=AuditStatus.PENDING
            )

        finally:
            app.dependency_overrides.clear()

    def test_admin_get_invalid_status_returns_422(
        self, app: FastAPI, admin_user: CurrentUser
    ) -> None:
        """Admin GET with invalid status returns 422."""
        from app.api.v1.dependencies import get_current_user, get_db_session

        app.dependency_overrides[get_current_user] = override_auth(admin_user)

        mock_session = MagicMock()

        def mock_get_db():
            yield mock_session

        app.dependency_overrides[get_db_session] = mock_get_db

        try:
            client = TestClient(app, raise_server_exceptions=False)
            response = client.get("/api/v1/admin/audit/messages?status=INVALID")
            assert response.status_code == 422
        finally:
            app.dependency_overrides.clear()

    def test_admin_get_nullable_user_email(self, app: FastAPI, admin_user: CurrentUser) -> None:
        """Admin GET handles nullable user_email."""
        from app.api.v1.dependencies import get_current_user, get_db_session

        app.dependency_overrides[get_current_user] = override_auth(admin_user)

        mock_session = MagicMock()

        def mock_get_db():
            yield mock_session

        app.dependency_overrides[get_db_session] = mock_get_db

        mock_msg = make_mock_message()

        try:
            client = TestClient(app, raise_server_exceptions=False)

            with patch("app.services.admin_audit_service.chat_message_repository") as mock_repo:
                mock_repo.list_for_audit.return_value = ([(mock_msg, None)], 1)

                response = client.get("/api/v1/admin/audit/messages")

            assert response.status_code == 200
            data = response.json()
            assert data["items"][0]["user_email"] is None

        finally:
            app.dependency_overrides.clear()


class TestUpdateAuditStatus:
    """Test PATCH /admin/audit/messages/{message_id} endpoint."""

    def test_admin_patch_with_notes_returns_200(
        self, app: FastAPI, admin_user: CurrentUser
    ) -> None:
        """Admin PATCH with audit_status and reviewer_notes returns 200 null."""
        from app.api.v1.dependencies import get_current_user, get_db_session

        app.dependency_overrides[get_current_user] = override_auth(admin_user)

        mock_session = MagicMock()

        def mock_get_db():
            yield mock_session

        app.dependency_overrides[get_db_session] = mock_get_db

        message_id = uuid.uuid4()
        mock_msg = make_mock_message()

        try:
            client = TestClient(app, raise_server_exceptions=False)

            with patch("app.services.admin_audit_service.chat_message_repository") as mock_repo:
                mock_repo.update_audit_status.return_value = mock_msg

                response = client.patch(
                    f"/api/v1/admin/audit/messages/{message_id}",
                    json={
                        "audit_status": "VERIFIED_COMPLIANT",
                        "reviewer_notes": "Looks good",
                    },
                )

            assert response.status_code == 200
            assert response.json() is None

            mock_repo.update_audit_status.assert_called_once()
            call_kwargs = mock_repo.update_audit_status.call_args.kwargs
            assert call_kwargs["message_id"] == message_id
            assert call_kwargs["audit_status"] == AuditStatus.VERIFIED_COMPLIANT
            assert call_kwargs["reviewer_notes"] == "Looks good"
            assert call_kwargs["update_notes"] is True

            mock_session.commit.assert_called_once()

        finally:
            app.dependency_overrides.clear()

    def test_admin_patch_omitting_notes_sets_update_notes_false(
        self, app: FastAPI, admin_user: CurrentUser
    ) -> None:
        """Admin PATCH omitting reviewer_notes sets update_notes=False."""
        from app.api.v1.dependencies import get_current_user, get_db_session

        app.dependency_overrides[get_current_user] = override_auth(admin_user)

        mock_session = MagicMock()

        def mock_get_db():
            yield mock_session

        app.dependency_overrides[get_db_session] = mock_get_db

        message_id = uuid.uuid4()
        mock_msg = make_mock_message()

        try:
            client = TestClient(app, raise_server_exceptions=False)

            with patch("app.services.admin_audit_service.chat_message_repository") as mock_repo:
                mock_repo.update_audit_status.return_value = mock_msg

                response = client.patch(
                    f"/api/v1/admin/audit/messages/{message_id}",
                    json={"audit_status": "NEEDS_REFINEMENT"},
                )

            assert response.status_code == 200

            call_kwargs = mock_repo.update_audit_status.call_args.kwargs
            assert call_kwargs["update_notes"] is False

        finally:
            app.dependency_overrides.clear()

    def test_admin_patch_invalid_status_returns_422(
        self, app: FastAPI, admin_user: CurrentUser
    ) -> None:
        """Admin PATCH with invalid status returns 422."""
        from app.api.v1.dependencies import get_current_user, get_db_session

        app.dependency_overrides[get_current_user] = override_auth(admin_user)

        mock_session = MagicMock()

        def mock_get_db():
            yield mock_session

        app.dependency_overrides[get_db_session] = mock_get_db

        try:
            client = TestClient(app, raise_server_exceptions=False)
            response = client.patch(
                f"/api/v1/admin/audit/messages/{uuid.uuid4()}",
                json={"audit_status": "INVALID_STATUS"},
            )
            assert response.status_code == 422
        finally:
            app.dependency_overrides.clear()

    def test_admin_patch_missing_message_returns_404(
        self, app: FastAPI, admin_user: CurrentUser
    ) -> None:
        """Admin PATCH for missing message returns 404."""
        from app.api.v1.dependencies import get_current_user, get_db_session

        app.dependency_overrides[get_current_user] = override_auth(admin_user)

        mock_session = MagicMock()

        def mock_get_db():
            yield mock_session

        app.dependency_overrides[get_db_session] = mock_get_db

        try:
            client = TestClient(app, raise_server_exceptions=False)

            with patch("app.services.admin_audit_service.chat_message_repository") as mock_repo:
                mock_repo.update_audit_status.return_value = None

                response = client.patch(
                    f"/api/v1/admin/audit/messages/{uuid.uuid4()}",
                    json={"audit_status": "VERIFIED_COMPLIANT"},
                )

            assert response.status_code == 404
            data = response.json()
            assert data["error"]["code"] == "NOT_FOUND"

        finally:
            app.dependency_overrides.clear()
