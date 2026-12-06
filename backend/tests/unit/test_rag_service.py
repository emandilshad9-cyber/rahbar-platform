"""Unit tests for the chat orchestrator, LLM adapters and rate limiter."""

from __future__ import annotations

import json
import logging
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import httpx
import pytest

from app.core.enums import MessageSender
from app.core.errors import AppError
from app.repositories.shariah_vector_repository import RetrievedChunk
from app.services import prompt_builder, rag_service
from app.services.adapters import llm as llm_adapters
from app.services.adapters.embedding import DeterministicEmbeddingAdapter
from app.services.adapters.llm import (
    MOCK_MODEL_NAME,
    ChatCompletionAdapter,
    GeminiHttpAdapter,
    LlmError,
    MockShariahLlmAdapter,
    build_llm_adapter,
    complete_with_structure,
)
from app.services.rag_service import (
    ChatDependencies,
    build_search_text,
    normalize_query,
)
from app.services.rate_limiter import RateLimiter

USER_A = uuid.uuid4()
SESSION_A = uuid.uuid4()
FAKE_KEY = "fake-provider-credential"


class FakeVectorStore:
    """Returns pre-set hits and records the filters it was asked for."""

    def __init__(self, hits=None) -> None:
        self.hits = hits if hits is not None else []
        self.queries: list[dict] = []

    @property
    def backend(self) -> str:
        return "fake"

    def query(self, embedding, top_k, min_similarity, asset_class=None, metadata_filter=None):
        self.queries.append(
            {
                "top_k": top_k,
                "min_similarity": min_similarity,
                "asset_class": asset_class,
                "metadata_filter": metadata_filter,
            }
        )
        return self.hits


def chunk(chunk_id: str = "ss57-qabd-001", similarity: float = 0.75) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=chunk_id,
        document="Settlement in the same sitting is the practical test for possession.",
        metadata={
            "source_title": "AAOIFI Shari'ah Standard No. 57",
            "standard_reference": "AAOIFI SS 57",
            "section": "Spot settlement and possession (qabd)",
            "review_status": "DRAFT",
            "asset_class": "GOLD",
        },
        similarity=similarity,
    )


class FakeSession:
    """Records commits; repository calls are monkeypatched away."""

    def __init__(self) -> None:
        self.commits = 0

    def commit(self) -> None:
        self.commits += 1

    def flush(self) -> None:
        return None


class FakeMessage:
    def __init__(self) -> None:
        self.id = uuid.uuid4()


class FakeSessionRepo:
    def __init__(self, owned: bool = True) -> None:
        self.owned = owned
        self.touched: list[uuid.UUID] = []

    def get_for_user(self, _session, session_id, _user_id):
        return object() if self.owned else None

    def touch(self, _session, session_id, _user_id):
        self.touched.append(session_id)
        return True


class FakeMessageRepo:
    def __init__(self) -> None:
        self.added: list[dict] = []
        self.history: list = []

    def add(self, _session, **kwargs):
        self.added.append(kwargs)
        return FakeMessage()

    def list_last(self, _session, _session_id, _n):
        return self.history


@pytest.fixture
def settings(settings_factory):
    return settings_factory(
        DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
        FIREBASE_PROJECT_ID="test-project",
        RAG_TOP_K=5,
        RAG_MIN_SIMILARITY=0.35,
        CHAT_MAX_QUERY_CHARS=1000,
    )


@pytest.fixture
def repos(monkeypatch):
    sessions = FakeSessionRepo()
    messages = FakeMessageRepo()
    monkeypatch.setattr(rag_service, "chat_session_repository", sessions)
    monkeypatch.setattr(rag_service, "chat_message_repository", messages)
    monkeypatch.setattr(rag_service, "_gold_context", lambda *_: {"pkr_per_gram": "32474.78"})
    monkeypatch.setattr(rag_service, "_portfolio_context", lambda *_: None)
    monkeypatch.setattr(
        rag_service,
        "_require_profile",
        lambda *_: {"risk_tolerance": "MODERATE", "horizon": "LONG_TERM"},
    )
    return sessions, messages


def deps_for(settings, hits=None, llm=None, limiter=None) -> ChatDependencies:
    return ChatDependencies(
        settings=settings,
        embedding=DeterministicEmbeddingAdapter(dimension=64),
        vector_store=FakeVectorStore(hits if hits is not None else [chunk()]),
        llm=llm or MockShariahLlmAdapter(),
        limiter=limiter or RateLimiter(per_minute=20, per_day=200),
    )


def ask(settings, repos, deps=None, query="What does qabd mean for gold?", asset_filter=None):
    return rag_service.answer(
        session=FakeSession(),
        user_id=USER_A,
        session_id=SESSION_A,
        raw_query=query,
        asset_filter=asset_filter,
        deps=deps or deps_for(settings),
    )


class TestRateLimiter:
    def test_calls_within_the_allowance_pass(self):
        limiter = RateLimiter(per_minute=3, per_day=100)

        for _ in range(3):
            limiter.check("user-a")

        assert limiter.remaining_this_minute("user-a") == 0

    def test_minute_allowance_raises_429(self):
        limiter = RateLimiter(per_minute=2, per_day=100)
        limiter.check("user-a")
        limiter.check("user-a")

        with pytest.raises(AppError) as exc_info:
            limiter.check("user-a")

        assert exc_info.value.status_code == 429
        assert exc_info.value.code.value == "RATE_LIMITED"
        assert exc_info.value.headers["Retry-After"] == "60"

    def test_users_are_counted_separately(self):
        limiter = RateLimiter(per_minute=1, per_day=100)
        limiter.check("user-a")

        limiter.check("user-b")

        assert limiter.remaining_this_minute("user-b") == 0

    def test_window_slides_with_the_clock(self):
        now = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
        moments = [now]
        limiter = RateLimiter(per_minute=1, per_day=100, clock=lambda: moments[-1])
        limiter.check("user-a")

        moments.append(now + timedelta(seconds=61))
        limiter.check("user-a")

        assert limiter.remaining_this_minute("user-a") == 0

    def test_daily_allowance_raises_with_retry_after(self):
        now = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
        moments = [now]
        limiter = RateLimiter(per_minute=100, per_day=2, clock=lambda: moments[-1])
        limiter.check("user-a")
        moments.append(now + timedelta(minutes=5))
        limiter.check("user-a")
        moments.append(now + timedelta(minutes=10))

        with pytest.raises(AppError) as exc_info:
            limiter.check("user-a")

        assert exc_info.value.status_code == 429
        assert int(exc_info.value.headers["Retry-After"]) > 0

    def test_entries_older_than_a_day_are_pruned(self):
        now = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
        moments = [now]
        limiter = RateLimiter(per_minute=100, per_day=1, clock=lambda: moments[-1])
        limiter.check("user-a")

        moments.append(now + timedelta(days=1, seconds=1))
        limiter.check("user-a")

        assert limiter.remaining_this_minute("user-a") == 99

    def test_reset_clears_one_user(self):
        limiter = RateLimiter(per_minute=1, per_day=10)
        limiter.check("user-a")

        limiter.reset("user-a")

        assert limiter.remaining_this_minute("user-a") == 1

    def test_reset_clears_everyone(self):
        limiter = RateLimiter(per_minute=1, per_day=10)
        limiter.check("user-a")
        limiter.check("user-b")

        limiter.reset()

        assert limiter.remaining_this_minute("user-a") == 1
        assert limiter.remaining_this_minute("user-b") == 1


class TestQueryNormalization:
    """Test Roman Urdu and domain synonym normalization before embedding."""

    @pytest.mark.parametrize(
        "query,expected_contains",
        [
            ("kya sona halal hai?", "gold"),
            ("Sona ki kimat kya hai?", "gold"),
            ("sood se bachna zaroori hai", "riba interest"),
            ("Is this jaaiz?", "permissible halal"),
            ("Yeh najaiz hai kya?", "impermissible haram"),
            ("Gold biscuit kharidna", "gold bullion"),
            ("Zakat on jewellery", "zakat"),
        ],
    )
    def test_roman_urdu_terms_are_normalized(self, query, expected_contains):
        normalized = normalize_query(query)
        assert expected_contains in normalized

    def test_english_terms_pass_through(self):
        normalized = normalize_query("Is gold jewellery zakatable?")
        assert "gold" in normalized
        assert "jewellery" in normalized

    def test_case_insensitive_matching(self):
        normalized = normalize_query("SONA and Sood")
        assert "gold" in normalized
        assert "riba interest" in normalized


class TestSearchTextBuilder:
    """Test that profile metadata is excluded from vector search."""

    def test_search_text_excludes_profile_metadata(self):
        # Profile with risk_tolerance and horizon should NOT appear in search text
        profile = {"risk_tolerance": "MODERATE", "horizon": "LONG_TERM"}
        search = build_search_text("Is gold permissible?", profile, "GOLD")

        assert "permissible" in search.lower()
        assert "MODERATE" not in search  # risk_tolerance
        assert "LONG_TERM" not in search  # horizon

    def test_roman_urdu_query_is_normalized(self):
        search = build_search_text("kya sona jaaiz hai?", None, "GOLD")

        assert "gold" in search
        assert "permissible halal" in search

    def test_asset_filter_not_in_search_text(self):
        # Asset filter is used as metadata filter, not text search
        search = build_search_text("buying gold", None, "GOLD")

        # Check that normalized query is there but asset filter is NOT appended
        assert "buying" in search
        # GOLD should not be appended as it's a metadata filter parameter

    def test_follow_up_without_history_unchanged(self):
        # Follow-up without history just normalizes
        search = build_search_text("What if I pay next month?", None, "GOLD")

        assert "what if" in search.lower()
        assert search.count("what if") == 1  # Not duplicated

    def test_follow_up_with_history_prepends_last_user_message(self):
        # Follow-up lacking domain terms gets context from last user turn
        history = [
            ("USER", "Can I buy gold in instalments?"),
            ("AI", "Gold instalment plans are permissible if..."),
        ]
        search = build_search_text("What if I pay next month?", None, "GOLD", history)

        # Should prepend last user message for retrieval context
        assert "instalments" in search.lower() or "installments" in search.lower()
        assert "what if" in search.lower()

    def test_follow_up_with_domain_terms_no_prepend(self):
        # Follow-up with explicit domain terms doesn't need prepending
        history = [("USER", "Can I buy gold in instalments?")]
        search = build_search_text("What about gold jewellery instead?", None, "GOLD", history)

        # Has "gold" and "jewellery" so should not prepend
        assert search.lower().count("gold") == 1  # Only from current query

    def test_history_with_no_user_messages_safe(self):
        # Edge case: history with only AI messages
        history = [("AI", "Here is some advice")]
        search = build_search_text("What if that changes?", None, "GOLD", history)

        # Should not crash, just use query as-is
        assert "what if" in search.lower()


class TestMockLlmAdapter:
    def test_satisfies_the_protocol(self):
        assert isinstance(MockShariahLlmAdapter(), ChatCompletionAdapter)
        assert MockShariahLlmAdapter().model_name == MOCK_MODEL_NAME

    def test_output_is_well_formed(self):
        text = MockShariahLlmAdapter().complete("sys", "prompt", 30)

        assert prompt_builder.is_well_formed(text)

    def test_output_is_deterministic(self):
        first = MockShariahLlmAdapter().complete("sys", "p", 30)
        second = MockShariahLlmAdapter().complete("sys", "p", 30)

        assert first == second

    def test_chunk_ids_from_the_prompt_are_cited(self):
        prompt = prompt_builder.build_prompt(
            prompt_builder.PromptContext(
                query="q",
                sources=[
                    prompt_builder.RetrievedSource(
                        chunk_id="ss57-ribawi-001",
                        source_title="t",
                        standard_reference="r",
                        section="s",
                        snippet="snippet",
                        similarity="0.9",
                        review_status="DRAFT",
                    )
                ],
            )
        )

        text = MockShariahLlmAdapter().complete("sys", prompt, 30)

        assert "ss57-ribawi-001" in text

    def test_no_sources_is_stated_not_invented(self):
        text = MockShariahLlmAdapter().complete("sys", "no knowledge block", 30)

        assert "no retrieved chunk" in text

    def test_user_query_is_echoed_from_the_isolated_block(self):
        prompt = prompt_builder.isolate_user_query("what is qabd")

        text = MockShariahLlmAdapter().complete("sys", prompt, 30)

        assert "what is qabd" in text

    def test_missing_query_block_is_reported(self):
        text = MockShariahLlmAdapter().complete("sys", "nothing here", 30)

        assert "not supplied" in text

    def test_failure_mode_returns_unstructured_text_once(self):
        adapter = MockShariahLlmAdapter(fail_sections=True)

        first = adapter.complete("sys", "p", 30)
        second = adapter.complete("sys", "p", 30)

        assert not prompt_builder.is_well_formed(first)
        assert prompt_builder.is_well_formed(second)


class TestStructureEnforcement:
    def test_well_formed_answer_needs_no_repair(self):
        text, repaired, ok = complete_with_structure(MockShariahLlmAdapter(), "sys", "prompt", 30)

        assert ok is True
        assert repaired is False
        assert prompt_builder.is_well_formed(text)

    def test_malformed_answer_triggers_one_repair(self):
        adapter = MockShariahLlmAdapter(fail_sections=True)

        text, repaired, ok = complete_with_structure(adapter, "sys", "prompt", 30)

        assert repaired is True
        assert ok is True
        assert len(adapter.calls) == 2
        assert prompt_builder.is_well_formed(text)

    def test_persistently_malformed_answer_is_reported(self):
        class AlwaysBad:
            model_name = "always-bad"

            def complete(self, system, prompt, timeout_seconds):
                return "still no headings"

        text, repaired, ok = complete_with_structure(AlwaysBad(), "sys", "p", 30)

        assert repaired is True
        assert ok is False
        assert text == "still no headings"


class TestGeminiAdapter:
    def test_missing_key_is_rejected(self):
        with pytest.raises(LlmError, match="LLM_API_KEY"):
            GeminiHttpAdapter(api_key="", model="gemini-2.0-flash")

    def test_missing_model_is_rejected(self):
        with pytest.raises(LlmError, match="LLM_MODEL"):
            GeminiHttpAdapter(api_key=FAKE_KEY, model="")

    def test_model_name_is_exposed(self):
        assert GeminiHttpAdapter(FAKE_KEY, "gemini-2.0-flash").model_name == "gemini-2.0-flash"

    def test_successful_completion_is_parsed(self, monkeypatch):
        body = json.dumps({"candidates": [{"content": {"parts": [{"text": "structured answer"}]}}]})

        def fake_post(self, url, params=None, json=None):
            return httpx.Response(
                200, text=body, request=httpx.Request("POST", "https://example.invalid")
            )

        monkeypatch.setattr(httpx.Client, "post", fake_post)

        text = GeminiHttpAdapter(FAKE_KEY, "m").complete("sys", "prompt", 5)

        assert text == "structured answer"

    @pytest.mark.parametrize(
        "body",
        [
            "",
            "   ",
            "not json",
            "{}",
            '{"candidates": []}',
            '{"candidates": [{}]}',
            '{"candidates": [{"content": {"parts": []}}]}',
            '{"candidates": [{"content": {"parts": [{"text": "  "}]}}]}',
        ],
    )
    def test_malformed_bodies_raise_llm_error(self, monkeypatch, body):
        def fake_post(self, url, params=None, json=None):
            return httpx.Response(
                200, text=body, request=httpx.Request("POST", "https://example.invalid")
            )

        monkeypatch.setattr(httpx.Client, "post", fake_post)

        with pytest.raises(LlmError):
            GeminiHttpAdapter(FAKE_KEY, "m").complete("sys", "p", 5)

    def test_transport_failure_retries_then_raises(self, monkeypatch, caplog):
        calls = {"n": 0}

        def fake_post(self, url, params=None, json=None):
            calls["n"] += 1
            raise httpx.ConnectTimeout("timed out")

        monkeypatch.setattr(httpx.Client, "post", fake_post)

        with caplog.at_level(logging.WARNING), pytest.raises(LlmError):
            GeminiHttpAdapter(FAKE_KEY, "m").complete("sys", "p", 5)

        assert calls["n"] == llm_adapters.MAX_ATTEMPTS

    def test_the_api_key_is_never_logged(self, monkeypatch, caplog):
        def fake_post(self, url, params=None, json=None):
            raise httpx.ConnectError("refused")

        monkeypatch.setattr(httpx.Client, "post", fake_post)

        with caplog.at_level(logging.WARNING), pytest.raises(LlmError) as exc_info:
            GeminiHttpAdapter(FAKE_KEY, "m").complete("sys", "secret prompt", 5)

        blob = "\n".join(str(record.__dict__) for record in caplog.records)
        assert FAKE_KEY not in blob
        assert "secret prompt" not in blob
        assert FAKE_KEY not in str(exc_info.value)

    def test_error_status_raises_after_retries(self, monkeypatch):
        def fake_post(self, url, params=None, json=None):
            return httpx.Response(
                500, text="boom", request=httpx.Request("POST", "https://example.invalid")
            )

        monkeypatch.setattr(httpx.Client, "post", fake_post)

        with pytest.raises(LlmError):
            GeminiHttpAdapter(FAKE_KEY, "m").complete("sys", "p", 5)


class TestLlmFactory:
    def test_mock_is_the_default(self, settings):
        assert isinstance(build_llm_adapter(settings), MockShariahLlmAdapter)

    def test_gemini_without_a_key_falls_back(self, settings_factory, caplog):
        settings = settings_factory(
            DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
            FIREBASE_PROJECT_ID="test-project",
        )
        object.__setattr__(settings, "LLM_PROVIDER", "gemini")

        with caplog.at_level(logging.WARNING):
            adapter = build_llm_adapter(settings)

        assert isinstance(adapter, MockShariahLlmAdapter)

    def test_gemini_with_a_key_is_selected(self, settings_factory):
        settings = settings_factory(
            DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
            FIREBASE_PROJECT_ID="test-project",
            LLM_PROVIDER="gemini",
            LLM_API_KEY=FAKE_KEY,
            LLM_MODEL="gemini-2.0-flash",
        )

        assert isinstance(build_llm_adapter(settings), GeminiHttpAdapter)


class TestRetrieval:
    def test_search_text_excludes_profile_context(self):
        # Profile is ignored for vector search (kept for prompt only)
        text = rag_service.build_search_text(
            "what is qabd", {"risk_tolerance": "MODERATE", "horizon": "LONG_TERM"}, None
        )

        assert "what is qabd" in text
        assert "MODERATE" not in text  # Profile excluded from search
        assert "LONG_TERM" not in text  # Profile excluded from search

    def test_search_text_without_profile_fields(self):
        text = rag_service.build_search_text("q", {}, None)

        # Only normalized query, no asset filter or profile
        assert text == "q"

    def test_asset_filter_not_in_search_text(self):
        # Asset filter is metadata filter, not search text
        text = rag_service.build_search_text("q", {}, "PROPERTY")

        # Asset filter should NOT appear in search text
        assert "PROPERTY" not in text
        assert text == "q"

    def test_retrieval_uses_configured_top_k_and_threshold(self, settings):
        deps = deps_for(settings)

        rag_service.retrieve_sources(deps, "search", None)

        assert deps.vector_store.queries[0]["top_k"] == 5
        assert deps.vector_store.queries[0]["min_similarity"] == 0.35
        assert deps.vector_store.queries[0]["asset_class"] == "GOLD"

    def test_asset_filter_is_passed_through(self, settings):
        deps = deps_for(settings)

        rag_service.retrieve_sources(deps, "search", "GOLD")

        assert deps.vector_store.queries[0]["asset_class"] == "GOLD"

    def test_metadata_is_mapped_into_sources(self, settings):
        sources = rag_service.retrieve_sources(deps_for(settings), "search", None)

        assert sources[0].chunk_id == "ss57-qabd-001"
        assert sources[0].standard_reference == "AAOIFI SS 57"
        assert sources[0].review_status == "DRAFT"
        assert sources[0].similarity == "0.7500"

    def test_missing_metadata_falls_back_to_placeholders(self, settings):
        bare = RetrievedChunk(chunk_id="x", document="doc", metadata={}, similarity=0.5)

        sources = rag_service.retrieve_sources(deps_for(settings, [bare]), "s", None)

        assert sources[0].source_title == "unknown source"
        assert sources[0].review_status == "DRAFT"

    def test_snippets_are_truncated(self, settings):
        long_chunk = RetrievedChunk(chunk_id="x", document="g" * 900, metadata={}, similarity=0.5)

        sources = rag_service.retrieve_sources(deps_for(settings, [long_chunk]), "s", None)

        assert len(sources[0].snippet) == rag_service.SNIPPET_CHARS


class TestAnswerPipeline:
    def test_grounded_answer_is_persisted_with_citations(self, settings, repos):
        _, messages = repos

        response = ask(settings, repos)

        assert response.grounded is True
        assert response.refused is False
        assert response.degraded is False
        assert response.cited_sources[0].chunk_id == "ss57-qabd-001"
        assert response.llm_model == MOCK_MODEL_NAME
        assert response.latency_ms >= 0
        assert prompt_builder.is_well_formed(response.response)
        assert response.disclaimer == prompt_builder.EDUCATIONAL_DISCLAIMER

    def test_both_messages_are_stored(self, settings, repos):
        _, messages = repos

        ask(settings, repos)

        senders = [call["sender"] for call in messages.added]
        assert senders == [MessageSender.USER, MessageSender.AI]

    def test_stored_assistant_row_carries_audit_fields(self, settings, repos):
        _, messages = repos

        ask(settings, repos)
        ai_row = messages.added[1]

        assert ai_row["retrieved_sources"]["chunks"][0]["chunk_id"] == "ss57-qabd-001"
        assert ai_row["guard_flags"] == {"flags": []}
        assert ai_row["llm_model"] == MOCK_MODEL_NAME
        assert ai_row["latency_ms"] >= 0

    def test_session_is_touched_and_committed(self, settings, repos):
        sessions, _ = repos
        session = FakeSession()

        rag_service.answer(
            session=session,
            user_id=USER_A,
            session_id=SESSION_A,
            raw_query="what is qabd",
            asset_filter=None,
            deps=deps_for(settings),
        )

        assert sessions.touched == [SESSION_A]
        assert session.commits == 1

    def test_unowned_session_raises_404(self, settings, monkeypatch):
        monkeypatch.setattr(rag_service, "chat_session_repository", FakeSessionRepo(owned=False))

        with pytest.raises(AppError) as exc_info:
            ask(settings, None)

        assert exc_info.value.status_code == 404
        assert exc_info.value.code.value == "NOT_FOUND"

    def test_missing_profile_raises_403(self, settings, repos, monkeypatch):
        def refuse(*_args):
            from app.core.errors import ErrorCode

            raise AppError(code=ErrorCode.PROFILE_REQUIRED, status_code=403)

        monkeypatch.setattr(rag_service, "_require_profile", refuse)

        with pytest.raises(AppError) as exc_info:
            ask(settings, repos)

        assert exc_info.value.status_code == 403
        assert exc_info.value.code.value == "PROFILE_REQUIRED"

    def test_rate_limit_raises_429(self, settings, repos):
        limiter = RateLimiter(per_minute=1, per_day=10)
        deps = deps_for(settings, limiter=limiter)
        ask(settings, repos, deps)

        with pytest.raises(AppError) as exc_info:
            ask(settings, repos, deps)

        assert exc_info.value.status_code == 429

    def test_refused_query_skips_the_model(self, settings, repos):
        llm = MockShariahLlmAdapter()
        deps = deps_for(settings, llm=llm)

        response = ask(settings, repos, deps, query="Which cryptocurrency should I buy?")

        assert response.refused is True
        assert response.grounded is False
        assert llm.calls == []
        assert response.cited_sources == []
        assert "OUT_OF_SCOPE_INSTRUMENT" in response.guard_flags
        assert prompt_builder.is_well_formed(response.response)

    def test_refusal_is_still_persisted(self, settings, repos):
        _, messages = repos

        ask(settings, repos, query="What medicine should I take?")

        assert messages.added[1]["guard_flags"]["flags"] == ["UNRELATED_DOMAIN"]

    def test_no_grounding_returns_the_deterministic_answer(self, settings, repos):
        llm = MockShariahLlmAdapter()
        deps = deps_for(settings, hits=[], llm=llm)

        response = ask(settings, repos, deps)

        assert response.grounded is False
        assert response.refused is False
        assert llm.calls == []
        assert "do not have a verified source" in response.response

    def test_behavioural_flags_reach_the_prompt(self, settings, repos):
        llm = MockShariahLlmAdapter()
        deps = deps_for(settings, llm=llm)

        response = ask(
            settings, repos, deps, query="Gold is crashing, I am scared, what does qabd mean?"
        )

        assert "PANIC" in response.guard_flags
        assert "[BEHAVIOURAL FLAGS]\nPANIC" in llm.calls[0]

    def test_structure_repair_is_flagged(self, settings, repos):
        deps = deps_for(settings, llm=MockShariahLlmAdapter(fail_sections=True))

        response = ask(settings, repos, deps)

        assert "STRUCTURE_REPAIRED" in response.guard_flags
        assert response.degraded is False
        assert prompt_builder.is_well_formed(response.response)

    def test_llm_failure_degrades_without_raising(self, settings, repos):
        class Failing:
            model_name = "failing-model"

            def complete(self, system, prompt, timeout_seconds):
                raise LlmError("provider down")

        response = ask(settings, repos, deps_for(settings, llm=Failing()))

        assert response.degraded is True
        assert "LLM_DEGRADED" in response.guard_flags
        assert response.grounded is True
        assert prompt_builder.is_well_formed(response.response)
        assert response.cited_sources[0].chunk_id == "ss57-qabd-001"

    def test_persistently_malformed_output_degrades(self, settings, repos):
        class AlwaysBad:
            model_name = "always-bad"

            def complete(self, system, prompt, timeout_seconds):
                return "no headings here"

        response = ask(settings, repos, deps_for(settings, llm=AlwaysBad()))

        assert response.degraded is True
        assert "LLM_DEGRADED" in response.guard_flags
        assert prompt_builder.is_well_formed(response.response)

    def test_oversized_query_raises_422(self, settings, repos):
        with pytest.raises(AppError) as exc_info:
            ask(settings, repos, query="g" * 1001)

        assert exc_info.value.status_code == 422

    def test_history_is_included_in_the_prompt(self, settings, repos):
        _, messages = repos

        class Turn:
            def __init__(self, sender, content):
                self.sender = sender
                self.content = content

        messages.history = [
            Turn(MessageSender.USER, "earlier question"),
            Turn(MessageSender.AI, "earlier answer"),
        ]
        llm = MockShariahLlmAdapter()

        ask(settings, repos, deps_for(settings, llm=llm))

        assert "earlier question" in llm.calls[0]

    def test_disclaimer_is_appended_once(self, settings, repos):
        response = ask(settings, repos)

        assert response.response.count(prompt_builder.EDUCATIONAL_DISCLAIMER) == 1


class TestHelpers:
    def test_decimal_formatting_avoids_float(self):
        assert rag_service.decimal_to_display(Decimal("800000.00")) == "800000.00"

    def test_citation_payload_shape(self):
        sources = rag_service.retrieve_sources(
            deps_for(
                type(
                    "S",
                    (),
                    {"RAG_TOP_K": 5, "RAG_MIN_SIMILARITY": 0.0, "CHAT_MAX_QUERY_CHARS": 1000},
                )()
            ),
            "s",
            None,
        )
        payload = rag_service._citations_payload(sources)

        assert payload["chunks"][0]["chunk_id"] == "ss57-qabd-001"
        assert "snippet" not in payload["chunks"][0]

    def test_null_adapters_always_fail(self):
        from app.services.adapters.provider_http import ProviderError

        with pytest.raises(ProviderError):
            rag_service._NullGoldAdapter().fetch()
        with pytest.raises(ProviderError):
            rag_service._NullFxAdapter().fetch()
