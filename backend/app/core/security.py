"""Firebase ID token verification and security utilities."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

from app.core.errors import AppError, ErrorCode

if TYPE_CHECKING:
    from app.core.config import Settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class VerifiedToken:
    """Verified token data extracted from a Firebase ID token."""

    uid: str
    email: str | None
    name: str | None


class TokenVerifier(Protocol):
    """Protocol for token verification implementations."""

    def verify(self, token: str) -> VerifiedToken:
        """Verify a token and return the extracted data.

        Raises:
            AppError: With UNAUTHENTICATED for invalid tokens,
                     SERVICE_UNAVAILABLE for provider errors.
        """
        ...


class FirebaseTokenVerifier:
    """Firebase ID token verifier using firebase-admin SDK."""

    def __init__(self, project_id: str) -> None:
        """Initialize with Firebase project ID."""
        self._project_id = project_id

    def verify(self, token: str) -> VerifiedToken:
        """Verify a Firebase ID token."""
        import firebase_admin.auth
        import firebase_admin.exceptions
        from firebase_admin.auth import (
            CertificateFetchError,
            ExpiredIdTokenError,
            InvalidIdTokenError,
            RevokedIdTokenError,
        )

        try:
            decoded = firebase_admin.auth.verify_id_token(
                token,
                check_revoked=False,
                clock_skew_seconds=10,
            )

            # Validate decoded payload structure
            if not isinstance(decoded, dict):
                raise TypeError("decoded payload is not a dict")

            uid = decoded.get("uid")
            if not uid or not isinstance(uid, str):
                raise KeyError("uid missing or invalid")

            return VerifiedToken(
                uid=uid,
                email=decoded.get("email"),
                name=decoded.get("name"),
            )
        except ExpiredIdTokenError:
            logger.warning(
                "Token verification failed", extra={"error_class": "ExpiredIdTokenError"}
            )
            raise AppError(
                code=ErrorCode.UNAUTHENTICATED,
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            ) from None
        except RevokedIdTokenError:
            logger.warning(
                "Token verification failed", extra={"error_class": "RevokedIdTokenError"}
            )
            raise AppError(
                code=ErrorCode.UNAUTHENTICATED,
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            ) from None
        except InvalidIdTokenError as exc:
            logger.warning(
                "Token verification failed",
                extra={"error_class": "InvalidIdTokenError", "detail": str(exc)},
            )
            raise AppError(
                code=ErrorCode.UNAUTHENTICATED,
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            ) from None
        except ValueError:
            logger.warning("Token verification failed", extra={"error_class": "ValueError"})
            raise AppError(
                code=ErrorCode.UNAUTHENTICATED,
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            ) from None
        except (KeyError, TypeError) as exc:
            # Invalid payload structure (missing/invalid uid)
            logger.warning("Token verification failed", extra={"error_class": type(exc).__name__})
            raise AppError(
                code=ErrorCode.UNAUTHENTICATED,
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            ) from None
        except CertificateFetchError:
            logger.warning(
                "Token verification failed", extra={"error_class": "CertificateFetchError"}
            )
            raise AppError(
                code=ErrorCode.SERVICE_UNAVAILABLE,
                status_code=503,
            ) from None
        except firebase_admin.exceptions.FirebaseError as exc:
            # Generic Firebase SDK error - provider failure, not 500
            logger.warning("Token verification failed", extra={"error_class": type(exc).__name__})
            raise AppError(
                code=ErrorCode.SERVICE_UNAVAILABLE,
                status_code=503,
            ) from None
        except Exception as exc:
            # Unexpected transport/provider error - fail to 503, never 500
            logger.warning("Token verification failed", extra={"error_class": type(exc).__name__})
            raise AppError(
                code=ErrorCode.SERVICE_UNAVAILABLE,
                status_code=503,
            ) from None


def build_token_verifier(settings: Settings) -> FirebaseTokenVerifier:
    """Build a FirebaseTokenVerifier from settings.

    Checks that the credentials file exists and initializes firebase-admin.
    This should only be called in development or production environments,
    never in test.
    """
    import firebase_admin
    from firebase_admin import credentials

    creds_path = settings.GOOGLE_APPLICATION_CREDENTIALS
    if not Path(creds_path).exists():
        msg = (
            f"Firebase service account file not found. "
            f"GOOGLE_APPLICATION_CREDENTIALS points to '{creds_path}' which does not exist. "
            f"Download the service account JSON from Firebase Console "
            f"and place it at the configured path."
        )
        raise RuntimeError(msg)

    os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = str(Path(creds_path).resolve())

    if not firebase_admin._apps:
        cred = credentials.Certificate(creds_path)
        firebase_admin.initialize_app(cred, {"projectId": settings.FIREBASE_PROJECT_ID})

    return FirebaseTokenVerifier(project_id=settings.FIREBASE_PROJECT_ID)
