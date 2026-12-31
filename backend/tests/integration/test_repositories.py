"""Integration tests for repositories."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from app.core.enums import (
    AssetClass,
    EntryUnit,
    Horizon,
    MessageSender,
    PriceSource,
    RiskTolerance,
)
from app.repositories import (
    chat_message_repository,
    chat_session_repository,
    financial_profile_repository,
    gold_price_history_repository,
    portfolio_holding_repository,
    user_repository,
)


@pytest.mark.db
def test_user_repository_create_and_get_by_id(db_session):
    """Test user creation and retrieval by ID."""
    user = user_repository.create(db_session, "auth_123", "test@example.com", "Test User")

    assert user.id is not None
    assert user.auth_uid == "auth_123"
    assert user.email == "test@example.com"
    assert user.full_name == "Test User"

    retrieved = user_repository.get_by_id(db_session, user.id)
    assert retrieved is not None
    assert retrieved.id == user.id
    assert retrieved.auth_uid == "auth_123"


@pytest.mark.db
def test_user_repository_get_by_auth_uid(db_session):
    """Test user retrieval by auth_uid."""
    user = user_repository.create(db_session, "firebase_xyz", "test2@example.com", "User Two")

    retrieved = user_repository.get_by_auth_uid(db_session, "firebase_xyz")
    assert retrieved is not None
    assert retrieved.id == user.id

    missing = user_repository.get_by_auth_uid(db_session, "nonexistent")
    assert missing is None


@pytest.mark.db
def test_user_repository_delete(db_session):
    """Test user deletion."""
    user = user_repository.create(db_session, "auth_del", "del@example.com", None)
    user_id = user.id

    result = user_repository.delete(db_session, user_id)
    assert result is True

    retrieved = user_repository.get_by_id(db_session, user_id)
    assert retrieved is None

    # Deleting non-existent user returns False
    result2 = user_repository.delete(db_session, uuid.uuid4())
    assert result2 is False


@pytest.mark.db
def test_financial_profile_repository_create_and_get(db_session):
    """Test financial profile creation and retrieval."""
    user = user_repository.create(db_session, "prof_user", "prof@example.com", None)

    profile = financial_profile_repository.create(
        db_session,
        user.id,
        Decimal("50000"),
        Decimal("30000"),
        2,
        Decimal("100000"),
        RiskTolerance.MODERATE,
        Horizon.MEDIUM_TERM,
    )

    assert profile.user_id == user.id
    assert profile.monthly_income == Decimal("50000")

    retrieved = financial_profile_repository.get_by_user_id(db_session, user.id)
    assert retrieved is not None
    assert retrieved.id == profile.id


@pytest.mark.db
def test_financial_profile_repository_replace(db_session):
    """Test financial profile replacement."""
    user = user_repository.create(db_session, "replace_user", "replace@example.com", None)

    profile1 = financial_profile_repository.create(
        db_session,
        user.id,
        Decimal("50000"),
        Decimal("30000"),
        2,
        Decimal("100000"),
        RiskTolerance.MODERATE,
        Horizon.MEDIUM_TERM,
    )

    profile2 = financial_profile_repository.replace(
        db_session,
        user.id,
        Decimal("60000"),
        Decimal("35000"),
        3,
        Decimal("150000"),
        RiskTolerance.GROWTH,
        Horizon.LONG_TERM,
    )

    assert profile2.id == profile1.id
    assert profile2.monthly_income == Decimal("60000")
    assert profile2.dependents == 3


@pytest.mark.db
def test_financial_profile_repository_delete(db_session):
    """Test financial profile deletion."""
    user = user_repository.create(db_session, "del_prof_user", "delprof@example.com", None)

    financial_profile_repository.create(
        db_session,
        user.id,
        Decimal("50000"),
        Decimal("30000"),
        0,
        Decimal("0"),
        RiskTolerance.CONSERVATIVE,
        Horizon.SHORT_TERM,
    )

    result = financial_profile_repository.delete(db_session, user.id)
    assert result is True

    retrieved = financial_profile_repository.get_by_user_id(db_session, user.id)
    assert retrieved is None

    result2 = financial_profile_repository.delete(db_session, uuid.uuid4())
    assert result2 is False


@pytest.mark.db
def test_portfolio_holding_repository_tenant_isolation(db_session):
    """Test that user A cannot access user B's holdings."""
    user_a = user_repository.create(db_session, "user_a", "a@example.com", None)
    user_b = user_repository.create(db_session, "user_b", "b@example.com", None)

    holding_a = portfolio_holding_repository.create(
        db_session,
        user_a.id,
        AssetClass.GOLD,
        Decimal("10"),
        Decimal("15000"),
        Decimal("10"),
        Decimal("15000"),
        EntryUnit.GRAM,
        datetime.now(tz=UTC).date(),
    )

    # User B tries to get user A's holding
    retrieved = portfolio_holding_repository.get_for_user(db_session, holding_a.id, user_b.id)
    assert retrieved is None

    # User A can get their own holding
    retrieved2 = portfolio_holding_repository.get_for_user(db_session, holding_a.id, user_a.id)
    assert retrieved2 is not None
    assert retrieved2.id == holding_a.id


@pytest.mark.db
def test_portfolio_holding_repository_list_ordering(db_session):
    """Test that list_for_user returns newest purchase first."""
    user = user_repository.create(db_session, "list_user", "list@example.com", None)

    holding1 = portfolio_holding_repository.create(
        db_session,
        user.id,
        AssetClass.GOLD,
        Decimal("1"),
        Decimal("15000"),
        Decimal("1"),
        Decimal("15000"),
        EntryUnit.GRAM,
        date(2024, 1, 1),
    )

    holding2 = portfolio_holding_repository.create(
        db_session,
        user.id,
        AssetClass.GOLD,
        Decimal("2"),
        Decimal("15500"),
        Decimal("2"),
        Decimal("15500"),
        EntryUnit.GRAM,
        date(2024, 2, 1),
    )

    holding3 = portfolio_holding_repository.create(
        db_session,
        user.id,
        AssetClass.GOLD,
        Decimal("3"),
        Decimal("16000"),
        Decimal("3"),
        Decimal("16000"),
        EntryUnit.GRAM,
        date(2024, 1, 15),
    )

    holdings = portfolio_holding_repository.list_for_user(db_session, user.id)

    assert len(holdings) == 3
    assert holdings[0].id == holding2.id  # 2024-02-01 (newest)
    assert holdings[1].id == holding3.id  # 2024-01-15
    assert holdings[2].id == holding1.id  # 2024-01-01


@pytest.mark.db
def test_portfolio_holding_repository_pagination(db_session):
    """Test pagination with limit and offset."""
    user = user_repository.create(db_session, "page_user", "page@example.com", None)

    for i in range(5):
        portfolio_holding_repository.create(
            db_session,
            user.id,
            AssetClass.GOLD,
            Decimal("1"),
            Decimal("15000"),
            Decimal("1"),
            Decimal("15000"),
            EntryUnit.GRAM,
            date(2024, 1, i + 1),
        )

    page1 = portfolio_holding_repository.list_for_user(db_session, user.id, limit=2, offset=0)
    assert len(page1) == 2

    page2 = portfolio_holding_repository.list_for_user(db_session, user.id, limit=2, offset=2)
    assert len(page2) == 2

    page3 = portfolio_holding_repository.list_for_user(db_session, user.id, limit=2, offset=4)
    assert len(page3) == 1


@pytest.mark.db
def test_portfolio_holding_repository_delete_tenant_isolation(db_session):
    """Test that user A cannot delete user B's holding."""
    user_a = user_repository.create(db_session, "del_a", "dela@example.com", None)
    user_b = user_repository.create(db_session, "del_b", "delb@example.com", None)

    holding_a = portfolio_holding_repository.create(
        db_session,
        user_a.id,
        AssetClass.GOLD,
        Decimal("1"),
        Decimal("15000"),
        Decimal("1"),
        Decimal("15000"),
        EntryUnit.GRAM,
        datetime.now(tz=UTC).date(),
    )

    # User B tries to delete user A's holding
    result = portfolio_holding_repository.delete_for_user(db_session, holding_a.id, user_b.id)
    assert result is False

    # Holding should still exist
    retrieved = portfolio_holding_repository.get_for_user(db_session, holding_a.id, user_a.id)
    assert retrieved is not None


@pytest.mark.db
def test_gold_price_history_upsert(db_session):
    """Test that upsert_by_date inserts and updates correctly."""
    # First insert
    price1 = gold_price_history_repository.upsert_by_date(
        db_session,
        date(2024, 1, 1),
        Decimal("15000"),
        PriceSource.SEED,
        Decimal("2000"),
        Decimal("280"),
    )

    assert price1.price_date == date(2024, 1, 1)
    assert price1.pkr_per_gram == Decimal("15000")
    assert price1.source == PriceSource.SEED

    price1_id = price1.id

    # Second upsert should update
    price2 = gold_price_history_repository.upsert_by_date(
        db_session,
        date(2024, 1, 1),
        Decimal("15100"),
        PriceSource.LIVE_API,
        Decimal("2010"),
        Decimal("281"),
    )

    assert price2.id == price1_id  # Same row
    assert price2.pkr_per_gram == Decimal("15100")
    assert price2.source == PriceSource.LIVE_API


@pytest.mark.db
def test_gold_price_history_get_latest(db_session, clean_gold_history):
    """Test get_latest returns the most recent price."""
    gold_price_history_repository.upsert_by_date(
        db_session,
        date(2024, 1, 1),
        Decimal("15000"),
        PriceSource.SEED,
    )

    gold_price_history_repository.upsert_by_date(
        db_session,
        date(2024, 2, 1),
        Decimal("15500"),
        PriceSource.LIVE_API,
    )

    gold_price_history_repository.upsert_by_date(
        db_session,
        date(2024, 1, 15),
        Decimal("15200"),
        PriceSource.SEED,
    )

    latest = gold_price_history_repository.get_latest(db_session)

    assert latest is not None
    assert latest.price_date == date(2024, 2, 1)
    assert latest.pkr_per_gram == Decimal("15500")


@pytest.mark.db
def test_gold_price_history_get_on_or_before(db_session):
    """Test get_on_or_before picks the latest price on or before a date."""
    gold_price_history_repository.upsert_by_date(
        db_session,
        date(2024, 1, 1),
        Decimal("15000"),
        PriceSource.SEED,
    )

    gold_price_history_repository.upsert_by_date(
        db_session,
        date(2024, 1, 15),
        Decimal("15200"),
        PriceSource.SEED,
    )

    gold_price_history_repository.upsert_by_date(
        db_session,
        date(2024, 2, 1),
        Decimal("15500"),
        PriceSource.SEED,
    )

    # Exact date match
    result1 = gold_price_history_repository.get_on_or_before(db_session, date(2024, 1, 15))
    assert result1 is not None
    assert result1.price_date == date(2024, 1, 15)

    # Between dates
    result2 = gold_price_history_repository.get_on_or_before(db_session, date(2024, 1, 20))
    assert result2 is not None
    assert result2.price_date == date(2024, 1, 15)

    # Before all dates
    result3 = gold_price_history_repository.get_on_or_before(db_session, date(2023, 12, 31))
    assert result3 is None


@pytest.mark.db
def test_gold_price_history_list_between(db_session):
    """Test list_between returns prices in ascending order."""
    gold_price_history_repository.upsert_by_date(
        db_session,
        date(2024, 1, 1),
        Decimal("15000"),
        PriceSource.SEED,
    )

    gold_price_history_repository.upsert_by_date(
        db_session,
        date(2024, 1, 15),
        Decimal("15200"),
        PriceSource.SEED,
    )

    gold_price_history_repository.upsert_by_date(
        db_session,
        date(2024, 2, 1),
        Decimal("15500"),
        PriceSource.SEED,
    )

    gold_price_history_repository.upsert_by_date(
        db_session,
        date(2024, 2, 15),
        Decimal("15600"),
        PriceSource.SEED,
    )

    prices = gold_price_history_repository.list_between(
        db_session, date(2024, 1, 10), date(2024, 2, 5)
    )

    assert len(prices) == 2
    assert prices[0].price_date == date(2024, 1, 15)  # Ascending
    assert prices[1].price_date == date(2024, 2, 1)


@pytest.mark.db
def test_chat_session_repository_tenant_isolation(db_session):
    """Test that user A cannot access user B's chat sessions."""
    user_a = user_repository.create(db_session, "chat_a", "chata@example.com", None)
    user_b = user_repository.create(db_session, "chat_b", "chatb@example.com", None)

    session_a = chat_session_repository.create(db_session, user_a.id, "Session A")

    # User B tries to get user A's session
    retrieved = chat_session_repository.get_for_user(db_session, session_a.id, user_b.id)
    assert retrieved is None

    # User A can get their own session
    retrieved2 = chat_session_repository.get_for_user(db_session, session_a.id, user_a.id)
    assert retrieved2 is not None
    assert retrieved2.id == session_a.id


@pytest.mark.db
def test_chat_session_repository_list_ordering(db_session):
    """Test that list_for_user returns newest updated first."""
    import time

    user = user_repository.create(db_session, "chat_list", "chatlist@example.com", None)

    session1 = chat_session_repository.create(db_session, user.id, "First")
    time.sleep(0.01)
    session2 = chat_session_repository.create(db_session, user.id, "Second")
    time.sleep(0.01)
    session3 = chat_session_repository.create(db_session, user.id, "Third")

    # Touch session1 to make it newest
    time.sleep(0.01)
    chat_session_repository.touch(db_session, session1.id, user.id)

    sessions = chat_session_repository.list_for_user(db_session, user.id)

    assert len(sessions) == 3
    assert sessions[0].id == session1.id  # Most recently updated
    assert sessions[1].id == session3.id
    assert sessions[2].id == session2.id


@pytest.mark.db
def test_chat_message_repository_list_for_session_chronological(db_session):
    """Test that list_for_session returns messages in chronological order."""
    user = user_repository.create(db_session, "msg_user", "msg@example.com", None)
    session = chat_session_repository.create(db_session, user.id)

    msg1 = chat_message_repository.add(db_session, session.id, MessageSender.USER, "First")
    msg2 = chat_message_repository.add(db_session, session.id, MessageSender.AI, "Second")
    msg3 = chat_message_repository.add(db_session, session.id, MessageSender.USER, "Third")

    messages = chat_message_repository.list_for_session(db_session, session.id)

    assert len(messages) == 3
    assert messages[0].id == msg1.id
    assert messages[1].id == msg2.id
    assert messages[2].id == msg3.id


@pytest.mark.db
def test_chat_message_repository_list_last(db_session):
    """Test that list_last returns the last n messages in chronological order."""
    import time

    user = user_repository.create(db_session, "last_user", "last@example.com", None)
    session = chat_session_repository.create(db_session, user.id)

    for i in range(10):
        chat_message_repository.add(db_session, session.id, MessageSender.USER, f"Message {i}")
        time.sleep(0.01)

    last_3 = chat_message_repository.list_last(db_session, session.id, 3)

    assert len(last_3) == 3
    assert last_3[0].content == "Message 7"
    assert last_3[1].content == "Message 8"
    assert last_3[2].content == "Message 9"
