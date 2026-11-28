"""Unit tests for application startup validation."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def test_startup_fails_without_required_env_vars(tmp_path):
    """Test that app startup fails without required environment variables."""
    # Create a test script that imports the app
    backend_dir = Path(__file__).parent.parent.parent

    # Build environment without required variables
    env = os.environ.copy()

    # Remove required environment variables
    for key in [
        "DATABASE_URL",
        "FIREBASE_PROJECT_ID",
        "APP_ENV",
        "LOG_LEVEL",
        "CORS_ORIGINS",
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
    ]:
        env.pop(key, None)

    # Set PYTHONPATH to include backend directory
    env["PYTHONPATH"] = str(backend_dir)

    # Temporarily rename .env to prevent it from being loaded
    env_file = backend_dir / ".env"
    env_backup = backend_dir / ".env.backup_test"
    env_existed = env_file.exists()

    if env_existed:
        env_file.rename(env_backup)

    try:
        # Run Python subprocess that tries to import app.main
        result = subprocess.run(
            [sys.executable, "-c", "import app.main"],
            cwd=backend_dir,
            env=env,
            capture_output=True,
            text=True,
        )

        # Should exit with non-zero status
        assert result.returncode != 0

        # Error message should mention the missing required fields
        stderr = result.stderr.lower()
        assert "database_url" in stderr or "validation" in stderr
        assert "firebase_project_id" in stderr or "validation" in stderr
    finally:
        # Restore .env if it existed
        if env_existed and env_backup.exists():
            env_backup.rename(env_file)
