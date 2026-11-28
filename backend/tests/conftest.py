"""Pytest configuration and fixtures."""

from __future__ import annotations

import os
from collections.abc import Generator
from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

if TYPE_CHECKING:
    from app.core.config import Settings

# Set safe test defaults before importing app
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("FIREBASE_PROJECT_ID", "test-project")
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
)

from app.core.config import Settings as SettingsClass
from app.main import create_app


@pytest.fixture
def settings_factory(monkeypatch):
    """Factory for creating clean Settings instances."""

    def _make_settings(**overrides) -> Settings:
        # Clear all 23 environment variables to ensure a clean slate
        env_vars = [
            "APP_ENV",
            "LOG_LEVEL",
            "CORS_ORIGINS",
            "DATABASE_URL",
            "FIREBASE_PROJECT_ID",
            "GOOGLE_APPLICATION_CREDENTIALS",
            "LLM_PROVIDER",
            "LLM_API_KEY",
            "LLM_MODEL",
            "LLM_TIMEOUT_SECONDS",
            "EMBEDDING_PROVIDER",
            "EMBEDDING_MODEL",
            "CHROMA_PERSIST_DIR",
            "RAG_TOP_K",
            "RAG_MIN_SIMILARITY",
            "CHAT_MAX_QUERY_CHARS",
            "GOLD_PROVIDER",
            "GOLD_API_KEY",
            "FX_PROVIDER",
            "FX_API_KEY",
            "GOLD_PRICE_TTL_SECONDS",
            "RATE_LIMIT_CHAT_PER_MINUTE",
            "RATE_LIMIT_CHAT_PER_DAY",
        ]
        for var in env_vars:
            monkeypatch.delenv(var, raising=False)

        # Build Settings without .env file
        return SettingsClass(
            _env_file=None,
            **overrides,
        )

    return _make_settings


@pytest.fixture
def test_app(settings_factory):
    """Create test FastAPI app."""
    settings = settings_factory(
        DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
        FIREBASE_PROJECT_ID="test-project",
    )
    return create_app(settings)


@pytest.fixture
def client(test_app) -> TestClient:
    """Create test client."""
    return TestClient(test_app, raise_server_exceptions=False)


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    """Provide a database session for tests marked with @pytest.mark.db.

    Fails with a clear message if PostgreSQL is unreachable.
    """
    from sqlalchemy import text
    from sqlalchemy.engine import make_url
    from sqlalchemy.exc import OperationalError

    database_url = os.environ.get(
        "DATABASE_URL",
        "postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
    )

    try:
        engine = create_engine(database_url, pool_pre_ping=True)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except OperationalError as e:
        url = make_url(database_url)
        pytest.fail(
            f"Cannot connect to PostgreSQL at {url.host}:{url.port}/{url.database}. "
            f"Ensure PostgreSQL is running (docker compose up -d). "
            f"Error: {type(e).__name__}: {str(e)[:100]}"
        )

    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = SessionLocal()

    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture
def initialized_db(settings_factory):
    """Initialize database module state for tests that use get_db."""
    from app.core import database

    database_url = os.environ.get(
        "DATABASE_URL",
        "postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
    )

    settings = settings_factory(
        DATABASE_URL=database_url,
        FIREBASE_PROJECT_ID="test-project",
    )

    database.init_db(settings)
    yield
    database.dispose_engine()
