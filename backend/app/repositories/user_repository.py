"""User repository."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from app.models.user import User

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def create(session: Session, auth_uid: str, email: str | None, full_name: str | None) -> User:
    """Create a new user."""
    user = User(auth_uid=auth_uid, email=email, full_name=full_name)
    session.add(user)
    session.flush()
    return user


def get_by_id(session: Session, user_id: uuid.UUID) -> User | None:
    """Get user by ID."""
    return session.get(User, user_id)


def get_by_auth_uid(session: Session, auth_uid: str) -> User | None:
    """Get user by Firebase auth UID."""
    stmt = select(User).where(User.auth_uid == auth_uid)
    return session.scalar(stmt)


def upsert_by_auth_uid(
    session: Session,
    auth_uid: str,
    email: str | None,
    full_name: str | None,
) -> User:
    """Upsert user by auth_uid using INSERT ... ON CONFLICT.

    On conflict (existing auth_uid), updates only email and full_name.
    Never updates role or created_at.
    """
    stmt = (
        insert(User)
        .values(auth_uid=auth_uid, email=email, full_name=full_name)
        .on_conflict_do_update(
            index_elements=["auth_uid"],
            set_={"email": email, "full_name": full_name},
        )
        .returning(User)
    )
    result = session.execute(stmt)
    user = result.scalar_one()
    session.flush()
    return user


def delete(session: Session, user_id: uuid.UUID) -> bool:
    """Delete a user by ID."""
    user = session.get(User, user_id)
    if user is None:
        return False
    session.delete(user)
    session.flush()
    return True


def count_all(session: Session) -> int:
    """Count all users."""
    stmt = select(func.count()).select_from(User)
    return session.execute(stmt).scalar_one()
