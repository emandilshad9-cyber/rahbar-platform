"""FastAPI application factory and configuration."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1.routers import (
    admin_audit,
    admin_ingestion,
    admin_system,
    auth,
    chat,
    health,
    macro,
    market,
    portfolio,
    profile,
)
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
    settings = app.state.settings
    database.init_db(settings)

    if settings.APP_ENV in ("development", "production"):
        from app.core.security import build_token_verifier

        app.state.token_verifier = build_token_verifier(settings)

    yield

    database.dispose_engine()


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure FastAPI application."""
    if settings is None:
        settings = get_settings()

    app_logging.configure_logging(settings.LOG_LEVEL)

    app = FastAPI(
        title="Rāhbar API",
        description="AI-powered Shariah-compliant investment advisory platform",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.state.settings = settings

    app.add_middleware(SecurityHeadersMiddleware, app_env=settings.APP_ENV)
    app.add_middleware(BodySizeLimitMiddleware)
    app.add_middleware(RequestIDMiddleware)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(Exception, generic_exception_handler)

    app.include_router(health.router, prefix="/api/v1")
    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(profile.router, prefix="/api/v1")
    app.include_router(market.router, prefix="/api/v1")
    app.include_router(portfolio.router, prefix="/api/v1")
    app.include_router(chat.router, prefix="/api/v1")
    app.include_router(macro.public_router, prefix="/api/v1")
    app.include_router(admin_audit.router, prefix="/api/v1")
    app.include_router(admin_ingestion.router, prefix="/api/v1")
    app.include_router(admin_system.router, prefix="/api/v1")
    app.include_router(macro.admin_router, prefix="/api/v1")

    return app


app = create_app()
