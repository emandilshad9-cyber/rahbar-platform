"""Unit tests for enum definitions."""

from __future__ import annotations

from app.core.enums import (
    AssetClass,
    AuditStatus,
    EntryUnit,
    Horizon,
    MessageSender,
    PriceSource,
    RiskTolerance,
    UserRole,
)


def test_user_role_enum_values():
    """Test that UserRole enum matches whitepaper specification."""
    assert list(UserRole) == [UserRole.USER, UserRole.ADMIN]
    assert UserRole.USER == "USER"
    assert UserRole.ADMIN == "ADMIN"


def test_risk_tolerance_enum_values():
    """Test that RiskTolerance enum matches whitepaper specification."""
    assert list(RiskTolerance) == [
        RiskTolerance.CONSERVATIVE,
        RiskTolerance.MODERATE,
        RiskTolerance.GROWTH,
    ]
    assert RiskTolerance.CONSERVATIVE == "CONSERVATIVE"
    assert RiskTolerance.MODERATE == "MODERATE"
    assert RiskTolerance.GROWTH == "GROWTH"


def test_horizon_enum_values():
    """Test that Horizon enum matches whitepaper specification."""
    assert list(Horizon) == [
        Horizon.SHORT_TERM,
        Horizon.MEDIUM_TERM,
        Horizon.LONG_TERM,
    ]
    assert Horizon.SHORT_TERM == "SHORT_TERM"
    assert Horizon.MEDIUM_TERM == "MEDIUM_TERM"
    assert Horizon.LONG_TERM == "LONG_TERM"


def test_asset_class_enum_values():
    """Test that AssetClass enum matches whitepaper specification."""
    assert list(AssetClass) == [
        AssetClass.GOLD,
        AssetClass.STOCK,
        AssetClass.PROPERTY,
        AssetClass.BUSINESS,
    ]
    assert AssetClass.GOLD == "GOLD"
    assert AssetClass.STOCK == "STOCK"
    assert AssetClass.PROPERTY == "PROPERTY"
    assert AssetClass.BUSINESS == "BUSINESS"


def test_entry_unit_enum_values():
    """Test that EntryUnit enum matches whitepaper specification."""
    assert list(EntryUnit) == [
        EntryUnit.TOLA,
        EntryUnit.GRAM,
        EntryUnit.TEN_GRAM,
        EntryUnit.UNIT,
    ]
    assert EntryUnit.TOLA == "TOLA"
    assert EntryUnit.GRAM == "GRAM"
    assert EntryUnit.TEN_GRAM == "TEN_GRAM"
    assert EntryUnit.UNIT == "UNIT"


def test_price_source_enum_values():
    """Test that PriceSource enum matches whitepaper specification."""
    assert list(PriceSource) == [
        PriceSource.SEED,
        PriceSource.LIVE_API,
        PriceSource.MANUAL,
    ]
    assert PriceSource.SEED == "SEED"
    assert PriceSource.LIVE_API == "LIVE_API"
    assert PriceSource.MANUAL == "MANUAL"


def test_message_sender_enum_values():
    """Test that MessageSender enum matches whitepaper specification."""
    assert list(MessageSender) == [MessageSender.USER, MessageSender.AI]
    assert MessageSender.USER == "USER"
    assert MessageSender.AI == "AI"


def test_audit_status_enum_values():
    """Test that AuditStatus enum matches whitepaper specification."""
    assert list(AuditStatus) == [
        AuditStatus.PENDING,
        AuditStatus.VERIFIED_COMPLIANT,
        AuditStatus.NEEDS_REFINEMENT,
    ]
    assert AuditStatus.PENDING == "PENDING"
    assert AuditStatus.VERIFIED_COMPLIANT == "VERIFIED_COMPLIANT"
    assert AuditStatus.NEEDS_REFINEMENT == "NEEDS_REFINEMENT"
