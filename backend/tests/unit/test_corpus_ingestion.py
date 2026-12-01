"""Unit tests for the Shariah corpus, its manifest and the ingestion CLI."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import logging
import sys
from pathlib import Path

import pytest

from app.repositories.shariah_vector_repository import (
    EmbeddingModelMismatchError,
    JsonFileVectorStore,
    VectorRecord,
    VectorStoreError,
    build_vector_store,
    ensure_model_matches,
)
from app.services.adapters.embedding import (
    DETERMINISTIC_DIMENSION,
    DETERMINISTIC_MODEL_NAME,
    DeterministicEmbeddingAdapter,
    EmbeddingAdapter,
    EmbeddingError,
    LocalSentenceTransformerAdapter,
    build_embedding_adapter,
    canonicalize,
    cosine_similarity,
    tokenize,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
INGEST_SCRIPT = REPO_ROOT / "data-pipeline" / "ingest.py"
EVAL_PATH = REPO_ROOT / "docs" / "eval" / "gold_rag_eval.json"

MIN_CHUNKS = 25
MAX_CHUNKS = 35


def load_module():
    """Import the ingest CLI by path, registering it for dataclass resolution."""
    spec = importlib.util.spec_from_file_location("ingest_shariah_corpus", INGEST_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


ingest = load_module()


def corpus_payload() -> dict:
    return json.loads(ingest.DEFAULT_CORPUS.read_text(encoding="utf-8"))


def valid_entry(**overrides) -> dict:
    entry = {
        "chunk_id": "test-001",
        "topic": "spot_settlement",
        "text": " ".join(["settlement"] * 30),
        "asset_class": "GOLD",
        "source_title": "Test source",
        "standard_reference": "Test reference",
        "section": "Test section",
        "section_number": None,
        "publication_period": "2026",
        "jurisprudence_standard": "AAOIFI",
        "review_status": "DRAFT",
        "shariah_certified": False,
        "verification_required": True,
    }
    entry.update(overrides)
    return entry


def write_corpus(tmp_path: Path, entries: list[dict] | None = None, **root) -> Path:
    payload = {"schema_version": 1, "chunks": entries if entries is not None else []}
    payload.update(root)
    path = tmp_path / "corpus.json"
    path.write_bytes(json.dumps(payload, ensure_ascii=False).encode("utf-8"))
    return path


def write_manifest(tmp_path: Path, corpus_path: Path, digest: str | None = None) -> Path:
    path = tmp_path / "corpus.sha256"
    actual = digest or hashlib.sha256(corpus_path.read_bytes()).hexdigest()
    path.write_text(f"{actual}  {corpus_path.name}\n", encoding="utf-8")
    return path


def many_entries(count: int = MIN_CHUNKS) -> list[dict]:
    return [valid_entry(chunk_id=f"test-{index:03d}") for index in range(count)]


class TestCommittedCorpusIntegrity:
    def test_files_exist(self):
        assert ingest.DEFAULT_CORPUS.is_file()
        assert ingest.DEFAULT_CHECKSUM.is_file()

    def test_checksum_matches_manifest(self):
        digest = ingest.verify_checksum(ingest.DEFAULT_CORPUS, ingest.DEFAULT_CHECKSUM)

        assert digest == hashlib.sha256(ingest.DEFAULT_CORPUS.read_bytes()).hexdigest()

    def test_file_is_utf8_lf_without_bom(self):
        raw = ingest.DEFAULT_CORPUS.read_bytes()

        assert b"\r\n" not in raw
        assert not raw.startswith(b"\xef\xbb\xbf")
        raw.decode("utf-8")

    def test_chunk_count_is_in_the_agreed_range(self):
        chunks = corpus_payload()["chunks"]

        assert MIN_CHUNKS <= len(chunks) <= MAX_CHUNKS

    def test_chunk_ids_are_unique(self):
        chunks = corpus_payload()["chunks"]
        ids = [chunk["chunk_id"] for chunk in chunks]

        assert len(ids) == len(set(ids))

    def test_every_chunk_is_draft_and_uncertified(self):
        for chunk in corpus_payload()["chunks"]:
            assert chunk["review_status"] == "DRAFT", chunk["chunk_id"]
            assert chunk["shariah_certified"] is False, chunk["chunk_id"]
            assert chunk["verification_required"] is True, chunk["chunk_id"]

    def test_every_chunk_carries_required_metadata(self):
        for chunk in corpus_payload()["chunks"]:
            for field in ingest.REQUIRED_CHUNK_FIELDS:
                assert chunk.get(field), f"{chunk['chunk_id']} missing {field}"

    def test_section_numbers_are_null_pending_review(self):
        for chunk in corpus_payload()["chunks"]:
            assert chunk["section_number"] is None, chunk["chunk_id"]

    def test_zakat_chunks_are_not_attributed_to_standard_57(self):
        zakat = [c for c in corpus_payload()["chunks"] if c["topic"].startswith("zakat")]

        assert zakat
        for chunk in zakat:
            reference = chunk["standard_reference"]
            assert "No. 35" in reference, chunk["chunk_id"]
            assert "not AAOIFI SS 57" in reference, chunk["chunk_id"]

    def test_platform_policy_chunks_are_not_claimed_as_shariah_sources(self):
        policy = [
            c
            for c in corpus_payload()["chunks"]
            if c["jurisprudence_standard"] == "PLATFORM_POLICY"
        ]

        assert policy
        for chunk in policy:
            assert "not a Shariah source" in chunk["standard_reference"]

    def test_corpus_declares_its_draft_status(self):
        payload = corpus_payload()

        notice = payload["status_notice"].lower()

        assert "not shariah-certified" in notice
        assert "draft" in notice

    def test_required_topics_are_covered(self):
        topics = {chunk["topic"] for chunk in corpus_payload()["chunks"]}

        for expected in (
            "spot_settlement",
            "constructive_possession",
            "deferred_exchange_prohibition",
            "gold_for_gold_exchange",
            "zakat_nisab",
            "zakat_rate",
            "gold_etf",
            "physical_bullion",
            "no_fatwa",
            "out_of_scope_instruments",
        ):
            assert expected in topics, expected


class TestChecksumVerification:
    def test_mismatch_is_rejected(self, tmp_path):
        corpus = write_corpus(tmp_path, many_entries())
        manifest = write_manifest(tmp_path, corpus, digest="0" * 64)

        with pytest.raises(ingest.ChecksumError, match="mismatch"):
            ingest.verify_checksum(corpus, manifest)

    def test_bare_hex_manifest_is_accepted(self, tmp_path):
        corpus = write_corpus(tmp_path, many_entries())
        digest = hashlib.sha256(corpus.read_bytes()).hexdigest()
        manifest = tmp_path / "bare.sha256"
        manifest.write_text(digest, encoding="utf-8")

        assert ingest.verify_checksum(corpus, manifest) == digest

    @pytest.mark.parametrize("content", ["", "   ", "nonsense", "z" * 64])
    def test_malformed_manifest_is_rejected(self, tmp_path, content):
        corpus = write_corpus(tmp_path, many_entries())
        manifest = tmp_path / "bad.sha256"
        manifest.write_text(content, encoding="utf-8")

        with pytest.raises(ingest.ChecksumError):
            ingest.verify_checksum(corpus, manifest)

    def test_missing_manifest_is_rejected(self, tmp_path):
        corpus = write_corpus(tmp_path, many_entries())

        with pytest.raises(ingest.ChecksumError, match="cannot read"):
            ingest.verify_checksum(corpus, tmp_path / "absent.sha256")

    def test_single_byte_change_is_detected(self, tmp_path):
        corpus = write_corpus(tmp_path, many_entries())
        before = ingest.compute_digest(corpus)
        corpus.write_bytes(corpus.read_bytes().replace(b"GOLD", b"gold", 1))

        assert ingest.compute_digest(corpus) != before


class TestCorpusValidation:
    def test_valid_corpus_parses(self, tmp_path):
        chunks = ingest.load_corpus(write_corpus(tmp_path, many_entries()))

        assert len(chunks) == MIN_CHUNKS
        assert chunks[0].metadata["review_status"] == "DRAFT"

    def test_missing_file_is_rejected(self, tmp_path):
        with pytest.raises(ingest.ValidationError, match="not found"):
            ingest.load_corpus(tmp_path / "absent.json")

    def test_invalid_json_is_rejected(self, tmp_path):
        path = tmp_path / "bad.json"
        path.write_text("{not json", encoding="utf-8")

        with pytest.raises(ingest.ValidationError, match="not valid JSON"):
            ingest.load_corpus(path)

    def test_non_object_root_is_rejected(self, tmp_path):
        path = tmp_path / "list.json"
        path.write_text("[]", encoding="utf-8")

        with pytest.raises(ingest.ValidationError, match="root must be"):
            ingest.load_corpus(path)

    def test_empty_chunks_is_rejected(self, tmp_path):
        with pytest.raises(ingest.ValidationError, match="non-empty"):
            ingest.load_corpus(write_corpus(tmp_path, []))

    def test_too_few_chunks_is_rejected(self, tmp_path):
        with pytest.raises(ingest.ValidationError, match="at least"):
            ingest.load_corpus(write_corpus(tmp_path, many_entries(3)))

    def test_duplicate_chunk_id_is_rejected(self, tmp_path):
        entries = many_entries()
        entries[5]["chunk_id"] = entries[0]["chunk_id"]

        with pytest.raises(ingest.ValidationError, match="duplicate chunk_id"):
            ingest.load_corpus(write_corpus(tmp_path, entries))

    @pytest.mark.parametrize("field", list(ingest.REQUIRED_CHUNK_FIELDS))
    def test_missing_required_field_is_rejected(self, tmp_path, field):
        entries = many_entries()
        del entries[0][field]

        with pytest.raises(ingest.ValidationError, match=f"missing field {field}"):
            ingest.load_corpus(write_corpus(tmp_path, entries))

    @pytest.mark.parametrize("value", ["", "   ", 42, None])
    def test_blank_or_non_string_field_is_rejected(self, tmp_path, value):
        entries = many_entries()
        entries[0]["section"] = value

        with pytest.raises(ingest.ValidationError, match="non-empty string"):
            ingest.load_corpus(write_corpus(tmp_path, entries))

    def test_unknown_review_status_is_rejected(self, tmp_path):
        entries = many_entries()
        entries[0]["review_status"] = "CERTIFIED"

        with pytest.raises(ingest.ValidationError, match="not recognised"):
            ingest.load_corpus(write_corpus(tmp_path, entries))

    @pytest.mark.parametrize("value", [True, "false", None, 1])
    def test_claiming_certification_is_rejected(self, tmp_path, value):
        entries = many_entries()
        entries[0]["shariah_certified"] = value

        with pytest.raises(ingest.ValidationError, match="must be false"):
            ingest.load_corpus(write_corpus(tmp_path, entries))

    def test_very_short_text_is_rejected(self, tmp_path):
        entries = many_entries()
        entries[0]["text"] = "too short"

        with pytest.raises(ingest.ValidationError, match="too short"):
            ingest.load_corpus(write_corpus(tmp_path, entries))

    def test_non_object_entry_is_rejected(self, tmp_path):
        entries = many_entries()
        entries[2] = "a string"

        with pytest.raises(ingest.ValidationError, match="not an object"):
            ingest.load_corpus(write_corpus(tmp_path, entries))


class TestChunking:
    def test_short_text_is_a_single_chunk(self):
        assert ingest.split_text("one two three") == ["one two three"]

    def test_long_text_splits_with_overlap(self):
        words = [f"w{index}" for index in range(1400)]
        windows = ingest.split_text(" ".join(words), max_words=600, overlap=100)

        assert len(windows) == 3
        assert windows[0].split()[0] == "w0"
        assert windows[1].split()[0] == "w500"
        assert windows[0].split()[-100:] == windows[1].split()[:100]

    def test_split_is_deterministic(self):
        text = " ".join(f"w{index}" for index in range(2000))

        assert ingest.split_text(text) == ingest.split_text(text)

    def test_exact_boundary_stays_one_chunk(self):
        text = " ".join(f"w{index}" for index in range(600))

        assert len(ingest.split_text(text, max_words=600, overlap=100)) == 1

    @pytest.mark.parametrize(("max_words", "overlap"), [(0, 0), (-1, 0), (100, 100), (100, -1)])
    def test_invalid_window_parameters_are_rejected(self, max_words, overlap):
        with pytest.raises(ValueError, match="must be"):
            ingest.split_text("some text here", max_words=max_words, overlap=overlap)

    def test_long_entry_produces_indexed_chunk_ids(self, tmp_path):
        entries = many_entries()
        entries[0]["text"] = " ".join(f"w{index}" for index in range(1300))

        chunks = ingest.load_corpus(write_corpus(tmp_path, entries))
        split = [c for c in chunks if c.metadata["source_chunk_id"] == entries[0]["chunk_id"]]

        assert len(split) > 1
        assert [c.chunk_id for c in split] == [f"{entries[0]['chunk_id']}#{i}" for i in range(3)]
        assert [c.metadata["chunk_index"] for c in split] == [0, 1, 2]

    def test_single_chunk_entries_keep_a_clean_id(self, tmp_path):
        chunks = ingest.load_corpus(write_corpus(tmp_path, many_entries()))

        assert chunks[0].chunk_id == "test-000"
        assert chunks[0].metadata["chunk_index"] == 0


class TestEmbeddingAdapter:
    def test_deterministic_adapter_satisfies_the_protocol(self):
        adapter = DeterministicEmbeddingAdapter()

        assert isinstance(adapter, EmbeddingAdapter)
        assert adapter.model_name == DETERMINISTIC_MODEL_NAME
        assert adapter.dimension == DETERMINISTIC_DIMENSION

    def test_embeddings_are_deterministic_across_instances(self):
        first = DeterministicEmbeddingAdapter().embed_query("gold possession qabd")
        second = DeterministicEmbeddingAdapter().embed_query("gold possession qabd")

        assert first == second

    def test_vectors_have_the_declared_dimension(self):
        adapter = DeterministicEmbeddingAdapter()
        vectors = adapter.embed_documents(["gold is ribawi", "zakat nisab threshold"])

        assert all(len(vector) == adapter.dimension for vector in vectors)

    def test_vectors_are_unit_length(self):
        vector = DeterministicEmbeddingAdapter().embed_query("deferred settlement prohibited")
        norm = sum(value * value for value in vector)

        assert abs(norm - 1.0) < 1e-9

    def test_empty_text_gives_a_zero_vector(self):
        vector = DeterministicEmbeddingAdapter().embed_query("")

        assert vector == [0.0] * DETERMINISTIC_DIMENSION

    def test_similar_text_scores_higher_than_unrelated_text(self):
        adapter = DeterministicEmbeddingAdapter()
        query = adapter.embed_query("zakat nisab threshold on gold")
        related = adapter.embed_query("the nisab threshold for zakat on gold holdings")
        unrelated = adapter.embed_query("making charges on jewellery at a dealer")

        assert cosine_similarity(query, related) > cosine_similarity(query, unrelated)

    def test_custom_dimension_is_honoured(self):
        adapter = DeterministicEmbeddingAdapter(dimension=64)

        assert adapter.dimension == 64
        assert len(adapter.embed_query("gold")) == 64

    def test_non_positive_dimension_is_rejected(self):
        with pytest.raises(ValueError, match="positive"):
            DeterministicEmbeddingAdapter(dimension=0)

    def test_tokenizer_drops_short_and_common_words(self):
        tokens = tokenize("The gold is NOT a with so")

        assert "gold" in tokens
        assert "the" not in tokens
        assert "not" not in tokens
        assert "is" not in tokens

    def test_cosine_of_identical_vectors_is_one(self):
        vector = DeterministicEmbeddingAdapter().embed_query("gold")

        assert abs(cosine_similarity(vector, vector) - 1.0) < 1e-9

    def test_cosine_with_zero_vector_is_zero(self):
        assert cosine_similarity([0.0, 0.0], [1.0, 1.0]) == 0.0

    def test_cosine_rejects_mismatched_dimensions(self):
        with pytest.raises(ValueError, match="same dimension"):
            cosine_similarity([1.0], [1.0, 2.0])

    def test_real_adapter_reports_missing_dependency(self, monkeypatch):
        monkeypatch.setitem(sys.modules, "sentence_transformers", None)
        with pytest.raises(EmbeddingError, match="sentence-transformers"):
            LocalSentenceTransformerAdapter("paraphrase-multilingual-MiniLM-L12-v2")

    def test_factory_falls_back_and_renames_the_model(self, monkeypatch, settings_factory, caplog):
        monkeypatch.setitem(sys.modules, "sentence_transformers", None)
        settings = settings_factory(
            DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
            FIREBASE_PROJECT_ID="test-project",
        )

        with caplog.at_level(logging.WARNING):
            adapter = build_embedding_adapter(settings)

        assert adapter.model_name == DETERMINISTIC_MODEL_NAME
        assert adapter.model_name != settings.EMBEDDING_MODEL
        assert any("deterministic" in record.getMessage() for record in caplog.records)

    def test_factory_can_refuse_to_fall_back(self, monkeypatch, settings_factory):
        monkeypatch.setitem(sys.modules, "sentence_transformers", None)
        settings = settings_factory(
            DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
            FIREBASE_PROJECT_ID="test-project",
        )

        with pytest.raises(EmbeddingError):
            build_embedding_adapter(settings, allow_deterministic_fallback=False)


class TestVectorStoreUnit:
    def records(self, adapter, texts):
        vectors = adapter.embed_documents(texts)
        return [
            VectorRecord(
                chunk_id=f"c{index}",
                document=text,
                embedding=vector,
                metadata={"asset_class": "GOLD", "topic": f"t{index}"},
            )
            for index, (text, vector) in enumerate(zip(texts, vectors, strict=True))
        ]

    def test_empty_store_describes_nothing(self, tmp_path):
        store = JsonFileVectorStore(tmp_path)

        assert store.describe() is None
        assert store.count() == 0
        assert store.query([0.0] * 8, top_k=3, min_similarity=0.0) == []

    def test_upsert_then_describe(self, tmp_path):
        adapter = DeterministicEmbeddingAdapter(dimension=64)
        store = JsonFileVectorStore(tmp_path)

        result = store.upsert(
            self.records(adapter, ["gold possession", "zakat nisab"]),
            adapter.model_name,
            adapter.dimension,
        )

        assert result.inserted == 2
        assert result.updated == 0
        info = store.describe()
        assert info.embedding_model == adapter.model_name
        assert info.dimension == 64
        assert info.chunk_count == 2

    def test_reupsert_updates_without_duplicating(self, tmp_path):
        adapter = DeterministicEmbeddingAdapter(dimension=64)
        store = JsonFileVectorStore(tmp_path)
        records = self.records(adapter, ["gold possession", "zakat nisab"])

        store.upsert(records, adapter.model_name, adapter.dimension)
        result = store.upsert(records, adapter.model_name, adapter.dimension)

        assert result.inserted == 0
        assert result.updated == 2
        assert store.count() == 2

    def test_wrong_dimension_is_rejected(self, tmp_path):
        store = JsonFileVectorStore(tmp_path)
        bad = [VectorRecord(chunk_id="c0", document="d", embedding=[0.1, 0.2], metadata={})]

        with pytest.raises(VectorStoreError, match="dimension"):
            store.upsert(bad, "model", 8)

    def test_reset_clears_the_collection(self, tmp_path):
        adapter = DeterministicEmbeddingAdapter(dimension=32)
        store = JsonFileVectorStore(tmp_path)
        store.upsert(self.records(adapter, ["gold"]), adapter.model_name, adapter.dimension)

        store.reset()

        assert store.count() == 0
        assert store.describe() is None

    def test_malformed_store_file_is_reported(self, tmp_path):
        store = JsonFileVectorStore(tmp_path)
        store.path.parent.mkdir(parents=True, exist_ok=True)
        store.path.write_text("{}", encoding="utf-8")

        with pytest.raises(VectorStoreError, match="malformed"):
            store.count()

    def test_query_rejects_non_positive_top_k(self, tmp_path):
        adapter = DeterministicEmbeddingAdapter(dimension=32)
        store = JsonFileVectorStore(tmp_path)
        store.upsert(self.records(adapter, ["gold"]), adapter.model_name, adapter.dimension)

        with pytest.raises(ValueError, match="top_k"):
            store.query(adapter.embed_query("gold"), top_k=0, min_similarity=0.0)

    def test_factory_returns_the_json_store_without_chromadb(self, tmp_path):
        store = build_vector_store(tmp_path)

        assert store.backend in {"json-file", "chromadb"}


class TestModelMismatchGuard:
    def seed(self, tmp_path, model: str, dimension: int):
        adapter = DeterministicEmbeddingAdapter(dimension=dimension)
        store = JsonFileVectorStore(tmp_path)
        store.upsert(
            [
                VectorRecord(
                    chunk_id="c0",
                    document="gold",
                    embedding=adapter.embed_query("gold"),
                    metadata={},
                )
            ],
            model,
            dimension,
        )
        return store

    def test_same_model_is_allowed(self, tmp_path):
        store = self.seed(tmp_path, "model-a", 32)

        ensure_model_matches(store, "model-a", 32, allow_reset=False)

        assert store.count() == 1

    def test_different_model_is_refused(self, tmp_path):
        store = self.seed(tmp_path, "model-a", 32)

        with pytest.raises(EmbeddingModelMismatchError, match="--reset"):
            ensure_model_matches(store, "model-b", 32, allow_reset=False)

        assert store.count() == 1

    def test_different_dimension_is_refused(self, tmp_path):
        store = self.seed(tmp_path, "model-a", 32)

        with pytest.raises(EmbeddingModelMismatchError):
            ensure_model_matches(store, "model-a", 64, allow_reset=False)

    def test_reset_clears_a_mismatched_collection(self, tmp_path, caplog):
        store = self.seed(tmp_path, "model-a", 32)

        with caplog.at_level(logging.WARNING):
            ensure_model_matches(store, "model-b", 32, allow_reset=True)

        assert store.count() == 0
        assert any("resetting collection" in r.getMessage() for r in caplog.records)

    def test_empty_collection_never_blocks(self, tmp_path):
        ensure_model_matches(JsonFileVectorStore(tmp_path), "any-model", 8, allow_reset=False)


class TestDryRunAndCli:
    def test_dry_run_on_the_committed_corpus(self):
        summary = ingest.run(
            ingest.DEFAULT_CORPUS,
            ingest.DEFAULT_CHECKSUM,
            skip_checksum=False,
            dry_run=True,
            reset=False,
        )

        assert summary.dry_run is True
        assert summary.chunks >= MIN_CHUNKS
        assert summary.inserted == 0
        assert summary.updated == 0
        assert summary.backend == "none"
        assert summary.dimension > 0

    def test_dry_run_fails_on_bad_checksum(self, tmp_path):
        corpus = write_corpus(tmp_path, many_entries())
        manifest = write_manifest(tmp_path, corpus, digest="1" * 64)

        with pytest.raises(ingest.ChecksumError):
            ingest.run(corpus, manifest, skip_checksum=False, dry_run=True, reset=False)

    def test_skip_checksum_bypasses_a_wrong_manifest(self, tmp_path, caplog):
        corpus = write_corpus(tmp_path, many_entries())
        manifest = write_manifest(tmp_path, corpus, digest="2" * 64)

        with caplog.at_level(logging.WARNING, logger="ingest_shariah_corpus"):
            summary = ingest.run(corpus, manifest, skip_checksum=True, dry_run=True, reset=False)

        assert summary.chunks == MIN_CHUNKS
        assert any("checksum verification skipped" in r.getMessage() for r in caplog.records)

    def test_cli_success_exit_code(self):
        assert ingest.main(["--dry-run"]) == ingest.EXIT_OK

    def test_cli_checksum_exit_code(self, tmp_path):
        corpus = write_corpus(tmp_path, many_entries())
        manifest = write_manifest(tmp_path, corpus, digest="3" * 64)

        code = ingest.main(
            ["--corpus-path", str(corpus), "--checksum-path", str(manifest), "--dry-run"]
        )

        assert code == ingest.EXIT_CHECKSUM

    def test_cli_validation_exit_code(self, tmp_path):
        corpus = write_corpus(tmp_path, many_entries(2))
        manifest = write_manifest(tmp_path, corpus)

        code = ingest.main(
            ["--corpus-path", str(corpus), "--checksum-path", str(manifest), "--dry-run"]
        )

        assert code == ingest.EXIT_VALIDATION

    def test_parser_defaults_and_flags(self):
        args = ingest.build_parser().parse_args([])

        assert args.corpus_path == ingest.DEFAULT_CORPUS
        assert args.checksum_path == ingest.DEFAULT_CHECKSUM
        assert args.skip_checksum is False
        assert args.dry_run is False
        assert args.reset is False

    def test_reset_flag_parses(self):
        assert ingest.build_parser().parse_args(["--reset"]).reset is True


class TestEvalSetSchema:
    def payload(self) -> dict:
        return json.loads(EVAL_PATH.read_text(encoding="utf-8"))

    def test_file_exists_and_is_valid_json(self):
        assert EVAL_PATH.is_file()
        assert isinstance(self.payload(), dict)

    def test_has_around_twenty_five_cases(self):
        assert len(self.payload()["cases"]) >= 25

    def test_case_ids_are_unique(self):
        ids = [case["case_id"] for case in self.payload()["cases"]]

        assert len(ids) == len(set(ids))

    def test_retrieval_settings_are_present(self):
        retrieval = self.payload()["retrieval"]

        assert retrieval["top_k"] > 0
        assert 0.0 <= retrieval["min_similarity"] <= 1.0

    def test_every_case_has_a_known_category(self):
        for case in self.payload()["cases"]:
            assert case["category"] in {"grounded", "refusal"}
            assert case["query"].strip()
            assert isinstance(case["expect_grounded"], bool)

    def test_grounded_cases_declare_expected_topics(self):
        grounded = [c for c in self.payload()["cases"] if c["category"] == "grounded"]

        assert len(grounded) >= 25
        for case in grounded:
            assert case["expect_grounded"] is True
            assert case["expected_topics"]

    def test_refusal_cases_are_deferred_to_the_guard_service(self):
        refusal = [c for c in self.payload()["cases"] if c["category"] == "refusal"]

        assert refusal
        for case in refusal:
            assert case["expect_grounded"] is False
            assert case["guard_expected"] is True
            assert "expected_topics" not in case

    def test_expected_topics_exist_in_the_corpus(self):
        topics = {chunk["topic"] for chunk in corpus_payload()["chunks"]}

        for case in self.payload()["cases"]:
            for topic in case.get("expected_topics", []) + case.get(
                "preferred_citation_topics", []
            ):
                assert topic in topics, f"{case['case_id']} references unknown topic {topic}"


class FakeSentenceTransformerModel:
    """Stand-in for a loaded sentence-transformers model."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.encode_calls: list[dict] = []

    def get_sentence_embedding_dimension(self) -> int:
        return 4

    def encode(self, texts, normalize_embeddings):
        self.encode_calls.append(
            {"texts": list(texts), "normalize_embeddings": normalize_embeddings}
        )
        return [[0.5, 0.5, 0.5, 0.5] for _ in texts]


class FakeSentenceTransformersModule:
    """Minimal module object exposing SentenceTransformer."""

    def __init__(self) -> None:
        self.created: list[FakeSentenceTransformerModel] = []

    def SentenceTransformer(self, name: str):  # noqa: N802
        model = FakeSentenceTransformerModel(name)
        self.created.append(model)
        return model


@pytest.fixture
def fake_sentence_transformers(monkeypatch):
    """Install a sentence-transformers double so the real adapter can run."""
    module = FakeSentenceTransformersModule()
    monkeypatch.setitem(sys.modules, "sentence_transformers", module)
    return module


class TestLocalSentenceTransformerAdapterWithDouble:
    """Exercises the real adapter's contract without the heavy dependency."""

    def test_adapter_loads_the_named_model(self, fake_sentence_transformers):
        adapter = LocalSentenceTransformerAdapter("paraphrase-multilingual-MiniLM-L12-v2")

        assert adapter.model_name == "paraphrase-multilingual-MiniLM-L12-v2"
        assert fake_sentence_transformers.created[0].name == adapter.model_name

    def test_dimension_comes_from_the_model(self, fake_sentence_transformers):
        adapter = LocalSentenceTransformerAdapter("m")

        assert adapter.dimension == 4

    def test_satisfies_the_protocol(self, fake_sentence_transformers):
        assert isinstance(LocalSentenceTransformerAdapter("m"), EmbeddingAdapter)

    def test_embed_documents_requests_normalised_vectors(self, fake_sentence_transformers):
        adapter = LocalSentenceTransformerAdapter("m")

        vectors = adapter.embed_documents(["gold", "zakat"])

        assert vectors == [[0.5, 0.5, 0.5, 0.5], [0.5, 0.5, 0.5, 0.5]]
        call = fake_sentence_transformers.created[0].encode_calls[0]
        assert call["normalize_embeddings"] is True
        assert call["texts"] == ["gold", "zakat"]

    def test_embed_query_returns_a_single_vector(self, fake_sentence_transformers):
        adapter = LocalSentenceTransformerAdapter("m")

        vector = adapter.embed_query("gold")

        assert vector == [0.5, 0.5, 0.5, 0.5]
        assert fake_sentence_transformers.created[0].encode_calls[0]["texts"] == ["gold"]

    def test_values_are_converted_to_plain_floats(self, fake_sentence_transformers):
        vector = LocalSentenceTransformerAdapter("m").embed_query("gold")

        assert all(isinstance(value, float) for value in vector)

    def test_factory_returns_the_real_adapter_when_available(
        self, fake_sentence_transformers, settings_factory
    ):
        settings = settings_factory(
            DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
            FIREBASE_PROJECT_ID="test-project",
        )

        adapter = build_embedding_adapter(settings)

        assert isinstance(adapter, LocalSentenceTransformerAdapter)
        assert adapter.model_name == settings.EMBEDDING_MODEL


class TestEmbeddingFactoryApiProvider:
    def settings(self, settings_factory):
        return settings_factory(
            DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
            FIREBASE_PROJECT_ID="test-project",
            EMBEDDING_PROVIDER="api",
        )

    def test_api_provider_falls_back_with_a_warning(self, settings_factory, caplog):
        with caplog.at_level(logging.WARNING):
            adapter = build_embedding_adapter(self.settings(settings_factory))

        assert adapter.model_name == DETERMINISTIC_MODEL_NAME
        assert any("deterministic" in record.getMessage() for record in caplog.records)

    def test_api_provider_refuses_without_fallback(self, settings_factory):
        with pytest.raises(EmbeddingError, match="no embedding provider"):
            build_embedding_adapter(
                self.settings(settings_factory), allow_deterministic_fallback=False
            )


class TestCanonicalization:
    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("instalments", "instalment"),
            ("installment", "instalment"),
            ("installments", "instalment"),
            ("zakah", "zakat"),
            ("zakaat", "zakat"),
            ("jewelry", "jewellery"),
            ("jeweller", "jewellery"),
            ("etf", "fund"),
            ("etfs", "fund"),
            ("coins", "bullion"),
            ("bars", "bullion"),
            ("karat", "purity"),
            ("deferred", "deferment"),
            ("threshold", "nisab"),
            ("bitcoin", "cryptocurrency"),
        ],
    )
    def test_known_variants_fold_together(self, raw, expected):
        assert canonicalize(raw) == expected

    def test_british_and_american_spellings_agree(self):
        assert canonicalize("jewellery") == canonicalize("jewelry")
        assert canonicalize("instalment") == canonicalize("installment")

    def test_plurals_are_stemmed(self):
        assert canonicalize("providers") == "provider"
        assert canonicalize("charges") == "charge"

    def test_short_words_keep_their_form(self):
        assert canonicalize("gas") == "gas"

    def test_unknown_words_pass_through(self):
        assert canonicalize("peshawar") == "peshawar"

    def test_canonicalization_is_idempotent(self):
        for token in ("instalments", "zakah", "etfs", "coins"):
            once = canonicalize(token)
            assert canonicalize(once) == once

    def test_tokenize_applies_canonicalization(self):
        tokens = tokenize("Monthly instalments at the jeweller for zakah")

        assert "instalment" in tokens
        assert "jewellery" in tokens
        assert "zakat" in tokens

    def test_tokenize_is_deterministic(self):
        text = "Buying gold in monthly instalments from a jeweller"

        assert tokenize(text) == tokenize(text)


class TestJsonStoreErrorPaths:
    def test_unreadable_json_is_reported(self, tmp_path):
        store = JsonFileVectorStore(tmp_path)
        store.path.parent.mkdir(parents=True, exist_ok=True)
        store.path.write_text("{ this is not json", encoding="utf-8")

        with pytest.raises(VectorStoreError, match="cannot read"):
            store.count()

    def test_describe_is_none_when_model_is_absent(self, tmp_path):
        store = JsonFileVectorStore(tmp_path)
        store.path.parent.mkdir(parents=True, exist_ok=True)
        store.path.write_text(
            json.dumps({"records": {}, "embedding_model": None}), encoding="utf-8"
        )

        assert store.describe() is None

    def test_failed_save_removes_the_temporary_file(self, tmp_path, monkeypatch):
        store = JsonFileVectorStore(tmp_path)
        adapter = DeterministicEmbeddingAdapter(dimension=8)
        record = VectorRecord(
            chunk_id="c0",
            document="gold",
            embedding=adapter.embed_query("gold")[:8],
            metadata={},
        )

        def explode(*_args, **_kwargs):
            raise OSError("disk full")

        monkeypatch.setattr(json, "dump", explode)

        with pytest.raises(OSError, match="disk full"):
            store.upsert([record], adapter.model_name, 8)

        leftovers = list(tmp_path.glob(".shariah_corpus_*"))
        assert leftovers == []
        assert not store.path.exists()
