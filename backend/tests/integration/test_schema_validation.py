"""Integration tests for schema validation and database alignment."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

import pytest
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from sqlalchemy import text

from app.core.enums import (
    AssetClass,
    EntryUnit,
    Horizon,
    RiskTolerance,
)
from app.models import Base, PortfolioHolding, User
from app.repositories import (
    chat_session_repository,
    financial_profile_repository,
    user_repository,
)


@pytest.mark.db
def test_all_timestamp_columns_are_timestamptz(db_session):
    """Test that all created_at and updated_at columns are timestamp with time zone."""
    result = db_session.execute(
        text(
            """
            SELECT table_name, column_name, data_type
            FROM information_schema.columns
            WHERE table_schema = 'public'
            AND column_name IN ('created_at', 'updated_at')
            ORDER BY table_name, column_name
            """
        )
    )

    for row in result:
        table_name, column_name, data_type = row
        assert data_type == "timestamp with time zone", (
            f"{table_name}.{column_name} has type '{data_type}', "
            f"expected 'timestamp with time zone'"
        )


@pytest.mark.db
def test_desc_indexes_exist_correctly(db_session):
    """Test that DESC indexes are created with correct sort order."""
    result = db_session.execute(
        text(
            """
            SELECT indexname, indexdef
            FROM pg_indexes
            WHERE indexname IN (
                'ix_chat_sessions_user_id_updated_at_desc',
                'ix_gold_price_history_price_date_desc'
            )
            ORDER BY indexname
            """
        )
    )

    indexes = {row[0]: row[1] for row in result}

    assert "ix_chat_sessions_user_id_updated_at_desc" in indexes
    assert "DESC" in indexes["ix_chat_sessions_user_id_updated_at_desc"]

    assert "ix_gold_price_history_price_date_desc" in indexes
    assert "DESC" in indexes["ix_gold_price_history_price_date_desc"]


@pytest.mark.db
def test_gold_price_history_has_exactly_one_unique_index_on_price_date(db_session):
    """Test that gold_price_history has exactly one unique index on price_date."""
    result = db_session.execute(
        text(
            """
            SELECT indexname, indexdef
            FROM pg_indexes
            WHERE tablename = 'gold_price_history'
            AND indexdef LIKE '%price_date%'
            AND indexdef LIKE '%UNIQUE%'
            """
        )
    )

    unique_indexes = list(result)
    assert len(unique_indexes) == 1, (
        f"Expected exactly 1 unique index on price_date, found {len(unique_indexes)}: "
        f"{[idx[0] for idx in unique_indexes]}"
    )

    assert unique_indexes[0][0] == "ix_gold_price_history_price_date_desc"


@pytest.mark.db
def test_models_match_database_schema(db_session):
    """Test that ORM models match the migrated database schema using alembic autogenerate."""
    connection = db_session.get_bind()
    context = MigrationContext.configure(connection)
    diff = compare_metadata(context, Base.metadata)

    assert len(diff) == 0, f"Model-database mismatch detected: {diff}"


@pytest.mark.db
def test_created_at_is_timezone_aware_after_reload(db_session):
    """Test that created_at timestamps are timezone-aware after reloading from database."""
    user = User(auth_uid="tzaware_test", email="tzaware@example.com")
    db_session.add(user)
    db_session.flush()

    db_session.expire_all()
    reloaded = db_session.get(User, user.id)

    assert reloaded is not None
    assert reloaded.created_at.tzinfo is not None


@pytest.mark.db
def test_financial_profile_replace_updates_updated_at(db_session):
    """Test that financial_profile_repository.replace updates the updated_at timestamp."""
    user = user_repository.create(db_session, "replace_ts_user", "replacets@example.com", None)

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

    original_updated_at = profile.updated_at

    import time

    time.sleep(0.01)

    replaced = financial_profile_repository.replace(
        db_session,
        user.id,
        Decimal("60000"),
        Decimal("35000"),
        3,
        Decimal("150000"),
        RiskTolerance.GROWTH,
        Horizon.LONG_TERM,
    )

    assert replaced.updated_at > original_updated_at


@pytest.mark.db
def test_chat_session_touch_updates_updated_at(db_session):
    """Test that chat_session_repository.touch updates the updated_at timestamp."""
    user = user_repository.create(db_session, "touch_user", "touch@example.com", None)
    session = chat_session_repository.create(db_session, user.id, "Test Session")

    original_updated_at = session.updated_at

    import time

    time.sleep(0.01)

    result = chat_session_repository.touch(db_session, session.id, user.id)
    assert result is True

    db_session.expire_all()
    reloaded = chat_session_repository.get_for_user(db_session, session.id, user.id)

    assert reloaded is not None
    assert reloaded.updated_at > original_updated_at


@pytest.mark.db
def test_chat_session_touch_returns_false_for_nonexistent(db_session):
    """Test that chat_session_repository.touch returns False for nonexistent session."""
    import uuid as uuid_module

    user = user_repository.create(db_session, "touch_fail_user", "touchfail@example.com", None)

    result = chat_session_repository.touch(db_session, uuid_module.uuid4(), user.id)
    assert result is False


@pytest.mark.db
def test_chat_session_delete_for_user(db_session):
    """Test chat_session_repository.delete_for_user."""
    user = user_repository.create(db_session, "del_session_user", "delsession@example.com", None)
    session = chat_session_repository.create(db_session, user.id, "To Delete")

    result = chat_session_repository.delete_for_user(db_session, session.id, user.id)
    assert result is True

    retrieved = chat_session_repository.get_for_user(db_session, session.id, user.id)
    assert retrieved is None


@pytest.mark.db
def test_chat_session_delete_for_user_wrong_user(db_session):
    """Test that delete_for_user returns False for wrong user."""
    user_a = user_repository.create(db_session, "del_a_user", "dela_user@example.com", None)
    user_b = user_repository.create(db_session, "del_b_user", "delb_user@example.com", None)

    session = chat_session_repository.create(db_session, user_a.id, "User A Session")

    result = chat_session_repository.delete_for_user(db_session, session.id, user_b.id)
    assert result is False


@pytest.mark.db
def test_chat_session_list_for_user_pagination(db_session):
    """Test chat_session_repository.list_for_user with limit and offset."""
    import time

    user = user_repository.create(db_session, "paginate_user", "paginate@example.com", None)

    for i in range(5):
        chat_session_repository.create(db_session, user.id, f"Session {i}")
        time.sleep(0.01)

    page1 = chat_session_repository.list_for_user(db_session, user.id, limit=2, offset=0)
    assert len(page1) == 2

    page2 = chat_session_repository.list_for_user(db_session, user.id, limit=2, offset=2)
    assert len(page2) == 2

    page3 = chat_session_repository.list_for_user(db_session, user.id, limit=2, offset=4)
    assert len(page3) == 1


@pytest.mark.db
def test_portfolio_holding_delete_for_user_success(db_session):
    """Test portfolio_holding_repository.delete_for_user success case."""
    from app.repositories import portfolio_holding_repository

    user = user_repository.create(db_session, "del_holding_user", "delholding@example.com", None)

    holding = portfolio_holding_repository.create(
        db_session,
        user.id,
        AssetClass.GOLD,
        Decimal("10"),
        Decimal("15000"),
        Decimal("10"),
        Decimal("15000"),
        EntryUnit.GRAM,
        datetime.now(tz=UTC).date(),
    )

    result = portfolio_holding_repository.delete_for_user(db_session, holding.id, user.id)
    assert result is True

    retrieved = portfolio_holding_repository.get_for_user(db_session, holding.id, user.id)
    assert retrieved is None


@pytest.mark.db
def test_financial_profile_replace_creates_if_missing(db_session):
    """Test that replace creates a profile if none exists."""
    user = user_repository.create(db_session, "replace_new_user", "replacenew@example.com", None)

    profile = financial_profile_repository.replace(
        db_session,
        user.id,
        Decimal("50000"),
        Decimal("30000"),
        2,
        Decimal("100000"),
        RiskTolerance.MODERATE,
        Horizon.MEDIUM_TERM,
    )

    assert profile is not None
    assert profile.user_id == user.id
    assert profile.monthly_income == Decimal("50000")


@pytest.mark.db
def test_holding_tola_precision_round_trip(db_session):
    """Test 2 TOLA at 400000 PKR precision round-trip."""
    user = user_repository.create(db_session, "tola_user", "tola@example.com", None)

    TOLA_GRAMS = Decimal("11.6638038")
    entered_quantity = Decimal("2")
    entered_price = Decimal("400000")
    canonical_quantity = entered_quantity * TOLA_GRAMS

    holding = PortfolioHolding(
        user_id=user.id,
        asset_class=AssetClass.GOLD,
        quantity=canonical_quantity,
        buy_price_pkr=entered_price / TOLA_GRAMS,
        entered_quantity=entered_quantity,
        entered_price_pkr=entered_price,
        entered_unit=EntryUnit.TOLA,
        purchase_date=datetime.now(tz=UTC).date(),
    )
    db_session.add(holding)
    db_session.flush()

    db_session.expire_all()
    retrieved = db_session.get(PortfolioHolding, holding.id)

    assert retrieved is not None
    assert isinstance(retrieved.quantity, Decimal)
    assert isinstance(retrieved.entered_quantity, Decimal)
    assert isinstance(retrieved.entered_price_pkr, Decimal)

    assert retrieved.entered_quantity == Decimal("2")
    assert retrieved.entered_price_pkr == Decimal("400000")

    invested = retrieved.entered_quantity * retrieved.entered_price_pkr
    assert invested == Decimal("800000")

    expected_canonical_qty = Decimal("23.3276076")
    assert abs(retrieved.quantity - expected_canonical_qty) < Decimal("0.0000001")
