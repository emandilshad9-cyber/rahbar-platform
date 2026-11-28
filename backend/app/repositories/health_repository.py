"""Health check repository for database connectivity."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Session


def ping(session: Session) -> bool:
    """Ping database to check connectivity."""
    try:
        session.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
