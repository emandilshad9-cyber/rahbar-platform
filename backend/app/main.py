"""FastAPI application factory and configuration."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1.routers import auth, chat, health, market, portfolio, profile
from app.core import database
from app.core import logging as app_logging
from app.core.config import Settings, get_settings
from app.core.errors import (
    AppError,
    app_error_handler,
    generic_exception_handler,
    http_exception_handler,
    validation_error_handler,
)
from app.core.middleware import (
    BodySizeLimitMiddleware,
    RequestIDMiddleware,
    SecurityHeadersMiddleware,
)

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan handler for startup and shutdown."""
    # Startup: initialize database with injected settings
    settings = app.state.settings
    database.init_db(settings)

    if settings.APP_ENV in ("development", "production"):
        from app.core.security import build_token_verifier

        app.state.token_verifier = build_token_verifier(settings)

    yield

    # Shutdown: dispose database engine
    database.dispose_engine()


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure FastAPI application."""
    if settings is None:
        settings = get_settings()

    # Configure logging
    app_logging.configure_logging(settings.LOG_LEVEL)

    # Create FastAPI app
    app = FastAPI(
        title="Rāhbar API",
        description="AI-powered Shariah-compliant investment advisory platform",
        version="0.1.0",
        lifespan=lifespan,
    )

    # Store settings in app state BEFORE middleware/handlers (lifespan needs it)
    app.state.settings = settings

    # Add middleware (order matters: request ID outermost)
    app.add_middleware(SecurityHeadersMiddleware, app_env=settings.APP_ENV)
    app.add_middleware(BodySizeLimitMiddleware)
    app.add_middleware(RequestIDMiddleware)

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Exception handlers
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(Exception, generic_exception_handler)

    # Mount routers
    app.include_router(health.router, prefix="/api/v1")
    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(profile.router, prefix="/api/v1")
    app.include_router(market.router, prefix="/api/v1")
    app.include_router(portfolio.router, prefix="/api/v1")
    app.include_router(chat.router, prefix="/api/v1")

    return app


# Module-level app instance for uvicorn
app = create_app()
