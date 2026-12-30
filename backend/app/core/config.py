"""Configuration management using pydantic-settings."""

from __future__ import annotations

from functools import lru_cache
from typing import Annotated, Literal

from pydantic import (
    BeforeValidator,
    SecretStr,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, NoDecode


def parse_cors_origins(v: str | list[str]) -> list[str]:
    """Parse CORS origins from comma-separated string or JSON list."""
    if isinstance(v, str):
        origins = [origin.strip() for origin in v.split(",") if origin.strip()]
    elif isinstance(v, list):
        origins = [str(origin).strip() for origin in v if str(origin).strip()]
    else:
        raise ValueError("CORS_ORIGINS must be a comma-separated string or JSON list")

    if not origins:
        raise ValueError("CORS_ORIGINS cannot be empty")

    if "*" in origins:
        raise ValueError("Wildcard '*' is not allowed in CORS_ORIGINS")

    return origins


def parse_extensions(v: str | list[str]) -> list[str]:
    """Parse allowed file extensions from comma-separated string or list."""
    if isinstance(v, str):
        extensions = [ext.strip().lower() for ext in v.split(",") if ext.strip()]
    elif isinstance(v, list):
        extensions = [str(ext).strip().lower() for ext in v if str(ext).strip()]
    else:
        raise ValueError("INGESTION_ALLOWED_EXTENSIONS must be comma-separated or list")

    if not extensions:
        raise ValueError("INGESTION_ALLOWED_EXTENSIONS cannot be empty")

    for ext in extensions:
        if not ext.startswith("."):
            raise ValueError(f"Extension must start with '.': {ext}")

    return extensions


class Settings(BaseSettings):
    """Application settings with fail-fast validation."""

    APP_ENV: Literal["development", "test", "production"] = "development"
    LOG_LEVEL: str = "INFO"
    CORS_ORIGINS: Annotated[list[str], BeforeValidator(parse_cors_origins), NoDecode] = [
        "http://localhost:3000"
    ]

    DATABASE_URL: str

    FIREBASE_PROJECT_ID: str
    GOOGLE_APPLICATION_CREDENTIALS: str = "./secrets/firebase-service-account.json"

    LLM_PROVIDER: Literal["mock", "gemini"] = "mock"
    LLM_API_KEY: SecretStr = SecretStr("")
    LLM_MODEL: str = ""
    LLM_TIMEOUT_SECONDS: int = 30

    EMBEDDING_PROVIDER: Literal["local", "api"] = "local"
    EMBEDDING_MODEL: str = "paraphrase-multilingual-MiniLM-L12-v2"
    CHROMA_PERSIST_DIR: str = "./chroma_data"

    RAG_TOP_K: int = 5
    RAG_MIN_SIMILARITY: float = 0.35
    CHAT_MAX_QUERY_CHARS: int = 1000

    GOLD_PROVIDER: Literal["mock", "metals_dev"] = "mock"
    GOLD_API_KEY: SecretStr = SecretStr("")
    FX_PROVIDER: Literal["mock", "er_api"] = "mock"
    FX_API_KEY: SecretStr = SecretStr("")
    GOLD_PRICE_TTL_SECONDS: int = 28800

    RATE_LIMIT_CHAT_PER_MINUTE: int = 20
    RATE_LIMIT_CHAT_PER_DAY: int = 200

    INGESTION_MAX_FILE_SIZE_MB: int = 10
    INGESTION_ALLOWED_EXTENSIONS: Annotated[
        list[str], BeforeValidator(parse_extensions), NoDecode
    ] = [".txt", ".md", ".pdf", ".docx", ".csv"]
    INGESTION_STAGING_DIR: str = "./staging"

    model_config = {
        "env_file": ".env",
        "extra": "ignore",
    }

    @field_validator("LOG_LEVEL")
    @classmethod
    def normalize_log_level(cls, v: str) -> str:
        """Normalize and validate log level."""
        normalized = v.upper()
        if normalized not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError(
                f"LOG_LEVEL must be one of DEBUG, INFO, WARNING, ERROR, CRITICAL, got {v}"
            )
        return normalized

    @field_validator("DATABASE_URL")
    @classmethod
    def validate_database_url(cls, v: str) -> str:
        """Ensure database URL is PostgreSQL."""
        if not (v.startswith("postgresql://") or v.startswith("postgresql+psycopg://")):
            raise ValueError(
                "DATABASE_URL must start with 'postgresql://' or 'postgresql+psycopg://'"
            )
        return v

    @field_validator("FIREBASE_PROJECT_ID")
    @classmethod
    def validate_firebase_project_id(cls, v: str) -> str:
        """Ensure Firebase project ID is not empty."""
        if not v.strip():
            raise ValueError("FIREBASE_PROJECT_ID cannot be empty")
        return v

    @field_validator("CHROMA_PERSIST_DIR")
    @classmethod
    def validate_chroma_persist_dir(cls, v: str) -> str:
        """Ensure Chroma persist directory is not empty."""
        if not v.strip():
            raise ValueError("CHROMA_PERSIST_DIR cannot be empty")
        return v

    @field_validator("LLM_TIMEOUT_SECONDS")
    @classmethod
    def validate_llm_timeout(cls, v: int) -> int:
        """Ensure LLM timeout is positive."""
        if v <= 0:
            raise ValueError("LLM_TIMEOUT_SECONDS must be greater than 0")
        return v

    @field_validator("RAG_TOP_K")
    @classmethod
    def validate_rag_top_k(cls, v: int) -> int:
        """Ensure RAG_TOP_K is in range 1-20."""
        if not 1 <= v <= 20:
            raise ValueError("RAG_TOP_K must be between 1 and 20")
        return v

    @field_validator("RAG_MIN_SIMILARITY")
    @classmethod
    def validate_rag_min_similarity(cls, v: float) -> float:
        """Ensure RAG_MIN_SIMILARITY is in range 0-1."""
        if not 0 <= v <= 1:
            raise ValueError("RAG_MIN_SIMILARITY must be between 0 and 1")
        return v

    @field_validator("CHAT_MAX_QUERY_CHARS")
    @classmethod
    def validate_chat_max_query_chars(cls, v: int) -> int:
        """Ensure CHAT_MAX_QUERY_CHARS is in range 100-5000."""
        if not 100 <= v <= 5000:
            raise ValueError("CHAT_MAX_QUERY_CHARS must be between 100 and 5000")
        return v

    @field_validator("GOLD_PRICE_TTL_SECONDS")
    @classmethod
    def validate_gold_price_ttl(cls, v: int) -> int:
        """Ensure GOLD_PRICE_TTL_SECONDS is at least 60."""
        if v < 60:
            raise ValueError("GOLD_PRICE_TTL_SECONDS must be at least 60")
        return v

    @field_validator("RATE_LIMIT_CHAT_PER_MINUTE", "RATE_LIMIT_CHAT_PER_DAY")
    @classmethod
    def validate_rate_limits(cls, v: int) -> int:
        """Ensure rate limits are at least 1."""
        if v < 1:
            raise ValueError("Rate limit must be at least 1")
        return v

    @field_validator("INGESTION_MAX_FILE_SIZE_MB")
    @classmethod
    def validate_ingestion_max_file_size(cls, v: int) -> int:
        """Ensure max file size is between 1 and 100 MB."""
        if not 1 <= v <= 100:
            raise ValueError("INGESTION_MAX_FILE_SIZE_MB must be between 1 and 100")
        return v

    @model_validator(mode="after")
    def validate_gemini_requirements(self) -> Settings:
        """Ensure Gemini provider has API key and model."""
        if self.LLM_PROVIDER == "gemini":
            key = self.LLM_API_KEY.get_secret_value()
            if not key:
                raise ValueError("LLM_API_KEY is required when LLM_PROVIDER is 'gemini'")
            if not self.LLM_MODEL.strip():
                raise ValueError("LLM_MODEL is required when LLM_PROVIDER is 'gemini'")
        return self

    @model_validator(mode="after")
    def validate_metals_dev_requirements(self) -> Settings:
        """Ensure metals_dev provider has API key."""
        if self.GOLD_PROVIDER == "metals_dev":
            key = self.GOLD_API_KEY.get_secret_value()
            if not key:
                raise ValueError("GOLD_API_KEY is required when GOLD_PROVIDER is 'metals_dev'")
        return self


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
