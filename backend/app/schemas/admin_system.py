"""Schemas for admin system health endpoint."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict


class SystemMetrics(BaseModel):
    """System metrics data."""

    model_config = ConfigDict(strict=True)

    total_users: int
    active_sessions: int
    total_messages: int
    pending_audits: int
    knowledge_sources: int
    draft_sources: int


class ComponentHealth(BaseModel):
    """Health status of a system component."""

    model_config = ConfigDict(strict=True)

    name: str
    status: Literal["ok", "failed"]
    last_checked: str
    details: dict[str, Any] | None = None


class SystemHealthResponse(BaseModel):
    """Response schema for system health endpoint."""

    model_config = ConfigDict(strict=True)

    overall_status: Literal["ok", "degraded", "down"]
    components: list[ComponentHealth]
    metrics: SystemMetrics
