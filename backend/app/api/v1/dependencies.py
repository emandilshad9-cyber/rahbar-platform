"""FastAPI dependencies for dependency injection."""

from collections.abc import Generator

from sqlalchemy.orm import Session

from app.core.database import get_db

# Re-export get_db for routers
__all__ = ["get_db_session"]


def get_db_session() -> Generator[Session, None, None]:
    """Get database session dependency."""
    yield from get_db()
