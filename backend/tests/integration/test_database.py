"""Integration tests for database functionality."""

from __future__ import annotations

import pytest
from sqlalchemy import text


@pytest.mark.db
def test_select_1_works(db_session):
    """Test that SELECT 1 works with real PostgreSQL."""
    result = db_session.execute(text("SELECT 1"))
    value = result.scalar()
    assert value == 1


@pytest.mark.db
def test_get_db_closes_session(initialized_db):
    """Test that get_db closes the session."""
    from app.core import database
    from app.core.database import get_db

    gen = get_db()
    session = next(gen)

    session.execute(text("SELECT 1"))
    assert session.in_transaction() is True

    with pytest.raises(StopIteration):
        next(gen)

    assert session.in_transaction() is False
    engine = database.get_engine()
    assert engine.pool.checkedout() == 0


@pytest.mark.db
def test_get_db_rolls_back_on_error(initialized_db):
    """Test that get_db rolls back on error."""
    from app.core import database
    from app.core.database import get_db

    gen = get_db()
    session = next(gen)

    session.execute(text("SELECT 1"))
    assert session.in_transaction() is True

    with pytest.raises(RuntimeError, match="Test error"):
        gen.throw(RuntimeError("Test error"))

    assert session.in_transaction() is False
    engine = database.get_engine()
    assert engine.pool.checkedout() == 0
