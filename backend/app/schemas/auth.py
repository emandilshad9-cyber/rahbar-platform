"""Authentication schemas."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict

from app.core.enums import UserRole


class AuthSyncResponse(BaseModel):
    """Response from POST /auth/sync."""

    model_config = ConfigDict(from_attributes=True)

    user_id: uuid.UUID
    email: str | None
    role: UserRole
    has_profile: bool


@dataclass(frozen=True)
class CurrentUser:
    """Current authenticated user data for dependency injection."""

    id: uuid.UUID
    auth_uid: str
    email: str | None
    role: UserRole
