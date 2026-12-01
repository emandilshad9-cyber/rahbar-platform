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
    @pytest.fixture(autouse=True)
    def _force_json_store(self, monkeypatch):
        monkeypatch.setitem(sys.modules, "chromadb", None)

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


class FakeChromaCollection:
    """Faithful in-memory stand-in for a chromadb collection.

    Mirrors the subset of the real API that ChromaVectorStore uses, including
    cosine distance (`1 - cosine_similarity`), metadata replacement semantics
    for `modify`, and `$and` handling in `where` filters.
    """

    def __init__(self, name: str, metadata: dict | None = None) -> None:
        self.name = name
        self.metadata = dict(metadata or {})
        self.ids: list[str] = []
        self.documents: dict[str, str] = {}
        self.embeddings: dict[str, list[float]] = {}
        self.metadatas: dict[str, dict] = {}
        self.calls: list[str] = []

    def count(self) -> int:
        self.calls.append("count")
        return len(self.ids)

    def get(self, ids: list[str]) -> dict:
        self.calls.append("get")
        return {"ids": [chunk_id for chunk_id in ids if chunk_id in self.documents]}

    def upsert(self, ids, documents, embeddings, metadatas) -> None:
        self.calls.append("upsert")
        for chunk_id, document, embedding, metadata in zip(
            ids, documents, embeddings, metadatas, strict=True
        ):
            if chunk_id not in self.documents:
                self.ids.append(chunk_id)
            self.documents[chunk_id] = document
            self.embeddings[chunk_id] = list(embedding)
            self.metadatas[chunk_id] = dict(metadata)

    def modify(self, metadata: dict) -> None:
        if "hnsw:space" in metadata:
            raise ValueError(
                "Changing the distance function of a collection once it is created "
                "is not supported currently."
            )
        self.calls.append("modify")
        preserved = (
            {"hnsw:space": self.metadata["hnsw:space"]}
            if "hnsw:space" in self.metadata
            else {}
        )
        preserved.update(metadata)
        self.metadata = preserved

    def _matches(self, metadata: dict, where: dict | None) -> bool:
        if not where:
            return True
        if "$and" in where:
            return all(self._matches(metadata, clause) for clause in where["$and"])
        return all(metadata.get(key) == value for key, value in where.items())

    def query(self, query_embeddings, n_results, where, include) -> dict:
        self.calls.append("query")
        probe = query_embeddings[0]
        scored = []
        for chunk_id in self.ids:
            if not self._matches(self.metadatas[chunk_id], where):
                continue
            similarity = cosine_similarity(probe, self.embeddings[chunk_id])
            scored.append((1.0 - similarity, chunk_id))
        scored.sort(key=lambda pair: (pair[0], pair[1]))
        selected = scored[:n_results]
        return {
            "ids": [[chunk_id for _, chunk_id in selected]],
            "documents": [[self.documents[chunk_id] for _, chunk_id in selected]],
            "metadatas": [[self.metadatas[chunk_id] for _, chunk_id in selected]],
            "distances": [[distance for distance, _ in selected]],
        }


class FakeChromaClient:
    """In-memory stand-in for chromadb.PersistentClient."""

    def __init__(self, path: str) -> None:
        self.path = path
        self.collections: dict[str, FakeChromaCollection] = {}
        self.deleted: list[str] = []

    def get_or_create_collection(self, name: str, metadata: dict | None = None):
        if name not in self.collections:
            self.collections[name] = FakeChromaCollection(name, metadata)
        return self.collections[name]

    def delete_collection(self, name: str) -> None:
        self.deleted.append(name)
        self.collections.pop(name, None)


class FakeChromaModule:
    """Minimal module object exposing PersistentClient."""

    def __init__(self) -> None:
        self.clients: list[FakeChromaClient] = []

    def PersistentClient(self, path: str) -> FakeChromaClient:  # noqa: N802
        client = FakeChromaClient(path)
        self.clients.append(client)
        return client


@pytest.fixture
def fake_chroma(monkeypatch):
    """Install the chromadb double so ChromaVectorStore can be exercised."""
    module = FakeChromaModule()
    monkeypatch.setitem(sys.modules, "chromadb", module)
    return module


@pytest.fixture
def chroma_store(fake_chroma, tmp_path):
    return ChromaVectorStore(tmp_path)


def chroma_records(adapter, texts, topic_prefix="t"):
    vectors = adapter.embed_documents(texts)
    return [
        VectorRecord(
            chunk_id=f"c{index}",
            document=text,
            embedding=vector,
            metadata={
                "asset_class": "GOLD",
                "topic": f"{topic_prefix}{index}",
                "review_status": "DRAFT",
            },
        )
        for index, (text, vector) in enumerate(zip(texts, vectors, strict=True))
    ]


class TestChromaVectorStore:
    """Every branch of the ChromaDB backend, against a faithful double."""

    def test_missing_package_is_reported(self, monkeypatch, tmp_path):
        monkeypatch.setitem(sys.modules, "chromadb", None)

        with pytest.raises(VectorStoreError, match="chromadb is not installed"):
            ChromaVectorStore(tmp_path)

    def test_backend_name(self, chroma_store):
        assert chroma_store.backend == "chromadb"

    def test_collection_requests_cosine_distance(self, chroma_store, fake_chroma):
        collection = fake_chroma.clients[0].collections[COLLECTION_NAME]

        assert collection.metadata["hnsw:space"] == "cosine"

    def test_describe_is_none_before_any_upsert(self, chroma_store):
        assert chroma_store.describe() is None

    def test_empty_upsert_is_a_noop(self, chroma_store):
        result = chroma_store.upsert([], "model-a", 8)

        assert result.inserted == 0
        assert result.updated == 0
        assert chroma_store.count() == 0

    def test_upsert_inserts_and_records_provenance(self, chroma_store, adapter):
        records = chroma_records(adapter, ["gold possession qabd", "zakat nisab"])

        result = chroma_store.upsert(records, adapter.model_name, adapter.dimension, "abc123")

        assert result.inserted == 2
        assert result.updated == 0
        info = chroma_store.describe()
        assert info.embedding_model == adapter.model_name
        assert info.dimension == adapter.dimension
        assert info.chunk_count == 2
        assert info.corpus_sha256 == "abc123"
        assert info.schema_version == STORE_SCHEMA_VERSION
        assert info.updated_at is not None

    def test_reupsert_counts_updates_not_inserts(self, chroma_store, adapter):
        records = chroma_records(adapter, ["gold possession", "zakat nisab"])
        chroma_store.upsert(records, adapter.model_name, adapter.dimension)

        result = chroma_store.upsert(records, adapter.model_name, adapter.dimension)

        assert result.inserted == 0
        assert result.updated == 2
        assert chroma_store.count() == 2

    def test_partial_overlap_splits_counts(self, chroma_store, adapter):
        chroma_store.upsert(
            chroma_records(adapter, ["gold possession"]), adapter.model_name, adapter.dimension
        )

        result = chroma_store.upsert(
            chroma_records(adapter, ["gold possession", "zakat nisab"]),
            adapter.model_name,
            adapter.dimension,
        )

        assert result.updated == 1
        assert result.inserted == 1

    def test_modify_preserves_the_distance_space(self, chroma_store, adapter, fake_chroma):
        chroma_store.upsert(
            chroma_records(adapter, ["gold"]), adapter.model_name, adapter.dimension, "d1"
        )
        collection = fake_chroma.clients[0].collections[COLLECTION_NAME]

        assert collection.metadata["hnsw:space"] == "cosine"
        assert collection.metadata["embedding_model"] == adapter.model_name

    def test_digest_is_retained_when_omitted_later(self, chroma_store, adapter):
        records = chroma_records(adapter, ["gold"])
        chroma_store.upsert(records, adapter.model_name, adapter.dimension, "first-digest")

        chroma_store.upsert(records, adapter.model_name, adapter.dimension)

        assert chroma_store.describe().corpus_sha256 == "first-digest"

    def test_digest_can_be_replaced(self, chroma_store, adapter):
        records = chroma_records(adapter, ["gold"])
        chroma_store.upsert(records, adapter.model_name, adapter.dimension, "first")

        chroma_store.upsert(records, adapter.model_name, adapter.dimension, "second")

        assert chroma_store.describe().corpus_sha256 == "second"

    def test_query_returns_ranked_hits(self, chroma_store, adapter):
        chroma_store.upsert(
            chroma_records(adapter, ["zakat nisab threshold on gold", "making charges jewellery"]),
            adapter.model_name,
            adapter.dimension,
        )

        hits = chroma_store.query(adapter.embed_query("zakat nisab"), 5, 0.0)

        assert hits
        assert hits[0].metadata["topic"] == "t0"
        assert [hit.similarity for hit in hits] == sorted(
            [hit.similarity for hit in hits], reverse=True
        )

    def test_query_similarity_is_one_minus_distance(self, chroma_store, adapter):
        text = "gold possession qabd settlement"
        chroma_store.upsert(chroma_records(adapter, [text]), adapter.model_name, adapter.dimension)

        hits = chroma_store.query(adapter.embed_query(text), 1, 0.0)

        assert abs(hits[0].similarity - 1.0) < 1e-9

    def test_query_threshold_filters_weak_hits(self, chroma_store, adapter):
        chroma_store.upsert(
            chroma_records(adapter, ["zakat nisab", "making charges jewellery dealer"]),
            adapter.model_name,
            adapter.dimension,
        )

        hits = chroma_store.query(adapter.embed_query("zakat nisab"), 5, 0.9)

        assert all(hit.similarity >= 0.9 for hit in hits)
        assert len(hits) < 2

    def test_query_respects_top_k(self, chroma_store, adapter):
        chroma_store.upsert(
            chroma_records(adapter, ["gold one", "gold two", "gold three"]),
            adapter.model_name,
            adapter.dimension,
        )

        assert len(chroma_store.query(adapter.embed_query("gold"), 2, 0.0)) <= 2

    def test_query_rejects_non_positive_top_k(self, chroma_store, adapter):
        with pytest.raises(ValueError, match="top_k"):
            chroma_store.query(adapter.embed_query("gold"), 0, 0.0)

    def test_asset_class_filter_builds_a_single_clause(self, chroma_store, adapter):
        records = chroma_records(adapter, ["gold possession"])
        records.append(
            VectorRecord(
                chunk_id="other",
                document="property guidance",
                embedding=adapter.embed_query("property guidance"),
                metadata={"asset_class": "PROPERTY", "topic": "p0"},
            )
        )
        chroma_store.upsert(records, adapter.model_name, adapter.dimension)

        hits = chroma_store.query(adapter.embed_query("guidance"), 5, 0.0, asset_class="PROPERTY")

        assert [hit.chunk_id for hit in hits] == ["other"]

    def test_metadata_filter_alone(self, chroma_store, adapter):
        chroma_store.upsert(
            chroma_records(adapter, ["gold one", "gold two"]),
            adapter.model_name,
            adapter.dimension,
        )

        hits = chroma_store.query(
            adapter.embed_query("gold"), 5, 0.0, metadata_filter={"topic": "t1"}
        )

        assert [hit.metadata["topic"] for hit in hits] == ["t1"]

    def test_combined_filters_use_an_and_clause(self, chroma_store, adapter):
        chroma_store.upsert(
            chroma_records(adapter, ["gold one", "gold two"]),
            adapter.model_name,
            adapter.dimension,
        )

        hits = chroma_store.query(
            adapter.embed_query("gold"),
            5,
            0.0,
            asset_class="GOLD",
            metadata_filter={"topic": "t1", "review_status": "DRAFT"},
        )

        assert [hit.metadata["topic"] for hit in hits] == ["t1"]

    def test_filter_with_no_match_returns_empty(self, chroma_store, adapter):
        chroma_store.upsert(
            chroma_records(adapter, ["gold one"]), adapter.model_name, adapter.dimension
        )

        hits = chroma_store.query(
            adapter.embed_query("gold"), 5, 0.0, metadata_filter={"topic": "absent"}
        )

        assert hits == []

    def test_reset_recreates_an_empty_cosine_collection(self, chroma_store, adapter, fake_chroma):
        chroma_store.upsert(
            chroma_records(adapter, ["gold"]), adapter.model_name, adapter.dimension
        )

        chroma_store.reset()

        assert chroma_store.count() == 0
        assert chroma_store.describe() is None
        assert COLLECTION_NAME in fake_chroma.clients[0].deleted
        collection = fake_chroma.clients[0].collections[COLLECTION_NAME]
        assert collection.metadata["hnsw:space"] == "cosine"

    def test_model_mismatch_guard_refuses_on_chroma(self, chroma_store, adapter):
        chroma_store.upsert(
            chroma_records(adapter, ["gold"]), adapter.model_name, adapter.dimension
        )

        with pytest.raises(EmbeddingModelMismatchError, match="--reset"):
            ensure_model_matches(chroma_store, "another-model", 384, allow_reset=False)

    def test_model_mismatch_guard_resets_on_chroma(self, chroma_store, adapter):
        chroma_store.upsert(
            chroma_records(adapter, ["gold"]), adapter.model_name, adapter.dimension
        )

        ensure_model_matches(chroma_store, "another-model", 384, allow_reset=True)

        assert chroma_store.count() == 0

    def test_matching_model_passes_the_guard(self, chroma_store, adapter):
        chroma_store.upsert(
            chroma_records(adapter, ["gold"]), adapter.model_name, adapter.dimension
        )

        ensure_model_matches(chroma_store, adapter.model_name, adapter.dimension, allow_reset=False)

        assert chroma_store.count() == 1

    def test_factory_prefers_chroma_when_importable(self, fake_chroma, tmp_path):
        store = build_vector_store(tmp_path)

        assert store.backend == "chromadb"

    def test_factory_falls_back_when_chroma_missing(self, monkeypatch, tmp_path):
        monkeypatch.setitem(sys.modules, "chromadb", None)

        store = build_vector_store(tmp_path)

        assert store.backend == "json-file"

    def test_factory_can_skip_chroma(self, fake_chroma, tmp_path):
        store = build_vector_store(tmp_path, prefer_chroma=False)

        assert store.backend == "json-file"

    def test_whole_corpus_round_trips_through_chroma(self, chroma_store, adapter, corpus_chunks):
        records = [
            VectorRecord(
                chunk_id=chunk.chunk_id,
                document=chunk.text,
                embedding=vector,
                metadata=chunk.metadata,
            )
            for chunk, vector in zip(
                corpus_chunks,
                adapter.embed_documents([c.text for c in corpus_chunks]),
                strict=True,
            )
        ]

        result = chroma_store.upsert(records, adapter.model_name, adapter.dimension, "corpus")

        assert result.inserted == len(corpus_chunks)
        hits = chroma_store.query(adapter.embed_query("is gold ribawi"), 5, 0.0)
        assert hits
        assert hits[0].metadata["review_status"] == "DRAFT"


class TestMetadataFilterHelpers:
    def test_asset_class_merges_into_the_filter(self):
        assert build_metadata_filter("GOLD", None) == {"asset_class": "GOLD"}

    def test_metadata_filter_passes_through(self):
        assert build_metadata_filter(None, {"topic": "zakat_rate"}) == {"topic": "zakat_rate"}

    def test_asset_class_overrides_a_conflicting_entry(self):
        merged = build_metadata_filter("GOLD", {"asset_class": "PROPERTY", "topic": "t"})

        assert merged == {"asset_class": "GOLD", "topic": "t"}

    def test_both_absent_gives_an_empty_filter(self):
        assert build_metadata_filter(None, None) == {}

    def test_matches_requires_every_criterion(self):
        metadata = {"asset_class": "GOLD", "topic": "zakat_rate"}

        assert metadata_matches(metadata, {"asset_class": "GOLD"})
        assert metadata_matches(metadata, metadata)
        assert not metadata_matches(metadata, {"asset_class": "PROPERTY"})
        assert not metadata_matches(metadata, {"missing": "x"})

    def test_empty_criteria_matches_everything(self):
        assert metadata_matches({}, {})


class TestJsonStoreMetadataFilter:
    def test_metadata_filter_narrows_results(self, populated, adapter):
        hits = populated.query(
            adapter.embed_query("zakat"), 10, 0.0, metadata_filter={"topic": "zakat_rate"}
        )

        assert hits
        assert all(hit.metadata["topic"] == "zakat_rate" for hit in hits)

    def test_combined_filters_narrow_further(self, populated, adapter):
        hits = populated.query(
            adapter.embed_query("gold"),
            10,
            0.0,
            asset_class="GOLD",
            metadata_filter={"review_status": "DRAFT"},
        )

        assert hits
        assert all(hit.metadata["review_status"] == "DRAFT" for hit in hits)

    def test_unmatched_filter_returns_empty(self, populated, adapter):
        hits = populated.query(
            adapter.embed_query("gold"), 10, 0.0, metadata_filter={"topic": "nope"}
        )

        assert hits == []

    def test_corpus_digest_is_stored_and_reported(self, store, adapter, corpus_chunks):
        store.upsert(
            records_for(adapter, corpus_chunks), adapter.model_name, adapter.dimension, "digest-x"
        )

        assert store.describe().corpus_sha256 == "digest-x"
        assert store.describe().schema_version == STORE_SCHEMA_VERSION


class TestCollectionStatusInspection:
    @pytest.fixture(autouse=True)
    def _force_json_store(self, monkeypatch):
        monkeypatch.setitem(sys.modules, "chromadb", None)

    def test_status_reports_an_empty_collection(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CHROMA_PERSIST_DIR", str(tmp_path))
        from app.core import config

        config.get_settings.cache_clear()
        try:
            status = ingest.inspect_collection(ingest.DEFAULT_CORPUS)
        finally:
            config.get_settings.cache_clear()

        assert status.exists is False
        assert status.chunk_count == 0
        assert status.embedding_model is None
        assert status.corpus_matches is False
        assert len(status.file_corpus_sha256) == 64

    def test_status_after_ingest_matches_the_corpus(self, tmp_path, monkeypatch, corpus_chunks):
        monkeypatch.setenv("CHROMA_PERSIST_DIR", str(tmp_path))
        from app.core import config

        config.get_settings.cache_clear()
        try:
            ingest.run_ingest()
            status = ingest.inspect_collection(ingest.DEFAULT_CORPUS)
        finally:
            config.get_settings.cache_clear()

        assert status.exists is True
        assert status.chunk_count == len(corpus_chunks)
        assert status.corpus_matches is True
        assert status.stored_corpus_sha256 == status.file_corpus_sha256
        assert status.schema_version == STORE_SCHEMA_VERSION
        assert status.backend == "json-file"

    def test_status_detects_corpus_drift(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CHROMA_PERSIST_DIR", str(tmp_path))
        from app.core import config

        config.get_settings.cache_clear()
        try:
            ingest.run_ingest()
            store = JsonFileVectorStore(tmp_path)
            payload = json.loads(store.path.read_text(encoding="utf-8"))
            payload["corpus_sha256"] = "0" * 64
            store.path.write_text(json.dumps(payload), encoding="utf-8")
            status = ingest.inspect_collection(ingest.DEFAULT_CORPUS)
        finally:
            config.get_settings.cache_clear()

        assert status.exists is True
        assert status.corpus_matches is False

    def test_verify_only_cli_does_not_mutate(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CHROMA_PERSIST_DIR", str(tmp_path))
        from app.core import config

        config.get_settings.cache_clear()
        try:
            code = ingest.main(["--verify-only"])
        finally:
            config.get_settings.cache_clear()

        assert code == ingest.EXIT_OK
        assert JsonFileVectorStore(tmp_path).count() == 0

    def test_status_alias_is_accepted(self):
        assert ingest.build_parser().parse_args(["--status"]).verify_only is True
        assert ingest.build_parser().parse_args(["--verify-only"]).verify_only is True
        assert ingest.build_parser().parse_args([]).verify_only is False

    def test_run_ingest_is_callable_with_defaults(self, tmp_path, monkeypatch, corpus_chunks):
        monkeypatch.setenv("CHROMA_PERSIST_DIR", str(tmp_path))
        from app.core import config

        config.get_settings.cache_clear()
        try:
            summary = ingest.run_ingest()
        finally:
            config.get_settings.cache_clear()

        assert summary.chunks == len(corpus_chunks)
        assert summary.corpus_sha256 is not None
        assert summary.dry_run is False

    def test_run_alias_points_at_run_ingest(self):
        assert ingest.run is ingest.run_ingest

    def test_skip_checksum_still_records_the_digest(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CHROMA_PERSIST_DIR", str(tmp_path))
        from app.core import config

        config.get_settings.cache_clear()
        try:
            summary = ingest.run_ingest(skip_checksum=True, dry_run=True)
        finally:
            config.get_settings.cache_clear()

        assert summary.corpus_sha256 is not None


class TestFullGroundedAccuracy:
    """The committed eval set must reach a perfect grounded hit rate."""

    def test_all_grounded_cases_hit(self, populated, adapter, eval_payload):
        grounded = [c for c in eval_payload["cases"] if c["category"] == "grounded"]
        retrieval = eval_payload["retrieval"]

        misses = []
        for case in grounded:
            results = populated.query(
                adapter.embed_query(case["query"]),
                retrieval["top_k"],
                retrieval["min_similarity"],
            )
            topics = [hit.metadata["topic"] for hit in results]
            if not any(topic in topics for topic in case["expected_topics"]):
                misses.append(case["case_id"])

        assert misses == [], f"grounded misses: {misses}"
        assert len(grounded) == 25
