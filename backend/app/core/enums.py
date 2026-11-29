"""Shared enums for models and schemas."""

from __future__ import annotations

from enum import StrEnum


class UserRole(StrEnum):
    """User role in the system."""

    USER = "USER"
    ADMIN = "ADMIN"


class RiskTolerance(StrEnum):
    """Investment risk tolerance level."""

    CONSERVATIVE = "CONSERVATIVE"
    MODERATE = "MODERATE"
    GROWTH = "GROWTH"


class Horizon(StrEnum):
    """Investment time horizon."""

    SHORT_TERM = "SHORT_TERM"
    MEDIUM_TERM = "MEDIUM_TERM"
    LONG_TERM = "LONG_TERM"


class AssetClass(StrEnum):
    """Asset classes tracked in portfolio."""

    GOLD = "GOLD"
    STOCK = "STOCK"
    PROPERTY = "PROPERTY"
    BUSINESS = "BUSINESS"


class EntryUnit(StrEnum):
    """Units for entering gold holdings."""

    TOLA = "TOLA"
    GRAM = "GRAM"
    TEN_GRAM = "TEN_GRAM"
    UNIT = "UNIT"


class PriceSource(StrEnum):
    """Source of gold price data."""

    SEED = "SEED"
    LIVE_API = "LIVE_API"
    MANUAL = "MANUAL"


class MessageSender(StrEnum):
    """Sender of a chat message."""

    USER = "USER"
    AI = "AI"


class AuditStatus(StrEnum):
    """Audit status of a chat message."""

    PENDING = "PENDING"
    VERIFIED_COMPLIANT = "VERIFIED_COMPLIANT"
    NEEDS_REFINEMENT = "NEEDS_REFINEMENT"
