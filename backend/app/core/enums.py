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


class SourceType(StrEnum):
    """Type of ingested document source."""

    SHARIAH_KB = "SHARIAH_KB"
    POLICY_DOC = "POLICY_DOC"
    CSV_DATASET = "CSV_DATASET"
    OTHER = "OTHER"


class IngestionMode(StrEnum):
    """Mode for committing a staged document."""

    REPLACE = "REPLACE"
    MERGE = "MERGE"


class DocumentStatus(StrEnum):
    """Status of an admin document in the ingestion pipeline."""

    STAGED = "STAGED"
    ACTIVE = "ACTIVE"
    SUPERSEDED = "SUPERSEDED"
    ROLLED_BACK = "ROLLED_BACK"
    FAILED = "FAILED"


class IngestionAction(StrEnum):
    """Action type for ingestion audit logs."""

    STAGE = "STAGE"
    VALIDATE = "VALIDATE"
    COMMIT_REPLACE = "COMMIT_REPLACE"
    COMMIT_MERGE = "COMMIT_MERGE"
    ROLLBACK = "ROLLBACK"
    DELETE_STAGED = "DELETE_STAGED"


class IngestionLogStatus(StrEnum):
    """Status of an ingestion log entry."""

    SUCCESS = "SUCCESS"
    ERROR = "ERROR"


class MacroRiskLevel(StrEnum):
    """Risk level for macro economic signals."""

    STABLE = "STABLE"
    ELEVATED_VOLATILITY = "ELEVATED_VOLATILITY"
    GEOPOLITICAL_STRESS = "GEOPOLITICAL_STRESS"


class MacroSignalStatus(StrEnum):
    """Status of a macro signal."""

    STAGED = "STAGED"
    ACTIVE = "ACTIVE"
    EXPIRED = "EXPIRED"
    ARCHIVED = "ARCHIVED"
