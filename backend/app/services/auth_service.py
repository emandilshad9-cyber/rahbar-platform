"""Authentication service."""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.repositories import financial_profile_repository, user_repository
from app.schemas.auth import AuthSyncResponse, CurrentUser

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from app.core.security import VerifiedToken


def sync_user(session: Session, verified_token: VerifiedToken) -> AuthSyncResponse:
    """Upsert user from verified token and return sync response.

    Services own the transaction: this function commits.
    """
    user = user_repository.upsert_by_auth_uid(
        session,
        auth_uid=verified_token.uid,
        email=verified_token.email,
        full_name=verified_token.name,
    )

    has_profile = financial_profile_repository.get_by_user_id(session, user.id) is not None

    session.commit()

    return AuthSyncResponse(
        user_id=user.id,
        email=user.email,
        role=user.role,
        has_profile=has_profile,
    )


def get_current_user(session: Session, auth_uid: str) -> CurrentUser | None:
    """Look up user by auth_uid and return CurrentUser or None."""
    user = user_repository.get_by_auth_uid(session, auth_uid)
    if user is None:
        return None

    return CurrentUser(
        id=user.id,
        auth_uid=user.auth_uid,
        email=user.email,
        role=user.role,
    )
