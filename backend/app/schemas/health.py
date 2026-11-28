"""Health check response schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict


class HealthResponse(BaseModel):
    """Basic health check response."""

    model_config = ConfigDict(frozen=True)

    status: Literal["ok"]


class ReadinessResponse(BaseModel):
    """Readiness check response with component checks."""

    model_config = ConfigDict(frozen=True)

    status: Literal["ok"]
    checks: dict[str, str]
