"""Unit tests for database module."""

from __future__ import annotations

import pytest


def test_get_db_raises_without_init():
    """Test that get_db raises RuntimeError when database not initialized."""
    from app.core import database

    # Ensure database is not initialized
    database.close_db()

    # Attempting to get a session should raise RuntimeError
    with pytest.raises(RuntimeError, match="Database not initialized"):
        gen = database.get_db()
        next(gen)
