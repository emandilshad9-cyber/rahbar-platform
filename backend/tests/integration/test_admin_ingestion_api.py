"""Integration tests for admin ingestion API."""

from __future__ import annotations

import io
import uuid
from unittest.mock import MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.enums import DocumentStatus, SourceType, UserRole
from app.main import create_app
from app.schemas.auth import CurrentUser


@pytest.fixture
def test_settings(tmp_path) -> Settings:
    """Create test settings with temporary staging directory."""
    staging_dir = tmp_path / "staging"
    staging_dir.mkdir()

    return Settings(
        APP_ENV="test",
        DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
        FIREBASE_PROJECT_ID="test-project",
        INGESTION_STAGING_DIR=str(staging_dir),
        INGESTION_MAX_FILE_SIZE_MB=10,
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
        response = client.get("/api/v1/admin/ingestion/documents")
        assert response.status_code == 401

    def test_non_admin_user_returns_403(self, app, regular_user):
        """Non-admin users should receive 403 Forbidden."""
        from app.api.v1.dependencies import get_current_user

        app.dependency_overrides[get_current_user] = override_auth(regular_user)

        try:
            client = TestClient(app, raise_server_exceptions=False)
            response = client.get("/api/v1/admin/ingestion/documents")
            assert response.status_code == 403
        finally:
            app.dependency_overrides.clear()


class TestBodySizeMiddleware:
    """Test body size limit middleware behavior."""

    def test_normal_route_rejects_over_1mb(self, app, admin_user):
        """Normal routes should reject bodies over 1 MB."""
        from app.api.v1.dependencies import get_current_user

        app.dependency_overrides[get_current_user] = override_auth(admin_user)

        try:
            client = TestClient(app, raise_server_exceptions=False)

            large_body = {"data": "x" * (2 * 1024 * 1024)}

            response = client.post(
                "/api/v1/admin/ingestion/documents/00000000-0000-0000-0000-000000000000/commit",
                json=large_body,
            )

            assert response.status_code == 413
        finally:
            app.dependency_overrides.clear()

    def test_stage_endpoint_allows_larger_uploads(self, app, admin_user, test_settings):
        """Stage endpoint should allow uploads up to configured max file size."""
        from app.api.v1.dependencies import get_current_user, get_db_session

        app.dependency_overrides[get_current_user] = override_auth(admin_user)

        mock_session = MagicMock()
        mock_session.commit = MagicMock()
        mock_session.flush = MagicMock()

        def mock_get_db():
            yield mock_session

        app.dependency_overrides[get_db_session] = mock_get_db

        try:
            client = TestClient(app, raise_server_exceptions=False)

            file_content = b"Test content " * 100000

            with patch("app.services.ingestion_service.doc_repo") as mock_repo:
                mock_doc = MagicMock()
                mock_doc.id = uuid.uuid4()
                mock_doc.title = "Test"
                mock_doc.source_type = SourceType.SHARIAH_KB
                mock_doc.filename = "test.txt"
                mock_doc.content_type = "text/plain"
                mock_doc.file_hash = "abc123"
                mock_doc.status = DocumentStatus.STAGED
                mock_doc.created_at = "2024-01-01T00:00:00Z"

                mock_repo.get_document_by_hash.return_value = None
                mock_repo.create_staged_document.return_value = mock_doc
                mock_repo.create_ingestion_log.return_value = MagicMock()

                response = client.post(
                    "/api/v1/admin/ingestion/stage",
                    data={
                        "title": "Test Document",
                        "source_type": "SHARIAH_KB",
                    },
                    files={
                        "file": ("test.txt", io.BytesIO(file_content), "text/plain"),
                    },
                )

            assert response.status_code != 413

        finally:
            app.dependency_overrides.clear()


class TestStageEndpoint:
    """Test document staging endpoint."""

    def test_stage_validates_file_extension(self, app, admin_user):
        """Staging should reject files with disallowed extensions."""
        from app.api.v1.dependencies import get_current_user, get_db_session

        app.dependency_overrides[get_current_user] = override_auth(admin_user)

        mock_session = MagicMock()

        def mock_get_db():
            yield mock_session

        app.dependency_overrides[get_db_session] = mock_get_db

        try:
            client = TestClient(app, raise_server_exceptions=False)

            response = client.post(
                "/api/v1/admin/ingestion/stage",
                data={
                    "title": "Malware",
                    "source_type": "SHARIAH_KB",
                },
                files={
                    "file": ("malware.exe", io.BytesIO(b"bad content"), "application/octet-stream"),
                },
            )

            assert response.status_code == 422
            error_data = response.json()
            message = error_data.get("error", {}).get("message", "")
            assert "extension" in message.lower()
        finally:
            app.dependency_overrides.clear()

    def test_stage_txt_document_success(self, app, admin_user):
        """Successfully staging a text document."""
        from app.api.v1.dependencies import get_current_user, get_db_session

        app.dependency_overrides[get_current_user] = override_auth(admin_user)

        mock_session = MagicMock()
        mock_session.commit = MagicMock()
        mock_session.flush = MagicMock()

        def mock_get_db():
            yield mock_session

        app.dependency_overrides[get_db_session] = mock_get_db

        try:
            client = TestClient(app, raise_server_exceptions=False)

            with patch("app.services.ingestion_service.doc_repo") as mock_repo:
                mock_doc = MagicMock()
                mock_doc.id = uuid.uuid4()
                mock_doc.title = "Gold Trading Rules"
                mock_doc.source_type = SourceType.SHARIAH_KB
                mock_doc.filename = "rules.txt"
                mock_doc.content_type = "text/plain"
                mock_doc.file_hash = "abc123"
                mock_doc.status = DocumentStatus.STAGED
                mock_doc.created_at = "2024-01-01T00:00:00Z"

                mock_repo.get_document_by_hash.return_value = None
                mock_repo.create_staged_document.return_value = mock_doc
                mock_repo.create_ingestion_log.return_value = MagicMock()

                response = client.post(
                    "/api/v1/admin/ingestion/stage",
                    data={
                        "title": "Gold Trading Rules",
                        "source_type": "SHARIAH_KB",
                    },
                    files={
                        "file": (
                            "rules.txt",
                            io.BytesIO(b"Gold trading is permissible."),
                            "text/plain",
                        ),
                    },
                )

            assert response.status_code == 201
            data = response.json()
            assert data["title"] == "Gold Trading Rules"
            assert data["status"] == "STAGED"
        finally:
            app.dependency_overrides.clear()


class TestCommitEndpoint:
    """Test document commit endpoint."""

    def test_commit_requires_staged_status(self, app, admin_user):
        """Commit should reject documents not in STAGED status."""
        from app.api.v1.dependencies import (
            get_current_user,
            get_db_session,
            get_embedding_adapter,
            get_vector_store,
        )

        app.dependency_overrides[get_current_user] = override_auth(admin_user)

        mock_session = MagicMock()

        def mock_get_db():
            yield mock_session

        app.dependency_overrides[get_db_session] = mock_get_db
        app.dependency_overrides[get_embedding_adapter] = lambda: MagicMock()
        app.dependency_overrides[get_vector_store] = lambda: MagicMock()

        try:
            client = TestClient(app, raise_server_exceptions=False)
            doc_id = uuid.uuid4()

            with patch("app.services.ingestion_service.doc_repo") as mock_repo:
                mock_doc = MagicMock()
                mock_doc.status = DocumentStatus.ACTIVE

                mock_repo.get_document_by_id.return_value = mock_doc

                response = client.post(
                    f"/api/v1/admin/ingestion/documents/{doc_id}/commit",
                    json={"mode": "REPLACE"},
                )

            assert response.status_code == 409
        finally:
            app.dependency_overrides.clear()


class TestRollbackEndpoint:
    """Test document rollback endpoint."""

    def test_rollback_works_without_body(self, app, admin_user):
        """Rollback should work with no request body."""
        from app.api.v1.dependencies import get_current_user, get_db_session, get_vector_store

        app.dependency_overrides[get_current_user] = override_auth(admin_user)

        mock_session = MagicMock()
        mock_session.commit = MagicMock()

        def mock_get_db():
            yield mock_session

        app.dependency_overrides[get_db_session] = mock_get_db
        app.dependency_overrides[get_vector_store] = lambda: MagicMock()

        try:
            client = TestClient(app, raise_server_exceptions=False)
            doc_id = uuid.uuid4()

            with patch("app.services.ingestion_service.doc_repo") as mock_repo:
                mock_doc = MagicMock()
                mock_doc.id = doc_id
                mock_doc.title = "Test Doc"
                mock_doc.source_type = SourceType.SHARIAH_KB
                mock_doc.status = DocumentStatus.SUPERSEDED
                mock_doc.is_active = False
                mock_doc.version_number = 1
                mock_doc.activated_at = None

                mock_repo.get_document_by_id.return_value = mock_doc
                mock_repo.get_active_documents_by_source_type.return_value = []

                response = client.post(
                    f"/api/v1/admin/ingestion/documents/{doc_id}/rollback",
                )

            assert response.status_code == 200
        finally:
            app.dependency_overrides.clear()

    def test_rollback_requires_superseded_status(self, app, admin_user):
        """Rollback should reject documents not in SUPERSEDED status."""
        from app.api.v1.dependencies import get_current_user, get_db_session, get_vector_store

        app.dependency_overrides[get_current_user] = override_auth(admin_user)

        mock_session = MagicMock()

        def mock_get_db():
            yield mock_session

        app.dependency_overrides[get_db_session] = mock_get_db
        app.dependency_overrides[get_vector_store] = lambda: MagicMock()

        try:
            client = TestClient(app, raise_server_exceptions=False)
            doc_id = uuid.uuid4()

            with patch("app.services.ingestion_service.doc_repo") as mock_repo:
                mock_doc = MagicMock()
                mock_doc.status = DocumentStatus.ACTIVE

                mock_repo.get_document_by_id.return_value = mock_doc

                response = client.post(
                    f"/api/v1/admin/ingestion/documents/{doc_id}/rollback",
                )

            assert response.status_code == 409
        finally:
            app.dependency_overrides.clear()


class TestDeleteEndpoint:
    """Test document delete endpoint."""

    def test_delete_requires_staged_status(self, app, admin_user):
        """Delete should reject documents not in STAGED status."""
        from app.api.v1.dependencies import get_current_user, get_db_session

        app.dependency_overrides[get_current_user] = override_auth(admin_user)

        mock_session = MagicMock()

        def mock_get_db():
            yield mock_session

        app.dependency_overrides[get_db_session] = mock_get_db

        try:
            client = TestClient(app, raise_server_exceptions=False)
            doc_id = uuid.uuid4()

            with patch("app.services.ingestion_service.doc_repo") as mock_repo:
                mock_doc = MagicMock()
                mock_doc.status = DocumentStatus.ACTIVE

                mock_repo.get_document_by_id.return_value = mock_doc

                response = client.delete(
                    f"/api/v1/admin/ingestion/documents/{doc_id}",
                )

            assert response.status_code == 409
        finally:
            app.dependency_overrides.clear()

    def test_delete_staged_document_success(self, app, admin_user):
        """Successfully deleting a staged document."""
        from app.api.v1.dependencies import get_current_user, get_db_session

        app.dependency_overrides[get_current_user] = override_auth(admin_user)

        mock_session = MagicMock()
        mock_session.commit = MagicMock()

        def mock_get_db():
            yield mock_session

        app.dependency_overrides[get_db_session] = mock_get_db

        try:
            client = TestClient(app, raise_server_exceptions=False)
            doc_id = uuid.uuid4()

            with patch("app.services.ingestion_service.doc_repo") as mock_repo:
                mock_doc = MagicMock()
                mock_doc.id = doc_id
                mock_doc.title = "Test"
                mock_doc.filename = "test.txt"
                mock_doc.source_type = SourceType.SHARIAH_KB
                mock_doc.file_hash = "abc123"
                mock_doc.content_type = "text/plain"
                mock_doc.status = DocumentStatus.STAGED
                mock_doc.staged_content_path = None

                mock_repo.get_document_by_id.return_value = mock_doc
                mock_repo.create_ingestion_log.return_value = MagicMock()
                mock_repo.delete_document.return_value = True

                response = client.delete(
                    f"/api/v1/admin/ingestion/documents/{doc_id}",
                )

            assert response.status_code == 200
            data = response.json()
            assert data["deleted"] is True
        finally:
            app.dependency_overrides.clear()


class TestListEndpoints:
    """Test list endpoints."""

    def test_list_documents_returns_paginated_results(self, app, admin_user):
        """List documents should return paginated results."""
        from app.api.v1.dependencies import get_current_user, get_db_session

        app.dependency_overrides[get_current_user] = override_auth(admin_user)

        mock_session = MagicMock()

        def mock_get_db():
            yield mock_session

        app.dependency_overrides[get_db_session] = mock_get_db

        try:
            client = TestClient(app, raise_server_exceptions=False)

            with patch("app.services.ingestion_service.doc_repo") as mock_repo:
                mock_repo.list_documents.return_value = ([], 0)

                response = client.get("/api/v1/admin/ingestion/documents")

            assert response.status_code == 200
            data = response.json()
            assert "documents" in data
            assert "total" in data
            assert "page" in data
            assert "page_size" in data
        finally:
            app.dependency_overrides.clear()

    def test_list_logs_returns_paginated_results(self, app, admin_user):
        """List logs should return paginated results."""
        from app.api.v1.dependencies import get_current_user, get_db_session

        app.dependency_overrides[get_current_user] = override_auth(admin_user)

        mock_session = MagicMock()

        def mock_get_db():
            yield mock_session

        app.dependency_overrides[get_db_session] = mock_get_db

        try:
            client = TestClient(app, raise_server_exceptions=False)

            with patch("app.services.ingestion_service.doc_repo") as mock_repo:
                mock_repo.list_ingestion_logs.return_value = ([], 0)

                response = client.get("/api/v1/admin/ingestion/logs")

            assert response.status_code == 200
            data = response.json()
            assert "logs" in data
            assert "total" in data
        finally:
            app.dependency_overrides.clear()


class TestValidationErrors:
    """Test validation error handling."""

    def test_stage_missing_title_returns_422(self, app, admin_user):
        """Staging without title should return 422."""
        from app.api.v1.dependencies import get_current_user, get_db_session

        app.dependency_overrides[get_current_user] = override_auth(admin_user)

        mock_session = MagicMock()

        def mock_get_db():
            yield mock_session

        app.dependency_overrides[get_db_session] = mock_get_db

        try:
            client = TestClient(app, raise_server_exceptions=False)

            response = client.post(
                "/api/v1/admin/ingestion/stage",
                data={
                    "source_type": "SHARIAH_KB",
                },
                files={
                    "file": ("test.txt", io.BytesIO(b"content"), "text/plain"),
                },
            )

            assert response.status_code == 422
        finally:
            app.dependency_overrides.clear()

    def test_commit_invalid_mode_returns_422(self, app, admin_user):
        """Commit with invalid mode should return 422."""
        from app.api.v1.dependencies import (
            get_current_user,
            get_db_session,
            get_embedding_adapter,
            get_vector_store,
        )

        app.dependency_overrides[get_current_user] = override_auth(admin_user)

        mock_session = MagicMock()

        def mock_get_db():
            yield mock_session

        app.dependency_overrides[get_db_session] = mock_get_db
        app.dependency_overrides[get_embedding_adapter] = lambda: MagicMock()
        app.dependency_overrides[get_vector_store] = lambda: MagicMock()

        try:
            client = TestClient(app, raise_server_exceptions=False)
            doc_id = uuid.uuid4()

            response = client.post(
                f"/api/v1/admin/ingestion/documents/{doc_id}/commit",
                json={"mode": "INVALID_MODE"},
            )

            assert response.status_code == 422
        finally:
            app.dependency_overrides.clear()
