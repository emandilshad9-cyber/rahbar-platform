"""Database session management with sync SQLAlchemy."""

from __future__ import annotations

from collections.abc import Generator
from typing import TYPE_CHECKING

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

if TYPE_CHECKING:
    from app.core.config import Settings

# Database connection timeout in seconds
DB_CONNECT_TIMEOUT_SECONDS = 3

# Global engine and session factory (initialized lazily)
_engine = None
_SessionLocal = None


def init_db(settings: Settings) -> None:
    """Initialize database engine and session factory."""
    global _engine, _SessionLocal

    _engine = create_engine(
        settings.DATABASE_URL,
        pool_pre_ping=True,
        pool_timeout=5,  # Bounded timeout waiting for a connection from the pool
        connect_args={"connect_timeout": DB_CONNECT_TIMEOUT_SECONDS},
    )

    _SessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=_engine,
    )


def get_engine():  # noqa: ANN201
    """Get the database engine."""
    if _engine is None:
        raise RuntimeError("Database not initialized. Call init_db() first.")
    return _engine


def get_session_local():  # noqa: ANN201
    """Get the session factory."""
    if _SessionLocal is None:
        raise RuntimeError("Database not initialized. Call init_db() first.")
    return _SessionLocal


def get_db() -> Generator[Session, None, None]:
    """Dependency to get database session."""
    SessionLocal = get_session_local()
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def dispose_engine() -> None:
    """Dispose of the database engine and reset state."""
    global _engine, _SessionLocal
    if _engine is not None:
        _engine.dispose()
        _engine = None
    _SessionLocal = None


def close_db() -> None:
    """Close database (alias for dispose_engine for compatibility)."""
    dispose_engine()
