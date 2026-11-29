"""Integration tests for model constraints."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DataError, IntegrityError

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
from app.models import (
    ChatMessage,
    ChatSession,
    FinancialProfile,
    GoldPriceHistory,
    PortfolioHolding,
    User,
)


@pytest.mark.db
def test_financial_profile_monthly_income_zero_rejected(db_session):
    """Test that monthly_income of 0 is rejected."""
    user = User(auth_uid="test1", email="test1@example.com")
    db_session.add(user)
    db_session.flush()

    profile = FinancialProfile(
        user_id=user.id,
        monthly_income=Decimal("0"),
        monthly_expenses=Decimal("5000"),
        dependents=0,
        existing_savings=Decimal("10000"),
        risk_tolerance=RiskTolerance.MODERATE,
        horizon=Horizon.MEDIUM_TERM,
    )
    db_session.add(profile)

    with pytest.raises(IntegrityError):
        db_session.flush()


@pytest.mark.db
def test_financial_profile_monthly_income_boundaries(db_session):
    """Test monthly_income boundary values."""
    user = User(auth_uid="test2", email="test2@example.com")
    db_session.add(user)
    db_session.flush()

    profile = FinancialProfile(
        user_id=user.id,
        monthly_income=Decimal("0.01"),
        monthly_expenses=Decimal("0"),
        dependents=0,
        existing_savings=Decimal("0"),
        risk_tolerance=RiskTolerance.MODERATE,
        horizon=Horizon.MEDIUM_TERM,
    )
    db_session.add(profile)
    db_session.flush()
    db_session.delete(profile)
    db_session.flush()

    profile2 = FinancialProfile(
        user_id=user.id,
        monthly_income=Decimal("100000000"),
        monthly_expenses=Decimal("0"),
        dependents=0,
        existing_savings=Decimal("0"),
        risk_tolerance=RiskTolerance.MODERATE,
        horizon=Horizon.MEDIUM_TERM,
    )
    db_session.add(profile2)
    db_session.flush()
    db_session.delete(profile2)
    db_session.flush()

    savepoint = db_session.begin_nested()
    profile3 = FinancialProfile(
        user_id=user.id,
        monthly_income=Decimal("100000000.01"),
        monthly_expenses=Decimal("0"),
        dependents=0,
        existing_savings=Decimal("0"),
        risk_tolerance=RiskTolerance.MODERATE,
        horizon=Horizon.MEDIUM_TERM,
    )
    db_session.add(profile3)

    with pytest.raises(IntegrityError):
        db_session.flush()
    savepoint.rollback()


@pytest.mark.db
def test_financial_profile_monthly_expenses_boundaries(db_session):
    """Test monthly_expenses boundary values."""
    user = User(auth_uid="test3", email="test3@example.com")
    db_session.add(user)
    db_session.flush()

    savepoint = db_session.begin_nested()
    profile = FinancialProfile(
        user_id=user.id,
        monthly_income=Decimal("5000"),
        monthly_expenses=Decimal("-0.01"),
        dependents=0,
        existing_savings=Decimal("0"),
        risk_tolerance=RiskTolerance.MODERATE,
        horizon=Horizon.MEDIUM_TERM,
    )
    db_session.add(profile)

    with pytest.raises(IntegrityError):
        db_session.flush()
    savepoint.rollback()

    profile2 = FinancialProfile(
        user_id=user.id,
        monthly_income=Decimal("5000"),
        monthly_expenses=Decimal("0"),
        dependents=0,
        existing_savings=Decimal("0"),
        risk_tolerance=RiskTolerance.MODERATE,
        horizon=Horizon.MEDIUM_TERM,
    )
    db_session.add(profile2)
    db_session.flush()
    db_session.delete(profile2)
    db_session.flush()

    profile3 = FinancialProfile(
        user_id=user.id,
        monthly_income=Decimal("100000000"),
        monthly_expenses=Decimal("100000000"),
        dependents=0,
        existing_savings=Decimal("0"),
        risk_tolerance=RiskTolerance.MODERATE,
        horizon=Horizon.MEDIUM_TERM,
    )
    db_session.add(profile3)
    db_session.flush()
    db_session.delete(profile3)
    db_session.flush()

    savepoint = db_session.begin_nested()
    profile4 = FinancialProfile(
        user_id=user.id,
        monthly_income=Decimal("100000000"),
        monthly_expenses=Decimal("100000000.01"),
        dependents=0,
        existing_savings=Decimal("0"),
        risk_tolerance=RiskTolerance.MODERATE,
        horizon=Horizon.MEDIUM_TERM,
    )
    db_session.add(profile4)

    with pytest.raises(IntegrityError):
        db_session.flush()
    savepoint.rollback()


@pytest.mark.db
def test_financial_profile_dependents_boundaries(db_session):
    """Test dependents boundary values."""
    user = User(auth_uid="test4", email="test4@example.com")
    db_session.add(user)
    db_session.flush()

    savepoint = db_session.begin_nested()
    profile = FinancialProfile(
        user_id=user.id,
        monthly_income=Decimal("5000"),
        monthly_expenses=Decimal("0"),
        dependents=-1,
        existing_savings=Decimal("0"),
        risk_tolerance=RiskTolerance.MODERATE,
        horizon=Horizon.MEDIUM_TERM,
    )
    db_session.add(profile)

    with pytest.raises(IntegrityError):
        db_session.flush()
    savepoint.rollback()

    profile2 = FinancialProfile(
        user_id=user.id,
        monthly_income=Decimal("5000"),
        monthly_expenses=Decimal("0"),
        dependents=0,
        existing_savings=Decimal("0"),
        risk_tolerance=RiskTolerance.MODERATE,
        horizon=Horizon.MEDIUM_TERM,
    )
    db_session.add(profile2)
    db_session.flush()
    profile2.dependents = 20
    db_session.flush()
    db_session.delete(profile2)
    db_session.flush()

    savepoint = db_session.begin_nested()
    profile3 = FinancialProfile(
        user_id=user.id,
        monthly_income=Decimal("5000"),
        monthly_expenses=Decimal("0"),
        dependents=21,
        existing_savings=Decimal("0"),
        risk_tolerance=RiskTolerance.MODERATE,
        horizon=Horizon.MEDIUM_TERM,
    )
    db_session.add(profile3)

    with pytest.raises(IntegrityError):
        db_session.flush()
    savepoint.rollback()


@pytest.mark.db
def test_financial_profile_existing_savings_boundaries(db_session):
    """Test existing_savings boundary values."""
    user = User(auth_uid="test5", email="test5@example.com")
    db_session.add(user)
    db_session.flush()

    savepoint = db_session.begin_nested()
    profile = FinancialProfile(
        user_id=user.id,
        monthly_income=Decimal("5000"),
        monthly_expenses=Decimal("0"),
        dependents=0,
        existing_savings=Decimal("-0.01"),
        risk_tolerance=RiskTolerance.MODERATE,
        horizon=Horizon.MEDIUM_TERM,
    )
    db_session.add(profile)

    with pytest.raises(IntegrityError):
        db_session.flush()
    savepoint.rollback()

    profile2 = FinancialProfile(
        user_id=user.id,
        monthly_income=Decimal("5000"),
        monthly_expenses=Decimal("0"),
        dependents=0,
        existing_savings=Decimal("0"),
        risk_tolerance=RiskTolerance.MODERATE,
        horizon=Horizon.MEDIUM_TERM,
    )
    db_session.add(profile2)
    db_session.flush()
    profile2.existing_savings = Decimal("10000000000")
    db_session.flush()
    db_session.delete(profile2)
    db_session.flush()

    savepoint = db_session.begin_nested()
    profile3 = FinancialProfile(
        user_id=user.id,
        monthly_income=Decimal("5000"),
        monthly_expenses=Decimal("0"),
        dependents=0,
        existing_savings=Decimal("10000000000.01"),
        risk_tolerance=RiskTolerance.MODERATE,
        horizon=Horizon.MEDIUM_TERM,
    )
    db_session.add(profile3)

    with pytest.raises(IntegrityError):
        db_session.flush()
    savepoint.rollback()


@pytest.mark.db
def test_portfolio_holding_numeric_checks(db_session):
    """Test that all portfolio holding numeric columns reject zero and negative values."""
    user = User(auth_uid="test6", email="test6@example.com")
    db_session.add(user)
    db_session.flush()

    savepoint = db_session.begin_nested()
    holding = PortfolioHolding(
        user_id=user.id,
        asset_class=AssetClass.GOLD,
        quantity=Decimal("0"),
        buy_price_pkr=Decimal("1"),
        entered_quantity=Decimal("1"),
        entered_price_pkr=Decimal("1"),
        entered_unit=EntryUnit.GRAM,
        purchase_date=datetime.now(tz=UTC).date(),
    )
    db_session.add(holding)

    with pytest.raises(IntegrityError):
        db_session.flush()
    savepoint.rollback()

    savepoint = db_session.begin_nested()
    holding2 = PortfolioHolding(
        user_id=user.id,
        asset_class=AssetClass.GOLD,
        quantity=Decimal("1"),
        buy_price_pkr=Decimal("-1"),
        entered_quantity=Decimal("1"),
        entered_price_pkr=Decimal("1"),
        entered_unit=EntryUnit.GRAM,
        purchase_date=datetime.now(tz=UTC).date(),
    )
    db_session.add(holding2)

    with pytest.raises(IntegrityError):
        db_session.flush()
    savepoint.rollback()

    holding3 = PortfolioHolding(
        user_id=user.id,
        asset_class=AssetClass.GOLD,
        quantity=Decimal("0.00000001"),
        buy_price_pkr=Decimal("0.00000001"),
        entered_quantity=Decimal("0.00000001"),
        entered_price_pkr=Decimal("0.00000001"),
        entered_unit=EntryUnit.GRAM,
        purchase_date=datetime.now(tz=UTC).date(),
    )
    db_session.add(holding3)
    db_session.flush()


@pytest.mark.db
def test_chat_message_feedback_rating_check(db_session):
    """Test feedback_rating check constraint."""
    user = User(auth_uid="test7", email="test7@example.com")
    db_session.add(user)
    db_session.flush()

    session = ChatSession(user_id=user.id)
    db_session.add(session)
    db_session.flush()

    savepoint = db_session.begin_nested()
    message = ChatMessage(
        session_id=session.id,
        sender=MessageSender.USER,
        content="test",
        feedback_rating=0,
    )
    db_session.add(message)

    with pytest.raises(IntegrityError):
        db_session.flush()
    savepoint.rollback()

    savepoint = db_session.begin_nested()
    message2 = ChatMessage(
        session_id=session.id,
        sender=MessageSender.USER,
        content="test",
        feedback_rating=2,
    )
    db_session.add(message2)

    with pytest.raises(IntegrityError):
        db_session.flush()
    savepoint.rollback()

    message3 = ChatMessage(
        session_id=session.id,
        sender=MessageSender.USER,
        content="test",
        feedback_rating=-1,
    )
    db_session.add(message3)
    db_session.flush()

    message4 = ChatMessage(
        session_id=session.id,
        sender=MessageSender.USER,
        content="test",
        feedback_rating=1,
    )
    db_session.add(message4)
    db_session.flush()

    message5 = ChatMessage(
        session_id=session.id,
        sender=MessageSender.USER,
        content="test",
        feedback_rating=None,
    )
    db_session.add(message5)
    db_session.flush()


@pytest.mark.db
def test_invalid_enum_value_rejected(db_session):
    """Test that invalid enum values are rejected by the database."""
    user_id = uuid.uuid4()

    with pytest.raises(DataError):
        db_session.execute(
            text(
                "INSERT INTO users (id, auth_uid, role, created_at) "
                "VALUES (:id, :auth_uid, 'INVALID', NOW())"
            ),
            {"id": user_id, "auth_uid": "test_invalid"},
        )
        db_session.flush()


@pytest.mark.db
def test_not_null_constraints(db_session):
    """Test that NOT NULL columns reject NULL."""
    user = User(auth_uid="test8", email="test8@example.com")
    db_session.add(user)
    db_session.flush()

    with pytest.raises(IntegrityError):
        db_session.execute(
            text(
                "INSERT INTO financial_profiles (id, user_id, monthly_income, monthly_expenses, "
                "dependents, existing_savings, risk_tolerance, horizon, updated_at) "
                "VALUES (:id, :user_id, NULL, 0, 0, 0, 'MODERATE', 'MEDIUM_TERM', NOW())"
            ),
            {"id": uuid.uuid4(), "user_id": user.id},
        )
        db_session.flush()


@pytest.mark.db
def test_duplicate_auth_uid_rejected(db_session):
    """Test that duplicate auth_uid is rejected."""
    user1 = User(auth_uid="duplicate_auth", email="user1@example.com")
    db_session.add(user1)
    db_session.flush()

    user2 = User(auth_uid="duplicate_auth", email="user2@example.com")
    db_session.add(user2)

    with pytest.raises(IntegrityError):
        db_session.flush()


@pytest.mark.db
def test_duplicate_email_rejected(db_session):
    """Test that duplicate email is rejected."""
    user1 = User(auth_uid="auth1", email="duplicate@example.com")
    db_session.add(user1)
    db_session.flush()

    user2 = User(auth_uid="auth2", email="duplicate@example.com")
    db_session.add(user2)

    with pytest.raises(IntegrityError):
        db_session.flush()


@pytest.mark.db
def test_duplicate_financial_profile_rejected(db_session):
    """Test that second financial profile for same user is rejected."""
    user = User(auth_uid="test9", email="test9@example.com")
    db_session.add(user)
    db_session.flush()

    profile1 = FinancialProfile(
        user_id=user.id,
        monthly_income=Decimal("5000"),
        monthly_expenses=Decimal("0"),
        dependents=0,
        existing_savings=Decimal("0"),
        risk_tolerance=RiskTolerance.MODERATE,
        horizon=Horizon.MEDIUM_TERM,
    )
    db_session.add(profile1)
    db_session.flush()

    profile2 = FinancialProfile(
        user_id=user.id,
        monthly_income=Decimal("6000"),
        monthly_expenses=Decimal("0"),
        dependents=0,
        existing_savings=Decimal("0"),
        risk_tolerance=RiskTolerance.MODERATE,
        horizon=Horizon.MEDIUM_TERM,
    )
    db_session.add(profile2)

    with pytest.raises(IntegrityError):
        db_session.flush()


@pytest.mark.db
def test_duplicate_gold_price_date_rejected(db_session):
    """Test that duplicate price_date is rejected."""
    price1 = GoldPriceHistory(
        price_date=date(2024, 1, 1),
        pkr_per_gram=Decimal("15000"),
        source=PriceSource.SEED,
    )
    db_session.add(price1)
    db_session.flush()

    price2 = GoldPriceHistory(
        price_date=date(2024, 1, 1),
        pkr_per_gram=Decimal("15100"),
        source=PriceSource.MANUAL,
    )
    db_session.add(price2)

    with pytest.raises(IntegrityError):
        db_session.flush()


@pytest.mark.db
def test_holding_precision_round_trip(db_session):
    """Test that holding data round-trips with exact decimal precision."""
    user = User(auth_uid="test10", email="test10@example.com")
    db_session.add(user)
    db_session.flush()

    holding = PortfolioHolding(
        user_id=user.id,
        asset_class=AssetClass.GOLD,
        quantity=Decimal("23.3276076"),
        buy_price_pkr=Decimal("34296.55181928"),
        entered_quantity=Decimal("2"),
        entered_price_pkr=Decimal("400000"),
        entered_unit=EntryUnit.TOLA,
        purchase_date=datetime.now(tz=UTC).date(),
    )
    db_session.add(holding)
    db_session.flush()

    db_session.expire_all()
    retrieved = db_session.get(PortfolioHolding, holding.id)

    assert retrieved is not None
    assert isinstance(retrieved.quantity, Decimal)
    assert isinstance(retrieved.buy_price_pkr, Decimal)
    assert isinstance(retrieved.entered_quantity, Decimal)
    assert isinstance(retrieved.entered_price_pkr, Decimal)

    assert retrieved.entered_quantity == Decimal("2")
    assert retrieved.entered_price_pkr == Decimal("400000")
    assert retrieved.entered_quantity * retrieved.entered_price_pkr == Decimal("800000")


@pytest.mark.db
def test_user_role_defaults_to_user(db_session):
    """Test that user role defaults to USER."""
    user = User(auth_uid="test11", email="test11@example.com")
    db_session.add(user)
    db_session.flush()

    assert user.role == UserRole.USER


@pytest.mark.db
def test_chat_message_audit_status_defaults_to_pending(db_session):
    """Test that audit_status defaults to PENDING."""
    user = User(auth_uid="test12", email="test12@example.com")
    db_session.add(user)
    db_session.flush()

    session = ChatSession(user_id=user.id)
    db_session.add(session)
    db_session.flush()

    message = ChatMessage(
        session_id=session.id,
        sender=MessageSender.USER,
        content="test",
    )
    db_session.add(message)
    db_session.flush()

    assert message.audit_status == AuditStatus.PENDING


@pytest.mark.db
def test_ids_are_uuids(db_session):
    """Test that IDs are UUIDs generated by the application."""
    user = User(auth_uid="test13", email="test13@example.com")
    db_session.add(user)
    db_session.flush()

    assert isinstance(user.id, uuid.UUID)


@pytest.mark.db
def test_created_at_is_timezone_aware(db_session):
    """Test that created_at timestamps are timezone-aware after reload."""
    user = User(auth_uid="test14", email="test14@example.com")
    db_session.add(user)
    db_session.flush()

    db_session.expire_all()
    user = db_session.get(User, user.id)

    assert user is not None
    assert user.created_at.tzinfo is not None
