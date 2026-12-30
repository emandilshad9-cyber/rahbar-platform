"""Data access repositories."""

from __future__ import annotations

from app.repositories import (
    admin_document_repository,
    chat_message_repository,
    chat_session_repository,
    financial_profile_repository,
    gold_price_history_repository,
    health_repository,
    portfolio_holding_repository,
    shariah_vector_repository,
    user_repository,
)

__all__ = [
    "admin_document_repository",
    "chat_message_repository",
    "chat_session_repository",
    "financial_profile_repository",
    "gold_price_history_repository",
    "health_repository",
    "portfolio_holding_repository",
    "shariah_vector_repository",
    "user_repository",
]
