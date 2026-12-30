"""Unit tests for configuration validation."""

from __future__ import annotations

import os

import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_valid_minimal_settings(settings_factory):
    """Test valid minimal configuration."""
    settings = settings_factory(
        DATABASE_URL="postgresql://user:pass@localhost/db",
        FIREBASE_PROJECT_ID="test-project",
    )
    assert settings.DATABASE_URL == "postgresql://user:pass@localhost/db"
    assert settings.FIREBASE_PROJECT_ID == "test-project"


def test_missing_database_url_raises_error(settings_factory):
    """Test that missing DATABASE_URL raises ValidationError."""
    with pytest.raises(ValidationError) as exc_info:
        settings_factory(FIREBASE_PROJECT_ID="test-project")

    assert "DATABASE_URL" in str(exc_info.value)


def test_missing_firebase_project_id_raises_error(settings_factory):
    """Test that missing FIREBASE_PROJECT_ID raises ValidationError."""
    with pytest.raises(ValidationError) as exc_info:
        settings_factory(DATABASE_URL="postgresql://localhost/db")

    assert "FIREBASE_PROJECT_ID" in str(exc_info.value)


def test_sqlite_url_rejected(settings_factory):
    """Test that SQLite URLs are rejected."""
    with pytest.raises(ValidationError) as exc_info:
        settings_factory(
            DATABASE_URL="sqlite:///./test.db",
            FIREBASE_PROJECT_ID="test-project",
        )

    assert "postgresql://" in str(exc_info.value).lower()


def test_non_postgres_url_rejected(settings_factory):
    """Test that non-PostgreSQL URLs are rejected."""
    with pytest.raises(ValidationError) as exc_info:
        settings_factory(
            DATABASE_URL="mysql://user:pass@localhost/db",
            FIREBASE_PROJECT_ID="test-project",
        )

    assert "postgresql://" in str(exc_info.value).lower()


def test_postgresql_prefix_accepted(settings_factory):
    """Test that postgresql:// prefix is accepted."""
    settings = settings_factory(
        DATABASE_URL="postgresql://user:pass@localhost/db",
        FIREBASE_PROJECT_ID="test-project",
    )
    assert settings.DATABASE_URL.startswith("postgresql://")


def test_postgresql_psycopg_prefix_accepted(settings_factory):
    """Test that postgresql+psycopg:// prefix is accepted."""
    settings = settings_factory(
        DATABASE_URL="postgresql+psycopg://user:pass@localhost/db",
        FIREBASE_PROJECT_ID="test-project",
    )
    assert settings.DATABASE_URL.startswith("postgresql+psycopg://")


def test_cors_origins_as_comma_separated_string(settings_factory):
    """Test CORS origins as comma-separated string."""
    settings = settings_factory(
        DATABASE_URL="postgresql://localhost/db",
        FIREBASE_PROJECT_ID="test",
        CORS_ORIGINS="http://localhost:3000,http://localhost:3001",
    )
    assert settings.CORS_ORIGINS == ["http://localhost:3000", "http://localhost:3001"]


def test_cors_origins_as_json_list(settings_factory):
    """Test CORS origins as JSON list."""
    settings = settings_factory(
        DATABASE_URL="postgresql://localhost/db",
        FIREBASE_PROJECT_ID="test",
        CORS_ORIGINS=["http://localhost:3000", "http://localhost:3001"],
    )
    assert settings.CORS_ORIGINS == ["http://localhost:3000", "http://localhost:3001"]


def test_cors_origins_single_origin(settings_factory):
    """Test CORS origins with single origin."""
    settings = settings_factory(
        DATABASE_URL="postgresql://localhost/db",
        FIREBASE_PROJECT_ID="test",
        CORS_ORIGINS="http://localhost:3000",
    )
    assert settings.CORS_ORIGINS == ["http://localhost:3000"]


def test_cors_origins_strips_whitespace(settings_factory):
    """Test CORS origins strips whitespace."""
    settings = settings_factory(
        DATABASE_URL="postgresql://localhost/db",
        FIREBASE_PROJECT_ID="test",
        CORS_ORIGINS="  http://localhost:3000  ,  http://localhost:3001  ",
    )
    assert settings.CORS_ORIGINS == ["http://localhost:3000", "http://localhost:3001"]


def test_cors_origins_empty_rejected(settings_factory):
    """Test that empty CORS_ORIGINS is rejected."""
    with pytest.raises(ValidationError) as exc_info:
        settings_factory(
            DATABASE_URL="postgresql://localhost/db",
            FIREBASE_PROJECT_ID="test",
            CORS_ORIGINS="",
        )

    assert "empty" in str(exc_info.value).lower()


def test_cors_origins_wildcard_rejected(settings_factory):
    """Test that wildcard '*' in CORS_ORIGINS is rejected."""
    with pytest.raises(ValidationError) as exc_info:
        settings_factory(
            DATABASE_URL="postgresql://localhost/db",
            FIREBASE_PROJECT_ID="test",
            CORS_ORIGINS="*",
        )

    assert "wildcard" in str(exc_info.value).lower()


def test_invalid_app_env_rejected(settings_factory):
    """Test that invalid APP_ENV is rejected."""
    with pytest.raises(ValidationError) as exc_info:
        settings_factory(
            DATABASE_URL="postgresql://localhost/db",
            FIREBASE_PROJECT_ID="test",
            APP_ENV="invalid",
        )

    assert "APP_ENV" in str(exc_info.value) or "invalid" in str(exc_info.value)


def test_log_level_lowercase_accepted(settings_factory):
    """Test that lowercase LOG_LEVEL is accepted and normalized."""
    settings = settings_factory(
        DATABASE_URL="postgresql://localhost/db",
        FIREBASE_PROJECT_ID="test",
        LOG_LEVEL="debug",
    )
    assert settings.LOG_LEVEL == "DEBUG"


def test_invalid_log_level_rejected(settings_factory):
    """Test that invalid LOG_LEVEL is rejected."""
    with pytest.raises(ValidationError) as exc_info:
        settings_factory(
            DATABASE_URL="postgresql://localhost/db",
            FIREBASE_PROJECT_ID="test",
            LOG_LEVEL="INVALID",
        )

    assert "LOG_LEVEL" in str(exc_info.value)


def test_gemini_without_api_key_rejected(settings_factory):
    """Test that gemini provider without API key is rejected."""
    with pytest.raises(ValidationError) as exc_info:
        settings_factory(
            DATABASE_URL="postgresql://localhost/db",
            FIREBASE_PROJECT_ID="test",
            LLM_PROVIDER="gemini",
            LLM_API_KEY="",
            LLM_MODEL="gemini-2.5-flash",
        )

    assert "LLM_API_KEY" in str(exc_info.value)


def test_gemini_without_model_rejected(settings_factory):
    """Test that gemini provider without model is rejected."""
    with pytest.raises(ValidationError) as exc_info:
        settings_factory(
            DATABASE_URL="postgresql://localhost/db",
            FIREBASE_PROJECT_ID="test",
            LLM_PROVIDER="gemini",
            LLM_API_KEY="test-key",
            LLM_MODEL="",
        )

    assert "LLM_MODEL" in str(exc_info.value)


def test_metals_dev_without_api_key_rejected(settings_factory):
    """Test that metals_dev provider without API key is rejected."""
    with pytest.raises(ValidationError) as exc_info:
        settings_factory(
            DATABASE_URL="postgresql://localhost/db",
            FIREBASE_PROJECT_ID="test",
            GOLD_PROVIDER="metals_dev",
            GOLD_API_KEY="",
        )

    assert "GOLD_API_KEY" in str(exc_info.value)


def test_secret_str_hidden_in_repr(settings_factory):
    """Test that SecretStr values are hidden in repr."""
    settings = settings_factory(
        DATABASE_URL="postgresql://localhost/db",
        FIREBASE_PROJECT_ID="test",
        LLM_API_KEY="secret-key-123",
    )
    settings_repr = repr(settings)
    assert "secret-key-123" not in settings_repr
    assert "**********" in settings_repr


def test_secret_str_hidden_in_str(settings_factory):
    """Test that SecretStr values are hidden in str."""
    settings = settings_factory(
        DATABASE_URL="postgresql://localhost/db",
        FIREBASE_PROJECT_ID="test",
        LLM_API_KEY="secret-key-123",
    )
    settings_str = str(settings)
    assert "secret-key-123" not in settings_str


def test_rag_top_k_boundaries(settings_factory):
    """Test RAG_TOP_K boundary validation."""
    # 0 rejected
    with pytest.raises(ValidationError):
        settings_factory(
            DATABASE_URL="postgresql://localhost/db",
            FIREBASE_PROJECT_ID="test",
            RAG_TOP_K=0,
        )

    # 1 accepted
    settings = settings_factory(
        DATABASE_URL="postgresql://localhost/db",
        FIREBASE_PROJECT_ID="test",
        RAG_TOP_K=1,
    )
    assert settings.RAG_TOP_K == 1

    # 20 accepted
    settings = settings_factory(
        DATABASE_URL="postgresql://localhost/db",
        FIREBASE_PROJECT_ID="test",
        RAG_TOP_K=20,
    )
    assert settings.RAG_TOP_K == 20

    # 21 rejected
    with pytest.raises(ValidationError):
        settings_factory(
            DATABASE_URL="postgresql://localhost/db",
            FIREBASE_PROJECT_ID="test",
            RAG_TOP_K=21,
        )


def test_rag_min_similarity_boundaries(settings_factory):
    """Test RAG_MIN_SIMILARITY boundary validation."""
    # -0.1 rejected
    with pytest.raises(ValidationError):
        settings_factory(
            DATABASE_URL="postgresql://localhost/db",
            FIREBASE_PROJECT_ID="test",
            RAG_MIN_SIMILARITY=-0.1,
        )

    # 0 accepted
    settings = settings_factory(
        DATABASE_URL="postgresql://localhost/db",
        FIREBASE_PROJECT_ID="test",
        RAG_MIN_SIMILARITY=0.0,
    )
    assert settings.RAG_MIN_SIMILARITY == 0.0

    # 1 accepted
    settings = settings_factory(
        DATABASE_URL="postgresql://localhost/db",
        FIREBASE_PROJECT_ID="test",
        RAG_MIN_SIMILARITY=1.0,
    )
    assert settings.RAG_MIN_SIMILARITY == 1.0

    # 1.1 rejected
    with pytest.raises(ValidationError):
        settings_factory(
            DATABASE_URL="postgresql://localhost/db",
            FIREBASE_PROJECT_ID="test",
            RAG_MIN_SIMILARITY=1.1,
        )


def test_chat_max_query_chars_boundaries(settings_factory):
    """Test CHAT_MAX_QUERY_CHARS boundary validation."""
    # 99 rejected
    with pytest.raises(ValidationError):
        settings_factory(
            DATABASE_URL="postgresql://localhost/db",
            FIREBASE_PROJECT_ID="test",
            CHAT_MAX_QUERY_CHARS=99,
        )

    # 100 accepted
    settings = settings_factory(
        DATABASE_URL="postgresql://localhost/db",
        FIREBASE_PROJECT_ID="test",
        CHAT_MAX_QUERY_CHARS=100,
    )
    assert settings.CHAT_MAX_QUERY_CHARS == 100

    # 5000 accepted
    settings = settings_factory(
        DATABASE_URL="postgresql://localhost/db",
        FIREBASE_PROJECT_ID="test",
        CHAT_MAX_QUERY_CHARS=5000,
    )
    assert settings.CHAT_MAX_QUERY_CHARS == 5000

    # 5001 rejected
    with pytest.raises(ValidationError):
        settings_factory(
            DATABASE_URL="postgresql://localhost/db",
            FIREBASE_PROJECT_ID="test",
            CHAT_MAX_QUERY_CHARS=5001,
        )


def test_gold_price_ttl_seconds_boundaries(settings_factory):
    """Test GOLD_PRICE_TTL_SECONDS boundary validation."""
    # 59 rejected
    with pytest.raises(ValidationError):
        settings_factory(
            DATABASE_URL="postgresql://localhost/db",
            FIREBASE_PROJECT_ID="test",
            GOLD_PRICE_TTL_SECONDS=59,
        )

    # 60 accepted
    settings = settings_factory(
        DATABASE_URL="postgresql://localhost/db",
        FIREBASE_PROJECT_ID="test",
        GOLD_PRICE_TTL_SECONDS=60,
    )
    assert settings.GOLD_PRICE_TTL_SECONDS == 60


def test_rate_limit_boundaries(settings_factory):
    """Test rate limit boundary validation."""
    # 0 rejected for per_minute
    with pytest.raises(ValidationError):
        settings_factory(
            DATABASE_URL="postgresql://localhost/db",
            FIREBASE_PROJECT_ID="test",
            RATE_LIMIT_CHAT_PER_MINUTE=0,
        )

    # 1 accepted
    settings = settings_factory(
        DATABASE_URL="postgresql://localhost/db",
        FIREBASE_PROJECT_ID="test",
        RATE_LIMIT_CHAT_PER_MINUTE=1,
    )
    assert settings.RATE_LIMIT_CHAT_PER_MINUTE == 1

    # 0 rejected for per_day
    with pytest.raises(ValidationError):
        settings_factory(
            DATABASE_URL="postgresql://localhost/db",
            FIREBASE_PROJECT_ID="test",
            RATE_LIMIT_CHAT_PER_DAY=0,
        )


def test_llm_timeout_seconds_boundaries(settings_factory):
    """Test LLM_TIMEOUT_SECONDS boundary validation."""
    # 0 rejected
    with pytest.raises(ValidationError):
        settings_factory(
            DATABASE_URL="postgresql://localhost/db",
            FIREBASE_PROJECT_ID="test",
            LLM_TIMEOUT_SECONDS=0,
        )

    # 1 accepted
    settings = settings_factory(
        DATABASE_URL="postgresql://localhost/db",
        FIREBASE_PROJECT_ID="test",
        LLM_TIMEOUT_SECONDS=1,
    )
    assert settings.LLM_TIMEOUT_SECONDS == 1


def test_settings_field_set_equals_expected():
    """Test that Settings fields equal the expected 23 names."""
    expected_fields = {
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
        "INGESTION_MAX_FILE_SIZE_MB",
        "INGESTION_ALLOWED_EXTENSIONS",
        "INGESTION_STAGING_DIR",
    }

    actual_fields = set(Settings.model_fields.keys())
    assert actual_fields == expected_fields, f"Field mismatch: {actual_fields ^ expected_fields}"


def test_env_example_matches_settings():
    """Test that .env.example keys match Settings field names."""
    env_example_path = os.path.join(
        os.path.dirname(__file__),
        "..",
        "..",
        ".env.example",
    )

    with open(env_example_path) as f:
        lines = f.readlines()

    # Extract keys (lines with = that are not comments)
    env_keys = set()
    for line in lines:
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key = line.split("=")[0].strip()
            env_keys.add(key)

    settings_fields = set(Settings.model_fields.keys())

    assert env_keys == settings_fields, (
        f"Keys in .env.example do not match Settings fields. "
        f"Missing from .env.example: {settings_fields - env_keys}. "
        f"Extra in .env.example: {env_keys - settings_fields}"
    )

    # Test that .env.example values can build a valid Settings
    with open(env_example_path) as f:
        content = f.read()

    # Parse simple key=value (this is not a full .env parser)
    env_dict = {}
    for line in content.split("\n"):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            env_dict[key.strip()] = value.strip()

    # Build Settings from the example values
    settings = Settings(**env_dict)
    assert settings.DATABASE_URL == "postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar"
    assert settings.FIREBASE_PROJECT_ID == "rahbar-dev"
