"""Unit tests for security module."""

from __future__ import annotations

import logging
from unittest.mock import patch

import pytest

from app.core.errors import AppError, ErrorCode
from app.core.security import (
    FirebaseTokenVerifier,
    VerifiedToken,
    build_token_verifier,
)


class TestFirebaseTokenVerifier:
    """Tests for FirebaseTokenVerifier."""

    def test_verify_success(self) -> None:
        """Successful verification returns VerifiedToken."""
        verifier = FirebaseTokenVerifier(project_id="test-project")

        mock_decoded = {
            "uid": "user123",
            "email": "test@example.com",
            "name": "Test User",
        }

        with patch("firebase_admin.auth.verify_id_token", return_value=mock_decoded):
            result = verifier.verify("valid-token")

        assert isinstance(result, VerifiedToken)
        assert result.uid == "user123"
        assert result.email == "test@example.com"
        assert result.name == "Test User"

    def test_verify_success_without_email(self) -> None:
        """Token without email field works."""
        verifier = FirebaseTokenVerifier(project_id="test-project")

        mock_decoded = {
            "uid": "user123",
        }

        with patch("firebase_admin.auth.verify_id_token", return_value=mock_decoded):
            result = verifier.verify("valid-token")

        assert result.uid == "user123"
        assert result.email is None
        assert result.name is None

    def test_verify_expired_token_returns_401(self) -> None:
        """ExpiredIdTokenError raises AppError with UNAUTHENTICATED."""
        from firebase_admin.auth import ExpiredIdTokenError

        verifier = FirebaseTokenVerifier(project_id="test-project")

        with patch(
            "firebase_admin.auth.verify_id_token",
            side_effect=ExpiredIdTokenError("Token expired", cause=None),
        ):
            with pytest.raises(AppError) as exc_info:
                verifier.verify("expired-token")

        assert exc_info.value.code == ErrorCode.UNAUTHENTICATED
        assert exc_info.value.status_code == 401
        assert exc_info.value.headers.get("WWW-Authenticate") == "Bearer"
        assert "expired-token" not in str(exc_info.value.message)

    def test_verify_invalid_token_returns_401(self) -> None:
        """InvalidIdTokenError raises AppError with UNAUTHENTICATED."""
        from firebase_admin.auth import InvalidIdTokenError

        verifier = FirebaseTokenVerifier(project_id="test-project")

        with patch(
            "firebase_admin.auth.verify_id_token",
            side_effect=InvalidIdTokenError("Invalid token"),
        ):
            with pytest.raises(AppError) as exc_info:
                verifier.verify("invalid-token")

        assert exc_info.value.code == ErrorCode.UNAUTHENTICATED
        assert exc_info.value.status_code == 401
        assert "invalid-token" not in str(exc_info.value.message)
        assert "Invalid token" not in str(exc_info.value.message)

    def test_verify_revoked_token_returns_401(self) -> None:
        """RevokedIdTokenError raises AppError with UNAUTHENTICATED."""
        from firebase_admin.auth import RevokedIdTokenError

        verifier = FirebaseTokenVerifier(project_id="test-project")

        with patch(
            "firebase_admin.auth.verify_id_token",
            side_effect=RevokedIdTokenError("Token revoked"),
        ):
            with pytest.raises(AppError) as exc_info:
                verifier.verify("revoked-token")

        assert exc_info.value.code == ErrorCode.UNAUTHENTICATED
        assert exc_info.value.status_code == 401

    def test_verify_malformed_value_error_returns_401(self) -> None:
        """ValueError from malformed token raises AppError with UNAUTHENTICATED."""
        verifier = FirebaseTokenVerifier(project_id="test-project")

        with patch(
            "firebase_admin.auth.verify_id_token",
            side_effect=ValueError("Malformed JWT"),
        ):
            with pytest.raises(AppError) as exc_info:
                verifier.verify("malformed-token")

        assert exc_info.value.code == ErrorCode.UNAUTHENTICATED
        assert exc_info.value.status_code == 401
        assert "Malformed JWT" not in str(exc_info.value.message)

    def test_verify_certificate_fetch_error_returns_503(self) -> None:
        """CertificateFetchError raises AppError with SERVICE_UNAVAILABLE."""
        from firebase_admin.auth import CertificateFetchError

        verifier = FirebaseTokenVerifier(project_id="test-project")

        with patch(
            "firebase_admin.auth.verify_id_token",
            side_effect=CertificateFetchError("Cannot fetch keys", cause=None),
        ):
            with pytest.raises(AppError) as exc_info:
                verifier.verify("valid-token")

        assert exc_info.value.code == ErrorCode.SERVICE_UNAVAILABLE
        assert exc_info.value.status_code == 503
        assert "Cannot fetch keys" not in str(exc_info.value.message)

    def test_verify_missing_uid_returns_401(self) -> None:
        """Missing uid in decoded payload raises AppError with UNAUTHENTICATED."""
        verifier = FirebaseTokenVerifier(project_id="test-project")

        # Decoded payload with missing uid
        mock_decoded = {
            "email": "test@example.com",
            "name": "Test User",
        }

        with patch("firebase_admin.auth.verify_id_token", return_value=mock_decoded):
            with pytest.raises(AppError) as exc_info:
                verifier.verify("token-without-uid")

        assert exc_info.value.code == ErrorCode.UNAUTHENTICATED
        assert exc_info.value.status_code == 401

    def test_verify_empty_uid_returns_401(self) -> None:
        """Empty uid in decoded payload raises AppError with UNAUTHENTICATED."""
        verifier = FirebaseTokenVerifier(project_id="test-project")

        mock_decoded = {
            "uid": "",
            "email": "test@example.com",
        }

        with patch("firebase_admin.auth.verify_id_token", return_value=mock_decoded):
            with pytest.raises(AppError) as exc_info:
                verifier.verify("token-with-empty-uid")

        assert exc_info.value.code == ErrorCode.UNAUTHENTICATED
        assert exc_info.value.status_code == 401

    def test_verify_non_dict_decoded_returns_401(self) -> None:
        """Non-dict decoded payload raises AppError with UNAUTHENTICATED."""
        verifier = FirebaseTokenVerifier(project_id="test-project")

        with patch("firebase_admin.auth.verify_id_token", return_value="not-a-dict"):
            with pytest.raises(AppError) as exc_info:
                verifier.verify("token-with-bad-payload")

        assert exc_info.value.code == ErrorCode.UNAUTHENTICATED
        assert exc_info.value.status_code == 401

    def test_verify_generic_firebase_error_returns_503(self) -> None:
        """Generic FirebaseError raises AppError with SERVICE_UNAVAILABLE, never 500."""
        import firebase_admin.exceptions

        verifier = FirebaseTokenVerifier(project_id="test-project")

        with patch(
            "firebase_admin.auth.verify_id_token",
            side_effect=firebase_admin.exceptions.FirebaseError(
                code="UNAVAILABLE", message="Service unavailable"
            ),
        ):
            with pytest.raises(AppError) as exc_info:
                verifier.verify("valid-token")

        assert exc_info.value.code == ErrorCode.SERVICE_UNAVAILABLE
        assert exc_info.value.status_code == 503
        assert "Service unavailable" not in str(exc_info.value.message)

    def test_verify_transport_oserror_returns_503(self) -> None:
        """Transport OSError raises AppError with SERVICE_UNAVAILABLE, never 500."""
        verifier = FirebaseTokenVerifier(project_id="test-project")

        with patch(
            "firebase_admin.auth.verify_id_token",
            side_effect=OSError("Network unreachable"),
        ):
            with pytest.raises(AppError) as exc_info:
                verifier.verify("valid-token")

        assert exc_info.value.code == ErrorCode.SERVICE_UNAVAILABLE
        assert exc_info.value.status_code == 503
        assert "Network unreachable" not in str(exc_info.value.message)

    def test_verify_logs_error_class_not_token(self, caplog) -> None:
        """Failed verification logs error_class but never the raw Bearer token."""
        from firebase_admin.auth import InvalidIdTokenError

        verifier = FirebaseTokenVerifier(project_id="test-project")
        raw_bearer_value = "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9.test.signature"

        with caplog.at_level(logging.WARNING, logger="app.core.security"):
            with patch(
                "firebase_admin.auth.verify_id_token",
                side_effect=InvalidIdTokenError("Invalid token"),
            ):
                with pytest.raises(AppError):
                    verifier.verify(raw_bearer_value)

        # Check log output
        assert len(caplog.records) == 1
        log_record = caplog.records[0]
        assert log_record.levelname == "WARNING"
        assert "error_class" in log_record.__dict__
        assert log_record.__dict__["error_class"] == "InvalidIdTokenError"
        # Token must never appear in logs
        assert raw_bearer_value not in caplog.text
        assert "Invalid token" not in caplog.text


class TestBuildTokenVerifier:
    """Tests for build_token_verifier function."""

    def test_missing_credentials_file_raises_error(self, settings_factory, tmp_path) -> None:
        """Missing credentials file raises RuntimeError with clear message."""
        nonexistent_path = str(tmp_path / "nonexistent.json")
        settings = settings_factory(
            APP_ENV="development",
            DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
            FIREBASE_PROJECT_ID="test-project",
            GOOGLE_APPLICATION_CREDENTIALS=nonexistent_path,
        )

        with pytest.raises(RuntimeError) as exc_info:
            build_token_verifier(settings)

        error_msg = str(exc_info.value)
        assert "GOOGLE_APPLICATION_CREDENTIALS" in error_msg
        assert nonexistent_path in error_msg
        assert "does not exist" in error_msg

    def test_build_verifier_in_test_env_not_called(self, settings_factory) -> None:
        """In APP_ENV=test, build_token_verifier should not be invoked by lifespan."""
        from unittest.mock import patch as mock_patch

        from fastapi.testclient import TestClient

        from app.main import create_app

        settings = settings_factory(
            APP_ENV="test",
            DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
            FIREBASE_PROJECT_ID="test-project",
        )

        with mock_patch("app.core.security.build_token_verifier") as mock_build:
            app = create_app(settings)
            with TestClient(app):
                pass  # Enter lifespan

            # Verify build_token_verifier was NOT called in test env
            mock_build.assert_not_called()

        # Verify token_verifier is not set
        assert getattr(app.state, "token_verifier", None) is None
