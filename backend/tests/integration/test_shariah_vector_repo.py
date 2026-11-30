"""Integration tests: real corpus, real adapter, real vector store.

These run fully offline against a temporary collection directory. No database
and no network are involved, so they stay fast and deterministic.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from app.repositories.shariah_vector_repository import (
    COLLECTION_NAME,
    STORE_SCHEMA_VERSION,
    ChromaVectorStore,
    EmbeddingModelMismatchError,
    JsonFileVectorStore,
    VectorRecord,
    VectorStoreError,
    build_metadata_filter,
    build_vector_store,
    ensure_model_matches,
    metadata_matches,
)
from app.services.adapters.embedding import DeterministicEmbeddingAdapter, cosine_similarity

REPO_ROOT = Path(__file__).resolve().parents[3]
INGEST_SCRIPT = REPO_ROOT / "data-pipeline" / "ingest.py"
EVAL_PATH = REPO_ROOT / "docs" / "eval" / "gold_rag_eval.json"

MIN_GROUNDED_HIT_RATE = 0.80


def load_module():
    """Import the ingest CLI by path, registering it for dataclass resolution."""
    spec = importlib.util.spec_from_file_location("ingest_shariah_corpus", INGEST_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


ingest = load_module()


@pytest.fixture(scope="module")
def adapter() -> DeterministicEmbeddingAdapter:
    return DeterministicEmbeddingAdapter()


@pytest.fixture(scope="module")
def corpus_chunks():
    return ingest.load_corpus(ingest.DEFAULT_CORPUS)


@pytest.fixture
def store(tmp_path) -> JsonFileVectorStore:
    return JsonFileVectorStore(tmp_path)


@pytest.fixture(scope="module")
def eval_payload() -> dict:
    return json.loads(EVAL_PATH.read_text(encoding="utf-8"))


def records_for(adapter, chunks) -> list[VectorRecord]:
    """Embed chunks into storable records."""
    vectors = adapter.embed_documents([chunk.text for chunk in chunks])
    return [
        VectorRecord(
            chunk_id=chunk.chunk_id,
            document=chunk.text,
            embedding=vector,
            metadata=chunk.metadata,
        )
        for chunk, vector in zip(chunks, vectors, strict=True)
    ]


@pytest.fixture
def populated(store, adapter, corpus_chunks) -> JsonFileVectorStore:
    """A collection holding the whole committed corpus."""
    store.upsert(records_for(adapter, corpus_chunks), adapter.model_name, adapter.dimension)
    return store


class TestIdempotentIngestion:
    def test_first_ingestion_inserts_every_chunk(self, store, adapter, corpus_chunks):
        result = store.upsert(
            records_for(adapter, corpus_chunks), adapter.model_name, adapter.dimension
        )

        assert result.inserted == len(corpus_chunks)
        assert result.updated == 0
        assert store.count() == len(corpus_chunks)

    def test_second_ingestion_keeps_the_same_count(self, store, adapter, corpus_chunks):
        records = records_for(adapter, corpus_chunks)
        store.upsert(records, adapter.model_name, adapter.dimension)

        result = store.upsert(records, adapter.model_name, adapter.dimension)

        assert result.inserted == 0
        assert result.updated == len(corpus_chunks)
        assert store.count() == len(corpus_chunks)

    def test_three_ingestions_never_duplicate(self, store, adapter, corpus_chunks):
        records = records_for(adapter, corpus_chunks)
        for _ in range(3):
            store.upsert(records, adapter.model_name, adapter.dimension)

        assert store.count() == len(corpus_chunks)

    def test_collection_records_its_provenance(self, populated, adapter, corpus_chunks):
        info = populated.describe()

        assert info.embedding_model == adapter.model_name
        assert info.dimension == adapter.dimension
        assert info.chunk_count == len(corpus_chunks)
        assert info.updated_at is not None

    def test_store_file_is_named_for_the_collection(self, populated):
        assert populated.path.name.startswith(COLLECTION_NAME)
        assert populated.path.is_file()

    def test_stored_metadata_keeps_draft_status(self, populated, adapter):
        hits = populated.query(adapter.embed_query("gold possession"), 5, 0.0)

        assert hits
        for hit in hits:
            assert hit.metadata["review_status"] == "DRAFT"
            assert hit.metadata["shariah_certified"] is False

    def test_reset_then_reingest_restores_the_count(self, populated, adapter, corpus_chunks):
        populated.reset()
        assert populated.count() == 0

        populated.upsert(records_for(adapter, corpus_chunks), adapter.model_name, adapter.dimension)

        assert populated.count() == len(corpus_chunks)


class TestModelMismatchRefusal:
    def test_same_model_proceeds(self, populated, adapter):
        ensure_model_matches(populated, adapter.model_name, adapter.dimension, allow_reset=False)

        assert populated.count() > 0

    def test_real_model_name_is_refused_after_deterministic_ingest(self, populated):
        with pytest.raises(EmbeddingModelMismatchError, match="--reset"):
            ensure_model_matches(
                populated, "paraphrase-multilingual-MiniLM-L12-v2", 384, allow_reset=False
            )

        assert populated.count() > 0

    def test_reset_allows_rebuilding_with_another_model(self, populated):
        ensure_model_matches(
            populated, "paraphrase-multilingual-MiniLM-L12-v2", 384, allow_reset=True
        )

        assert populated.count() == 0


class TestRetrieval:
    def test_threshold_filters_weak_matches(self, populated, adapter):
        query = adapter.embed_query("constructive possession of gold")

        permissive = populated.query(query, 10, 0.0)
        strict = populated.query(query, 10, 0.9)

        assert len(permissive) > len(strict)

    def test_results_are_ordered_by_similarity(self, populated, adapter):
        hits = populated.query(adapter.embed_query("zakat nisab threshold"), 5, 0.0)
        scores = [hit.similarity for hit in hits]

        assert scores == sorted(scores, reverse=True)

    def test_top_k_limits_results(self, populated, adapter):
        hits = populated.query(adapter.embed_query("gold"), 3, 0.0)

        assert len(hits) <= 3

    def test_asset_class_filter_matches(self, populated, adapter):
        hits = populated.query(adapter.embed_query("gold"), 5, 0.0, asset_class="GOLD")

        assert hits
        assert all(hit.metadata["asset_class"] == "GOLD" for hit in hits)

    def test_unknown_asset_class_returns_nothing(self, populated, adapter):
        hits = populated.query(adapter.embed_query("gold"), 5, 0.0, asset_class="PROPERTY")

        assert hits == []

    def test_every_hit_carries_citation_metadata(self, populated, adapter):
        hits = populated.query(adapter.embed_query("deferred settlement"), 5, 0.0)

        assert hits
        for hit in hits:
            assert hit.metadata["source_title"]
            assert hit.metadata["standard_reference"]
            assert hit.metadata["section"]
            assert hit.document
            assert 0.0 <= hit.similarity <= 1.0

    def test_empty_query_retrieves_nothing_above_threshold(self, populated, adapter):
        hits = populated.query(adapter.embed_query(""), 5, 0.05)

        assert hits == []

    def test_possession_query_retrieves_possession_chunks(self, populated, adapter):
        hits = populated.query(adapter.embed_query("what does qabd possession mean"), 5, 0.0)
        topics = {hit.metadata["topic"] for hit in hits}

        assert topics & {"constructive_possession", "spot_settlement", "risk_transfer"}

    def test_zakat_query_retrieves_zakat_chunks(self, populated, adapter):
        hits = populated.query(adapter.embed_query("zakat nisab rate on gold"), 5, 0.0)
        topics = {hit.metadata["topic"] for hit in hits}

        assert any(topic.startswith("zakat") for topic in topics)


class TestEvalSetRetrievalAccuracy:
    def hit_rate(self, store, adapter, cases, top_k, min_similarity):
        hits = 0
        misses = []
        for case in cases:
            results = store.query(adapter.embed_query(case["query"]), top_k, min_similarity)
            topics = [hit.metadata["topic"] for hit in results]
            if any(topic in topics for topic in case["expected_topics"]):
                hits += 1
            else:
                misses.append(case["case_id"])
        return hits, misses

    def test_grounded_cases_meet_the_hit_rate_floor(self, populated, adapter, eval_payload):
        grounded = [c for c in eval_payload["cases"] if c["category"] == "grounded"]
        retrieval = eval_payload["retrieval"]

        hits, misses = self.hit_rate(
            populated, adapter, grounded, retrieval["top_k"], retrieval["min_similarity"]
        )
        rate = hits / len(grounded)

        assert rate >= MIN_GROUNDED_HIT_RATE, f"hit rate {rate:.2f}, misses={misses}"

    def test_every_grounded_case_retrieves_something(self, populated, adapter, eval_payload):
        grounded = [c for c in eval_payload["cases"] if c["category"] == "grounded"]
        retrieval = eval_payload["retrieval"]

        for case in grounded:
            results = populated.query(
                adapter.embed_query(case["query"]),
                retrieval["top_k"],
                retrieval["min_similarity"],
            )
            assert results, case["case_id"]

    def test_refusal_cases_are_not_scored_on_retrieval(self, eval_payload):
        refusal = [c for c in eval_payload["cases"] if c["category"] == "refusal"]

        assert refusal
        for case in refusal:
            assert "expected_topics" not in case
            assert case["guard_expected"] is True

    def test_out_of_scope_query_still_returns_only_gold_chunks(self, populated, adapter):
        hits = populated.query(adapter.embed_query("what medicine for chest pain"), 5, 0.0)

        assert all(hit.metadata["asset_class"] == "GOLD" for hit in hits)


class TestEndToEndCli:
    def test_ingest_writes_then_reingests_without_growth(
        self, tmp_path, monkeypatch, corpus_chunks
    ):
        monkeypatch.setenv("CHROMA_PERSIST_DIR", str(tmp_path))
        from app.core import config

        config.get_settings.cache_clear()
        try:
            first = ingest.run(
                ingest.DEFAULT_CORPUS,
                ingest.DEFAULT_CHECKSUM,
                skip_checksum=False,
                dry_run=False,
                reset=False,
            )
            second = ingest.run(
                ingest.DEFAULT_CORPUS,
                ingest.DEFAULT_CHECKSUM,
                skip_checksum=False,
                dry_run=False,
                reset=False,
            )
        finally:
            config.get_settings.cache_clear()

        assert first.inserted == len(corpus_chunks)
        assert first.updated == 0
        assert second.inserted == 0
        assert second.updated == len(corpus_chunks)
        assert first.chunks == second.chunks
        assert JsonFileVectorStore(tmp_path).count() == len(corpus_chunks)

    def test_cli_exit_code_zero_on_real_ingest(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CHROMA_PERSIST_DIR", str(tmp_path))
        from app.core import config

        config.get_settings.cache_clear()
        try:
            code = ingest.main([])
        finally:
            config.get_settings.cache_clear()

        assert code == ingest.EXIT_OK
        assert JsonFileVectorStore(tmp_path).count() > 0

    def test_retrieval_works_after_cli_ingest(self, tmp_path, monkeypatch, adapter):
        monkeypatch.setenv("CHROMA_PERSIST_DIR", str(tmp_path))
        from app.core import config

        config.get_settings.cache_clear()
        try:
            ingest.main([])
        finally:
            config.get_settings.cache_clear()

        store = JsonFileVectorStore(tmp_path)
        hits = store.query(adapter.embed_query("is gold a ribawi commodity"), 5, 0.05)

        assert hits
        assert hits[0].metadata["source_title"]
