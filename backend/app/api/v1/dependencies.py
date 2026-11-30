"""FastAPI dependencies for dependency injection."""

from __future__ import annotations

from collections.abc import Callable, Generator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.database import get_db
from app.core.enums import UserRole
from app.core.errors import AppError, ErrorCode
from app.core.security import TokenVerifier, VerifiedToken
from app.repositories import shariah_vector_repository
from app.repositories.shariah_vector_repository import ShariahVectorStore
from app.schemas.auth import CurrentUser
from app.services import auth_service
from app.services.adapters import market_factory
from app.services.adapters.embedding import EmbeddingAdapter, build_embedding_adapter
from app.services.adapters.fx_rate import FxAdapter
from app.services.adapters.gold_price import GoldPriceAdapter
from app.services.adapters.llm import ChatCompletionAdapter, build_llm_adapter
from app.services.rag_service import ChatDependencies
from app.services.rate_limiter import RateLimiter

__all__ = [
    "get_db_session",
    "get_token_verifier",
    "get_bearer_token",
    "get_verified_token",
    "get_current_user",
    "require_role",
    "get_app_settings",
    "get_gold_adapter",
    "get_fx_adapter",
    "get_embedding_adapter",
    "get_vector_store",
    "get_llm_adapter",
    "get_rate_limiter",
    "get_chat_dependencies",
]

# Process-wide chat collaborators. The embedding adapter and vector store are
# expensive to build and stateless, and the limiter must persist across
# requests, so they are created once per process.
_chat_singletons: dict[str, object] = {}


def get_db_session() -> Generator[Session, None, None]:
    """Get database session dependency."""
    yield from get_db()


def get_token_verifier(request: Request) -> TokenVerifier:
    """Get the token verifier from app state."""
    verifier = getattr(request.app.state, "token_verifier", None)
    if verifier is None:
        raise AppError(
            code=ErrorCode.INTERNAL_ERROR,
            message="Token verifier not configured",
            status_code=500,
        )
    return verifier


def get_bearer_token(request: Request) -> str:
    """Extract bearer token from Authorization header."""
    auth_header = request.headers.get("Authorization")
    if not auth_header:
        raise AppError(
            code=ErrorCode.UNAUTHENTICATED,
            status_code=401,
            headers={"WWW-Authenticate": "Bearer"},
        )

    parts = auth_header.split(None, 1)
    if len(parts) != 2:
        raise AppError(
            code=ErrorCode.UNAUTHENTICATED,
            status_code=401,
            headers={"WWW-Authenticate": "Bearer"},
        )

    scheme, token = parts
    if scheme.lower() != "bearer":
        raise AppError(
            code=ErrorCode.UNAUTHENTICATED,
            status_code=401,
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not token or not token.strip():
        raise AppError(
            code=ErrorCode.UNAUTHENTICATED,
            status_code=401,
            headers={"WWW-Authenticate": "Bearer"},
        )

    return token


def get_verified_token(
    token: Annotated[str, Depends(get_bearer_token)],
    verifier: Annotated[TokenVerifier, Depends(get_token_verifier)],
) -> VerifiedToken:
    """Verify bearer token and return decoded data."""
    return verifier.verify(token)


def get_current_user(
    verified_token: Annotated[VerifiedToken, Depends(get_verified_token)],
    session: Annotated[Session, Depends(get_db_session)],
) -> CurrentUser:
    """Get current user from verified token.

    A valid token whose uid has no user row returns 401 UNAUTHENTICATED.
    Users must call /auth/sync first to create their account.
    """
    user = auth_service.get_current_user(session, verified_token.uid)
    if user is None:
        raise AppError(
            code=ErrorCode.UNAUTHENTICATED,
            message="User not found. Please sync your account first.",
            status_code=401,
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def get_app_settings(request: Request) -> Settings:
    """Get the application settings from app state."""
    return request.app.state.settings


def get_gold_adapter(
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> GoldPriceAdapter:
    """Build the gold price adapter selected by settings."""
    return market_factory.build_gold_adapter(settings)


def get_fx_adapter(settings: Annotated[Settings, Depends(get_app_settings)]) -> FxAdapter:
    """Build the FX adapter selected by settings."""
    return market_factory.build_fx_adapter(settings)


def get_embedding_adapter(
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> EmbeddingAdapter:
    """Build the embedding adapter once per process."""
    cached = _chat_singletons.get("embedding")
    if cached is None:
        cached = build_embedding_adapter(settings)
        _chat_singletons["embedding"] = cached
    return cached


def get_vector_store(
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> ShariahVectorStore:
    """Open the Shariah corpus collection once per process."""
    cached = _chat_singletons.get("vector_store")
    if cached is None:
        cached = shariah_vector_repository.build_vector_store(settings.CHROMA_PERSIST_DIR)
        _chat_singletons["vector_store"] = cached
    return cached


def get_llm_adapter(
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> ChatCompletionAdapter:
    """Build the chat completion adapter selected by settings."""
    return build_llm_adapter(settings)


def get_rate_limiter(
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> RateLimiter:
    """Return the process-wide chat rate limiter."""
    cached = _chat_singletons.get("limiter")
    if cached is None:
        cached = RateLimiter(
            per_minute=settings.RATE_LIMIT_CHAT_PER_MINUTE,
            per_day=settings.RATE_LIMIT_CHAT_PER_DAY,
        )
        _chat_singletons["limiter"] = cached
    return cached


def get_chat_dependencies(
    settings: Annotated[Settings, Depends(get_app_settings)],
    embedding: Annotated[EmbeddingAdapter, Depends(get_embedding_adapter)],
    vector_store: Annotated[ShariahVectorStore, Depends(get_vector_store)],
    llm: Annotated[ChatCompletionAdapter, Depends(get_llm_adapter)],
    limiter: Annotated[RateLimiter, Depends(get_rate_limiter)],
) -> ChatDependencies:
    """Bundle the chat pipeline's collaborators."""
    return ChatDependencies(
        settings=settings,
        embedding=embedding,
        vector_store=vector_store,
        llm=llm,
        limiter=limiter,
    )


def require_role(*roles: UserRole) -> Callable[[CurrentUser], CurrentUser]:
    """Create a dependency that requires the user to have one of the specified roles."""

    def check_role(
        current_user: Annotated[CurrentUser, Depends(get_current_user)],
    ) -> CurrentUser:
        if current_user.role not in roles:
            raise AppError(
                code=ErrorCode.FORBIDDEN,
                status_code=403,
            )
        return current_user

    return check_role
