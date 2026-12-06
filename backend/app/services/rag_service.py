"""Chat orchestration: guard, retrieve, ground, answer, persist.

Implements the Whitepaper 5.5 pipeline in order. A provider failure degrades to
a deterministic answer with a flag rather than an HTTP 500, and citations are
always built on the server from chunk metadata.
"""

from __future__ import annotations

import logging
import time
import uuid
from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Never

from app.core.enums import AssetClass, MessageSender
from app.core.errors import AppError, ErrorCode
from app.repositories import (
    chat_message_repository,
    chat_session_repository,
    financial_profile_repository,
)
from app.schemas.chat import ChatMessageResponse, CitedSource
from app.services import guard_service, market_service, portfolio_service, prompt_builder
from app.services.adapters import llm as llm_adapters
from app.services.prompt_builder import PromptContext, RetrievedSource

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from app.core.config import Settings
    from app.repositories.shariah_vector_repository import ShariahVectorStore
    from app.services.adapters.embedding import EmbeddingAdapter
    from app.services.adapters.llm import ChatCompletionAdapter
    from app.services.rate_limiter import RateLimiter

logger = logging.getLogger(__name__)

HISTORY_TURNS = 6
HISTORY_MESSAGES = HISTORY_TURNS * 2
SNIPPET_CHARS = 400


@dataclass(frozen=True)
class ChatDependencies:
    """Collaborators the pipeline needs, injected by the router."""

    settings: Settings
    embedding: EmbeddingAdapter
    vector_store: ShariahVectorStore
    llm: ChatCompletionAdapter
    limiter: RateLimiter


def _require_profile(session: Session, user_id: uuid.UUID) -> dict[str, Any]:
    """Load the caller's profile, or refuse with 403 PROFILE_REQUIRED."""
    from app.services import profile_service

    profile = profile_service.get_profile(session, user_id)
    if profile is None:
        raise AppError(code=ErrorCode.PROFILE_REQUIRED, status_code=403)
    return profile.model_dump(mode="json")


def _require_session(session: Session, session_id: uuid.UUID, user_id: uuid.UUID) -> None:
    """Confirm the session belongs to the caller, else 404."""
    if chat_session_repository.get_for_user(session, session_id, user_id) is None:
        raise AppError(code=ErrorCode.NOT_FOUND, status_code=404)


def normalize_query(query: str) -> str:
    """Apply light normalization for Roman Urdu and domain synonyms before embedding.

    Converts common Roman Urdu/Urdu terms to their English equivalents and applies
    domain synonyms to improve retrieval without bloating the query.
    """
    text = query.lower()

    # Roman Urdu / Urdu transliteration to English
    # Order matters: longer terms first to avoid partial matches
    normalizations = [
        ("najaiz", "impermissible haram"),
        ("na jaiz", "impermissible haram"),
        ("jaaiz", "permissible halal"),
        ("jaiz", "permissible halal"),
        ("soona", "gold"),
        ("sona", "gold"),
        ("sood", "riba interest"),
        ("soود", "riba interest"),
        ("halaal", "halal"),
        ("haraam", "haram"),
        ("biscuits", "gold bullion"),
        ("biscuit", "gold bullion"),
        ("zakaat", "zakat"),
        ("zakah", "zakat"),
    ]

    for urdu_term, english_term in normalizations:
        if urdu_term in text:
            text = text.replace(urdu_term, english_term)

    return text


def build_search_text(
    query: str,
    profile: dict[str, Any] | None = None,
    asset_filter: str | None = None,
    history: list[tuple[str, str]] | None = None,
) -> str:
    """Normalize query for embedding without appending profile metadata.

    Profile context (risk_tolerance, horizon) belongs in the prompt for the LLM,
    not in the vector search text where it pollutes semantic similarity.

    When history is non-empty and the current query lacks explicit domain terms
    (follow-up phrasing like "What if I pay next month?"), prepend the last user
    message to provide retrieval context.

    Args:
        query: Current user message
        profile: User profile (ignored, kept for backward compatibility)
        asset_filter: Asset class filter (used as metadata filter, not search text)
        history: Conversation history as (sender, content) tuples
    """
    normalized = normalize_query(query)

    # For follow-ups lacking explicit domain terms, prepend last user turn for context
    if history:
        # Check if normalized query has domain terms
        query_lower = normalized.lower()
        has_domain_terms = any(
            term in query_lower
            for term in (
                "gold",
                "jewellery",
                "bullion",
                "zakat",
                "shariah",
                "halal",
                "haram",
                "permissible",
                "riba",
                "interest",
                "qabd",
                "instalment",
            )
        )

        if not has_domain_terms:
            # Find last user message
            user_messages = [content for sender, content in history if sender == "USER"]
            if user_messages:
                last_user_msg = user_messages[-1]
                # Prepend to give retrieval context
                normalized = f"{last_user_msg} {normalized}"

    return normalized


def retrieve_sources(
    deps: ChatDependencies, search_text: str, asset_filter: str | None
) -> list[RetrievedSource]:
    """Retrieve corpus chunks above the configured similarity threshold."""
    embedding = deps.embedding.embed_query(search_text)
    hits = deps.vector_store.query(
        embedding,
        top_k=deps.settings.RAG_TOP_K,
        min_similarity=deps.settings.RAG_MIN_SIMILARITY,
        asset_class=asset_filter or AssetClass.GOLD.value,
    )

    sources: list[RetrievedSource] = []
    for hit in hits:
        metadata = hit.metadata or {}
        sources.append(
            RetrievedSource(
                chunk_id=hit.chunk_id,
                source_title=str(metadata.get("source_title", "unknown source")),
                standard_reference=str(metadata.get("standard_reference", "unknown")),
                section=str(metadata.get("section", "unknown")),
                snippet=hit.document[:SNIPPET_CHARS],
                similarity=f"{hit.similarity:.4f}",
                review_status=str(metadata.get("review_status", "DRAFT")),
            )
        )
    return sources


def _to_citations(sources: list[RetrievedSource]) -> list[CitedSource]:
    """Build client citations from retrieved metadata only."""
    return [
        CitedSource(
            chunk_id=source.chunk_id,
            source_title=source.source_title,
            standard_reference=source.standard_reference,
            section=source.section,
            snippet=source.snippet,
            similarity=source.similarity,
            review_status=source.review_status,
        )
        for source in sources
    ]


def _citations_payload(sources: list[RetrievedSource]) -> dict[str, Any]:
    """JSONB payload persisted alongside the assistant message."""
    return {
        "chunks": [
            {
                "chunk_id": source.chunk_id,
                "source_title": source.source_title,
                "standard_reference": source.standard_reference,
                "section": source.section,
                "similarity": source.similarity,
                "review_status": source.review_status,
            }
            for source in sources
        ]
    }


def _gold_context(deps: ChatDependencies, session: Session) -> dict[str, Any] | None:
    """Current benchmark price and change windows, or None when unavailable."""
    try:
        price = market_service.get_current_gold_price(
            session, deps.settings, _NullGoldAdapter(), _NullFxAdapter()
        )
    except AppError:
        logger.info("gold context unavailable for chat turn")
        return None
    return price.model_dump(mode="json")


def _portfolio_context(
    deps: ChatDependencies, session: Session, user_id: uuid.UUID
) -> dict[str, Any] | None:
    """Portfolio totals for grounding, or None when unavailable."""
    try:
        summary = portfolio_service.get_summary(
            session, user_id, deps.settings, _NullGoldAdapter(), _NullFxAdapter()
        )
    except AppError:
        logger.info("portfolio context unavailable for chat turn")
        return None
    if summary.holdings_count == 0:
        return None
    return summary.model_dump(mode="json")


class _NullGoldAdapter:
    """Never fetches: chat reads stored prices and must not trigger a live call."""

    def fetch(self) -> Never:
        """Fail immediately so the market fallback chain uses stored data."""
        from app.services.adapters.provider_http import ProviderError

        raise ProviderError("chat-context")


class _NullFxAdapter:
    """Never fetches: chat reads stored prices and must not trigger a live call."""

    def fetch(self) -> Never:
        """Fail immediately so the market fallback chain uses stored data."""
        from app.services.adapters.provider_http import ProviderError

        raise ProviderError("chat-context")


def _history(session: Session, session_id: uuid.UUID) -> list[tuple[str, str]]:
    """Last few turns, oldest first, for conversational continuity."""
    messages = chat_message_repository.list_last(session, session_id, HISTORY_MESSAGES)
    return [(message.sender.value, message.content) for message in messages]


def answer(
    session: Session,
    user_id: uuid.UUID,
    session_id: uuid.UUID,
    raw_query: str,
    asset_filter: str | None,
    deps: ChatDependencies,
) -> ChatMessageResponse:
    """Run the full chat pipeline and persist both messages.

    Services own the transaction: this function commits.
    """
    started = time.monotonic()

    _require_session(session, session_id, user_id)
    profile = _require_profile(session, user_id)
    deps.limiter.check(str(user_id))

    # Load history early so guard and retrieval can use it for follow-up handling
    history = _history(session, session_id)
    has_prior_context = bool(history)

    query, decision = guard_service.inspect(
        raw_query, deps.settings.CHAT_MAX_QUERY_CHARS, has_prior_context
    )
    flags = [flag.value for flag in decision.flags]

    chat_message_repository.add(
        session, session_id=session_id, sender=MessageSender.USER, content=query
    )

    if decision.refused:
        return _persist_answer(
            session=session,
            session_id=session_id,
            user_id=user_id,
            content=prompt_builder.build_refusal_response(decision.refusal_message or "", flags),
            sources=[],
            flags=flags,
            llm_model=None,
            started=started,
            grounded=False,
            refused=True,
            degraded=False,
        )

    search_text = build_search_text(query, profile, asset_filter, history)
    sources = retrieve_sources(deps, search_text, asset_filter)

    if not sources:
        return _persist_answer(
            session=session,
            session_id=session_id,
            user_id=user_id,
            content=prompt_builder.build_no_grounding_response(),
            sources=[],
            flags=flags,
            llm_model=None,
            started=started,
            grounded=False,
            refused=False,
            degraded=False,
        )

    context = PromptContext(
        query=query,
        sources=sources,
        profile=profile,
        gold=_gold_context(deps, session),
        portfolio=_portfolio_context(deps, session, user_id),
        history=history,
        behavioural_flags=[flag.value for flag in decision.behavioural_flags],
    )
    prompt = prompt_builder.build_prompt(context)

    degraded = False
    llm_model: str | None = deps.llm.model_name
    try:
        text, repaired, well_formed = llm_adapters.complete_with_structure(
            deps.llm,
            prompt_builder.SYSTEM_PROMPT,
            prompt,
            deps.settings.LLM_TIMEOUT_SECONDS,
        )
        if not well_formed:
            degraded = True
            text = prompt_builder.build_fallback_response(
                sources, "The assistant could not return the required structure."
            )
        elif repaired:
            flags.append("STRUCTURE_REPAIRED")
    except llm_adapters.LlmError:
        logger.warning("llm unavailable, serving the deterministic fallback")
        degraded = True
        text = prompt_builder.build_fallback_response(
            sources, "The assistant is temporarily unavailable."
        )

    if degraded:
        flags.append("LLM_DEGRADED")

    return _persist_answer(
        session=session,
        session_id=session_id,
        user_id=user_id,
        content=prompt_builder.append_disclaimer(text),
        sources=sources,
        flags=flags,
        llm_model=llm_model,
        started=started,
        grounded=True,
        refused=False,
        degraded=degraded,
    )


def _persist_answer(
    session: Session,
    session_id: uuid.UUID,
    user_id: uuid.UUID,
    content: str,
    sources: list[RetrievedSource],
    flags: list[str],
    llm_model: str | None,
    started: float,
    grounded: bool,
    refused: bool,
    degraded: bool,
) -> ChatMessageResponse:
    """Store the assistant message and build the response DTO."""
    latency_ms = int((time.monotonic() - started) * 1000)

    message = chat_message_repository.add(
        session,
        session_id=session_id,
        sender=MessageSender.AI,
        content=content,
        retrieved_sources=_citations_payload(sources),
        guard_flags={"flags": flags},
        llm_model=llm_model,
        latency_ms=latency_ms,
    )
    chat_session_repository.touch(session, session_id, user_id)

    response = ChatMessageResponse(
        message_id=message.id,
        session_id=session_id,
        response=content,
        cited_sources=_to_citations(sources),
        guard_flags=flags,
        llm_model=llm_model,
        latency_ms=latency_ms,
        grounded=grounded,
        refused=refused,
        degraded=degraded,
        disclaimer=prompt_builder.EDUCATIONAL_DISCLAIMER,
    )
    session.commit()
    return response


def has_profile(session: Session, user_id: uuid.UUID) -> bool:
    """True when the caller has completed onboarding."""
    return financial_profile_repository.get_by_user_id(session, user_id) is not None


def decimal_to_display(value: Decimal) -> str:
    """Format a Decimal for prompt injection without float arithmetic."""
    return str(value)
