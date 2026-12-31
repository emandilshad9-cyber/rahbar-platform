"""Macro signal schemas."""

from __future__ import annotations

import re
import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.enums import MacroRiskLevel, MacroSignalStatus


class CreateMacroSignalRequest(BaseModel):
    """Request payload for creating a macro signal."""

    title: str = Field(min_length=3, max_length=255)
    summary: str = Field(min_length=10, max_length=2000)
    source_name: str = Field(min_length=2, max_length=160)
    source_url: str | None = Field(default=None, max_length=500)
    risk_level: MacroRiskLevel
    effective_date: date
    expiry_date: date

    @field_validator("source_url")
    @classmethod
    def validate_source_url(cls, v: str | None) -> str | None:
        if v is None:
            return v
        if not re.match(r"^https?://", v):
            raise ValueError("source_url must start with http:// or https://")
        return v

    @model_validator(mode="after")
    def validate_dates(self) -> CreateMacroSignalRequest:
        if self.expiry_date < self.effective_date:
            raise ValueError("expiry_date must be >= effective_date")
        return self


class MacroSignalResponse(BaseModel):
    """Response payload for a macro signal."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    summary: str
    source_name: str
    source_url: str | None
    risk_level: MacroRiskLevel
    status: MacroSignalStatus
    effective_date: date
    expiry_date: date
    created_by: uuid.UUID
    created_at: datetime


class MacroSignalListResponse(BaseModel):
    """Response payload for a list of active macro signals."""

    items: list[MacroSignalResponse]
    overall_risk_level: MacroRiskLevel
