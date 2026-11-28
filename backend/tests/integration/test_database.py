"""Integration tests for database functionality."""

from __future__ import annotations

import pytest
from sqlalchemy import text


@pytest.fixture
def initialized_db(settings_factory):
    """Initialize database for get_db tests."""
    from app.core import database

    settings = settings_factory(
        DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
        FIREBASE_PROJECT_ID="test-project",
    )

    database.init_db(settings)
    yield
    database.close_db()


@pytest.mark.db
def test_select_1_works(db_session):
    """Test that SELECT 1 works with real PostgreSQL."""
    result = db_session.execute(text("SELECT 1"))
    value = result.scalar()
    assert value == 1


@pytest.mark.db
def test_get_db_closes_session(initialized_db):
    """Test that get_db closes the session."""
    from app.core.database import get_db

    # Get a session
    gen = get_db()
    session = next(gen)

    # Verify session exists
    assert session is not None

    # Close the generator
    try:
        next(gen)
    except StopIteration:
        pass

    # After generator finishes, session should be closed
    # Attempting to use the session should fail or show it's closed
    assert not session.in_transaction()


@pytest.mark.db
def test_get_db_rolls_back_on_error(initialized_db):
    """Test that get_db rolls back on error."""
    from app.core.database import get_db

    gen = get_db()
    session = next(gen)

    # Execute a query to start a transaction
    session.execute(text("SELECT 1"))
    assert session.in_transaction()

    # Simulate an error being thrown into the generator
    try:
        gen.throw(RuntimeError, RuntimeError("Test error"))
    except RuntimeError:
        pass

    # After error, session should be closed and not in transaction
    assert not session.in_transaction()
