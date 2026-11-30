"""Ingest the curated Shariah gold corpus into the vector collection.

The corpus is a committed JSON file of paraphrased chunks with a SHA-256
manifest, so every machine and CI run ingests identical, auditable text without
network access. No copyrighted standard text is reproduced.

Two phases run in order. The pre-flight gate verifies the checksum and every
structural rule before the vector store is opened. The write phase embeds and
upserts by `chunk_id`, so re-running leaves the chunk count unchanged. Ingestion
refuses to write into a collection built with a different embedding model unless
`--reset` is given (Whitepaper 5.3).

Usage:
    python data-pipeline/ingest.py --dry-run
    python data-pipeline/ingest.py
    python data-pipeline/ingest.py --reset
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

logger = logging.getLogger("ingest_shariah_corpus")

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
DEFAULT_CORPUS = REPO_ROOT / "data-pipeline" / "shariah_gold_corpus.json"
DEFAULT_CHECKSUM = REPO_ROOT / "data-pipeline" / "shariah_gold_corpus.sha256"

REQUIRED_CHUNK_FIELDS = (
    "chunk_id",
    "text",
    "asset_class",
    "source_title",
    "standard_reference",
    "section",
    "publication_period",
    "jurisprudence_standard",
    "review_status",
)
ALLOWED_REVIEW_STATUS = frozenset({"DRAFT", "IN_REVIEW", "APPROVED", "REJECTED"})
MIN_CHUNKS = 25
MIN_TEXT_WORDS = 20
MAX_CHUNK_WORDS = 600
CHUNK_OVERLAP_WORDS = 100

EXIT_OK = 0
EXIT_CHECKSUM = 2
EXIT_VALIDATION = 3
EXIT_STORE = 4


class IngestError(Exception):
    """Base class for ingestion failures."""


class ChecksumError(IngestError):
    """The corpus does not match its recorded SHA-256 digest."""


class ValidationError(IngestError):
    """The corpus violates a structural rule."""


@dataclass(frozen=True)
class CorpusChunk:
    """One validated, possibly split corpus chunk."""

    chunk_id: str
    text: str
    chunk_index: int
    metadata: dict[str, Any]


@dataclass(frozen=True)
class IngestSummary:
    """Deterministic outcome of an ingestion attempt."""

    source_entries: int
    chunks: int
    inserted: int
    updated: int
    embedding_model: str
    dimension: int
    backend: str
    elapsed_ms: int
    dry_run: bool
    corpus_sha256: str | None = None


@dataclass(frozen=True)
class CollectionStatus:
    """Health of the stored collection, compared against the corpus on disk."""

    backend: str
    exists: bool
    chunk_count: int
    embedding_model: str | None
    dimension: int | None
    schema_version: int | None
    stored_corpus_sha256: str | None
    file_corpus_sha256: str
    corpus_matches: bool
    updated_at: str | None


def compute_digest(path: Path) -> str:
    """Return the SHA-256 hex digest of a file read in binary mode."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def read_expected_digest(path: Path) -> str:
    """Read the digest from a manifest, accepting bare hex or sha256sum format."""
    try:
        content = path.read_text(encoding="utf-8").strip()
    except OSError as exc:
        raise ChecksumError(f"cannot read checksum file: {type(exc).__name__}") from exc

    if not content:
        raise ChecksumError("checksum file is empty")

    token = content.split()[0].lower()
    if len(token) != 64 or any(char not in "0123456789abcdef" for char in token):
        raise ChecksumError("checksum file does not contain a SHA-256 digest")
    return token


def verify_checksum(corpus_path: Path, checksum_path: Path) -> str:
    """Raise ChecksumError unless the corpus matches its manifest."""
    expected = read_expected_digest(checksum_path)
    actual = compute_digest(corpus_path)
    if actual != expected:
        raise ChecksumError(
            f"checksum mismatch: manifest={expected[:12]}... actual={actual[:12]}..."
        )
    return actual


def split_text(
    text: str, max_words: int = MAX_CHUNK_WORDS, overlap: int = CHUNK_OVERLAP_WORDS
) -> list[str]:
    """Split text into word windows with overlap.

    The specification counts tokens with the embedding model's tokenizer. That
    tokenizer is unavailable offline, so words are used as a deterministic
    approximation; authored chunks sit far below the limit, making this a
    pass-through in practice.
    """
    if max_words <= 0:
        raise ValueError("max_words must be positive")
    if not 0 <= overlap < max_words:
        raise ValueError("overlap must be non-negative and smaller than max_words")

    words = text.split()
    if len(words) <= max_words:
        return [text.strip()]

    windows: list[str] = []
    start = 0
    step = max_words - overlap
    while start < len(words):
        windows.append(" ".join(words[start : start + max_words]))
        if start + max_words >= len(words):
            break
        start += step
    return windows


def _validate_entry(entry: object, position: int) -> None:
    """Check one raw corpus entry."""
    if not isinstance(entry, dict):
        raise ValidationError(f"chunk {position}: entry is not an object")

    for field in REQUIRED_CHUNK_FIELDS:
        if field not in entry:
            raise ValidationError(f"chunk {position}: missing field {field}")
        value = entry[field]
        if not isinstance(value, str) or not value.strip():
            raise ValidationError(f"chunk {position}: field {field} must be a non-empty string")

    if entry["review_status"] not in ALLOWED_REVIEW_STATUS:
        raise ValidationError(
            f"chunk {position}: review_status {entry['review_status']} is not recognised"
        )

    if entry.get("shariah_certified") is not False:
        raise ValidationError(
            f"chunk {position}: shariah_certified must be false until a scholar approves"
        )

    if len(entry["text"].split()) < MIN_TEXT_WORDS:
        raise ValidationError(f"chunk {position}: text is too short to be useful")


def load_corpus(corpus_path: Path) -> list[CorpusChunk]:
    """Parse and validate the corpus, then split into storable chunks."""
    if not corpus_path.is_file():
        raise ValidationError(f"corpus not found at {corpus_path}")

    try:
        payload = json.loads(corpus_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValidationError(f"corpus is not valid JSON: {type(exc).__name__}") from exc

    if not isinstance(payload, dict):
        raise ValidationError("corpus root must be a JSON object")

    entries = payload.get("chunks")
    if not isinstance(entries, list) or not entries:
        raise ValidationError("corpus must contain a non-empty 'chunks' array")
    if len(entries) < MIN_CHUNKS:
        raise ValidationError(f"corpus must hold at least {MIN_CHUNKS} chunks")

    seen: set[str] = set()
    chunks: list[CorpusChunk] = []

    for position, entry in enumerate(entries):
        _validate_entry(entry, position)

        chunk_id = entry["chunk_id"].strip()
        if chunk_id in seen:
            raise ValidationError(f"duplicate chunk_id {chunk_id}")
        seen.add(chunk_id)

        windows = split_text(entry["text"])
        for index, window in enumerate(windows):
            suffix = "" if len(windows) == 1 else f"#{index}"
            chunks.append(
                CorpusChunk(
                    chunk_id=f"{chunk_id}{suffix}",
                    text=window,
                    chunk_index=index,
                    metadata={
                        "asset_class": entry["asset_class"],
                        "source_title": entry["source_title"],
                        "standard_reference": entry["standard_reference"],
                        "section": entry["section"],
                        "chunk_index": index,
                        "publication_period": entry["publication_period"],
                        "jurisprudence_standard": entry["jurisprudence_standard"],
                        "review_status": entry["review_status"],
                        "shariah_certified": False,
                        "topic": entry.get("topic", ""),
                        "source_chunk_id": chunk_id,
                    },
                )
            )

    logger.info(
        "validated corpus",
        extra={"source_entries": len(entries), "chunks": len(chunks)},
    )
    return chunks


def _import_backend() -> tuple[object, object, object]:
    """Import backend modules lazily so validation needs no app package."""
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))

    from app.core.config import get_settings
    from app.repositories import shariah_vector_repository as vector_repo
    from app.services.adapters.embedding import build_embedding_adapter

    return get_settings, vector_repo, build_embedding_adapter


def inspect_collection(corpus_path: Path = DEFAULT_CORPUS) -> CollectionStatus:
    """Report collection health without mutating anything.

    Compares the digest recorded at ingestion time with the corpus file on disk
    so drift between the two is visible.
    """
    get_settings, vector_repo, _ = _import_backend()
    settings = get_settings()
    store = vector_repo.build_vector_store(settings.CHROMA_PERSIST_DIR)
    info = store.describe()
    file_digest = compute_digest(corpus_path) if corpus_path.is_file() else ""

    status = CollectionStatus(
        backend=store.backend,
        exists=info is not None,
        chunk_count=info.chunk_count if info else 0,
        embedding_model=info.embedding_model if info else None,
        dimension=info.dimension if info else None,
        schema_version=info.schema_version if info else None,
        stored_corpus_sha256=info.corpus_sha256 if info else None,
        file_corpus_sha256=file_digest,
        corpus_matches=bool(info and info.corpus_sha256 == file_digest),
        updated_at=info.updated_at if info else None,
    )

    logger.info(
        "collection status",
        extra={
            "backend": status.backend,
            "exists": status.exists,
            "chunk_count": status.chunk_count,
            "embedding_model": status.embedding_model,
            "dimension": status.dimension,
            "schema_version": status.schema_version,
            "corpus_matches": status.corpus_matches,
            "updated_at": status.updated_at,
        },
    )
    return status


def run_ingest(
    corpus_path: Path = DEFAULT_CORPUS,
    checksum_path: Path = DEFAULT_CHECKSUM,
    skip_checksum: bool = False,
    dry_run: bool = False,
    reset: bool = False,
) -> IngestSummary:
    """Validate the corpus and, unless dry running, embed and upsert it.

    Safe to call in-process from admin scripts or later steps; no subprocess is
    required.
    """
    started = time.monotonic()

    corpus_digest: str | None = None
    if skip_checksum:
        logger.warning("checksum verification skipped by operator request")
        if corpus_path.is_file():
            corpus_digest = compute_digest(corpus_path)
    else:
        corpus_digest = verify_checksum(corpus_path, checksum_path)
        logger.info("checksum verified", extra={"sha256": corpus_digest})

    chunks = load_corpus(corpus_path)
    source_entries = len({chunk.metadata["source_chunk_id"] for chunk in chunks})

    get_settings, vector_repo, build_embedding_adapter = _import_backend()
    settings = get_settings()
    adapter = build_embedding_adapter(settings)

    if dry_run:
        summary = IngestSummary(
            source_entries=source_entries,
            chunks=len(chunks),
            inserted=0,
            updated=0,
            embedding_model=adapter.model_name,
            dimension=adapter.dimension,
            backend="none",
            elapsed_ms=int((time.monotonic() - started) * 1000),
            dry_run=True,
            corpus_sha256=corpus_digest,
        )
        logger.info("dry run complete, vector store untouched", extra=_fields(summary))
        return summary

    store = vector_repo.build_vector_store(settings.CHROMA_PERSIST_DIR)
    vector_repo.ensure_model_matches(store, adapter.model_name, adapter.dimension, reset)

    if reset:
        store.reset()

    embeddings = adapter.embed_documents([chunk.text for chunk in chunks])
    records = [
        vector_repo.VectorRecord(
            chunk_id=chunk.chunk_id,
            document=chunk.text,
            embedding=embedding,
            metadata=chunk.metadata,
        )
        for chunk, embedding in zip(chunks, embeddings, strict=True)
    ]

    result = store.upsert(records, adapter.model_name, adapter.dimension, corpus_digest)

    summary = IngestSummary(
        source_entries=source_entries,
        chunks=len(chunks),
        inserted=result.inserted,
        updated=result.updated,
        embedding_model=adapter.model_name,
        dimension=adapter.dimension,
        backend=store.backend,
        elapsed_ms=int((time.monotonic() - started) * 1000),
        dry_run=False,
        corpus_sha256=corpus_digest,
    )
    logger.info("ingestion complete", extra=_fields(summary))
    return summary


# Backwards-compatible alias for the programmatic entry point.
run = run_ingest


def _fields(summary: IngestSummary) -> dict[str, object]:
    """Flatten a summary for structured log output."""
    return {
        "source_entries": summary.source_entries,
        "chunks": summary.chunks,
        "inserted": summary.inserted,
        "updated": summary.updated,
        "embedding_model": summary.embedding_model,
        "dimension": summary.dimension,
        "backend": summary.backend,
        "elapsed_ms": summary.elapsed_ms,
        "dry_run": summary.dry_run,
        "corpus_sha256": summary.corpus_sha256,
    }


def build_parser() -> argparse.ArgumentParser:
    """Build the command line interface."""
    parser = argparse.ArgumentParser(
        prog="ingest",
        description="Ingest the curated Shariah gold corpus into the vector collection.",
    )
    parser.add_argument("--corpus-path", type=Path, default=DEFAULT_CORPUS)
    parser.add_argument("--checksum-path", type=Path, default=DEFAULT_CHECKSUM)
    parser.add_argument(
        "--skip-checksum",
        action="store_true",
        help="ingest without verifying the SHA-256 manifest",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="validate and embed-plan only, leaving the vector store untouched",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="rebuild the collection, required when the embedding model changes",
    )
    parser.add_argument(
        "--verify-only",
        "--status",
        dest="verify_only",
        action="store_true",
        help="report collection health and corpus drift, then exit without writing",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Entry point returning a process exit code."""
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    try:
        if args.verify_only:
            inspect_collection(args.corpus_path)
            return EXIT_OK

        run_ingest(
            corpus_path=args.corpus_path,
            checksum_path=args.checksum_path,
            skip_checksum=args.skip_checksum,
            dry_run=args.dry_run,
            reset=args.reset,
        )
    except ChecksumError:
        logger.exception("checksum verification failed")
        return EXIT_CHECKSUM
    except ValidationError:
        logger.exception("corpus validation failed")
        return EXIT_VALIDATION
    except Exception:
        logger.exception("ingestion failed")
        return EXIT_STORE

    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
