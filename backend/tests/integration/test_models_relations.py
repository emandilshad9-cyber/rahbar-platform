"""Integration tests for model relations and cascades."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.core.enums import AssetClass, EntryUnit, Horizon, MessageSender, RiskTolerance
from app.models import ChatMessage, ChatSession, FinancialProfile, PortfolioHolding, User


@pytest.mark.db
def test_deleting_user_cascades_to_profile(db_session):
    """Test that deleting a user deletes their financial profile."""
    user = User(auth_uid="cascade1", email="cascade1@example.com")
    db_session.add(user)
    db_session.flush()

    profile = FinancialProfile(
        user_id=user.id,
        monthly_income=Decimal("5000"),
        monthly_expenses=Decimal("0"),
        dependents=0,
        existing_savings=Decimal("0"),
        risk_tolerance=RiskTolerance.MODERATE,
        horizon=Horizon.MEDIUM_TERM,
    )
    db_session.add(profile)
    db_session.flush()

    profile_id = profile.id

    db_session.delete(user)
    db_session.flush()
    db_session.expire_all()

    result = db_session.execute(select(FinancialProfile).where(FinancialProfile.id == profile_id))
    assert result.scalar_one_or_none() is None


@pytest.mark.db
def test_deleting_user_cascades_to_holdings(db_session):
    """Test that deleting a user deletes their portfolio holdings."""
    user = User(auth_uid="cascade2", email="cascade2@example.com")
    db_session.add(user)
    db_session.flush()

    holding = PortfolioHolding(
        user_id=user.id,
        asset_class=AssetClass.GOLD,
        quantity=Decimal("1"),
        buy_price_pkr=Decimal("15000"),
        entered_quantity=Decimal("1"),
        entered_price_pkr=Decimal("15000"),
        entered_unit=EntryUnit.GRAM,
        purchase_date=datetime.now(tz=UTC).date(),
    )
    db_session.add(holding)
    db_session.flush()

    holding_id = holding.id

    db_session.delete(user)
    db_session.flush()
    db_session.expire_all()

    result = db_session.execute(select(PortfolioHolding).where(PortfolioHolding.id == holding_id))
    assert result.scalar_one_or_none() is None


@pytest.mark.db
def test_deleting_user_cascades_to_sessions_and_messages(db_session):
    """Test that deleting a user deletes their chat sessions and messages."""
    user = User(auth_uid="cascade3", email="cascade3@example.com")
    db_session.add(user)
    db_session.flush()

    session = ChatSession(user_id=user.id, title="Test Session")
    db_session.add(session)
    db_session.flush()

    message = ChatMessage(
        session_id=session.id,
        sender=MessageSender.USER,
        content="Hello",
    )
    db_session.add(message)
    db_session.flush()

    session_id = session.id
    message_id = message.id

    db_session.delete(user)
    db_session.flush()
    db_session.expire_all()

    session_result = db_session.execute(select(ChatSession).where(ChatSession.id == session_id))
    assert session_result.scalar_one_or_none() is None

    message_result = db_session.execute(select(ChatMessage).where(ChatMessage.id == message_id))
    assert message_result.scalar_one_or_none() is None


@pytest.mark.db
def test_deleting_session_cascades_to_messages(db_session):
    """Test that deleting a chat session deletes its messages."""
    user = User(auth_uid="cascade4", email="cascade4@example.com")
    db_session.add(user)
    db_session.flush()

    session = ChatSession(user_id=user.id)
    db_session.add(session)
    db_session.flush()

    message1 = ChatMessage(
        session_id=session.id,
        sender=MessageSender.USER,
        content="Message 1",
    )
    message2 = ChatMessage(
        session_id=session.id,
        sender=MessageSender.AI,
        content="Message 2",
    )
    db_session.add_all([message1, message2])
    db_session.flush()

    message1_id = message1.id
    message2_id = message2.id

    db_session.delete(session)
    db_session.flush()
    db_session.expire_all()

    result1 = db_session.execute(select(ChatMessage).where(ChatMessage.id == message1_id))
    assert result1.scalar_one_or_none() is None

    result2 = db_session.execute(select(ChatMessage).where(ChatMessage.id == message2_id))
    assert result2.scalar_one_or_none() is None


@pytest.mark.db
def test_deleting_one_user_leaves_another_user_untouched(db_session):
    """Test that deleting one user does not affect another user's data."""
    user1 = User(auth_uid="isolate1", email="isolate1@example.com")
    user2 = User(auth_uid="isolate2", email="isolate2@example.com")
    db_session.add_all([user1, user2])
    db_session.flush()

    profile1 = FinancialProfile(
        user_id=user1.id,
        monthly_income=Decimal("5000"),
        monthly_expenses=Decimal("0"),
        dependents=0,
        existing_savings=Decimal("0"),
        risk_tolerance=RiskTolerance.MODERATE,
        horizon=Horizon.MEDIUM_TERM,
    )
    profile2 = FinancialProfile(
        user_id=user2.id,
        monthly_income=Decimal("6000"),
        monthly_expenses=Decimal("0"),
        dependents=0,
        existing_savings=Decimal("0"),
        risk_tolerance=RiskTolerance.GROWTH,
        horizon=Horizon.LONG_TERM,
    )
    db_session.add_all([profile1, profile2])
    db_session.flush()

    holding1 = PortfolioHolding(
        user_id=user1.id,
        asset_class=AssetClass.GOLD,
        quantity=Decimal("1"),
        buy_price_pkr=Decimal("15000"),
        entered_quantity=Decimal("1"),
        entered_price_pkr=Decimal("15000"),
        entered_unit=EntryUnit.GRAM,
        purchase_date=datetime.now(tz=UTC).date(),
    )
    holding2 = PortfolioHolding(
        user_id=user2.id,
        asset_class=AssetClass.GOLD,
        quantity=Decimal("2"),
        buy_price_pkr=Decimal("15000"),
        entered_quantity=Decimal("2"),
        entered_price_pkr=Decimal("15000"),
        entered_unit=EntryUnit.GRAM,
        purchase_date=datetime.now(tz=UTC).date(),
    )
    db_session.add_all([holding1, holding2])
    db_session.flush()

    profile2_id = profile2.id
    holding2_id = holding2.id
    user2_id = user2.id

    db_session.delete(user1)
    db_session.flush()
    db_session.expire_all()

    assert db_session.get(User, user2_id) is not None
    assert db_session.get(FinancialProfile, profile2_id) is not None
    assert db_session.get(PortfolioHolding, holding2_id) is not None
