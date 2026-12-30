"""Data access for the Shariah corpus vector collection.

Two backends implement the same protocol. ChromaDB is used when the package is
installed, matching ADR-002 and Whitepaper 5.3. Otherwise a JSON-file store
keeps the collection on disk so ingestion, retrieval and the whole test suite
run offline without heavy dependencies.

Both backends persist the embedding model name and dimension with the
collection and expose them, so callers can refuse to mix models.
"""

from __future__ import annotations

import json
import logging
import os
import tempfile
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from app.services.adapters.embedding import cosine_similarity

logger = logging.getLogger(__name__)

COLLECTION_NAME = "shariah_corpus"
JSON_STORE_FILENAME = "shariah_corpus.json"
STORE_SCHEMA_VERSION = 1

DEFAULT_CHROMA_METADATA = {"hnsw:space": "cosine"}


class VectorStoreError(Exception):
    """The vector collection cannot be used as requested."""


class EmbeddingModelMismatchError(VectorStoreError):
    """The collection was built with a different embedding model."""


@dataclass(frozen=True)
class CollectionInfo:
    """Provenance of a stored collection."""

    embedding_model: str
    dimension: int
    chunk_count: int
    updated_at: str | None
    corpus_sha256: str | None = None
    schema_version: int | None = None


@dataclass(frozen=True)
class VectorRecord:
    """One chunk ready to be stored."""

    chunk_id: str
    document: str
    embedding: list[float]
    metadata: dict[str, Any]


@dataclass(frozen=True)
class UpsertResult:
    """Outcome of an upsert, counted by prior presence."""

    inserted: int
    updated: int


@dataclass(frozen=True)
class RetrievedChunk:
    """A retrieval hit with its similarity score."""

    chunk_id: str
    document: str
    metadata: dict[str, Any]
    similarity: float


@runtime_checkable
class ShariahVectorStore(Protocol):
    """Persistence and similarity search for corpus chunks."""

    @property
    def backend(self) -> str:
        """Short identifier of the storage backend."""
        ...

    def describe(self) -> CollectionInfo | None:
        """Return collection provenance, or None when nothing is stored."""
        ...

    def upsert(
        self,
        records: list[VectorRecord],
        model: str,
        dimension: int,
        corpus_sha256: str | None = None,
    ) -> UpsertResult:
        """Insert or replace records by chunk id."""
        ...

    def query(
        self,
        embedding: list[float],
        top_k: int,
        min_similarity: float,
        asset_class: str | None = None,
        metadata_filter: dict[str, str] | None = None,
    ) -> list[RetrievedChunk]:
        """Return the closest chunks above a similarity threshold."""
        ...

    def count(self) -> int:
        """Number of stored chunks."""
        ...

    def reset(self) -> None:
        """Delete the whole collection."""
        ...

    def deactivate_by_document_id(self, document_id: uuid.UUID) -> int:
        """Soft-deactivate chunks by setting is_active=False. Returns count."""
        ...

    def reactivate_by_document_id(self, document_id: uuid.UUID) -> int:
        """Reactivate chunks by setting is_active=True. Returns count."""
        ...

    def delete_by_document_id(self, document_id: uuid.UUID) -> int:
        """Hard-delete chunks by document_id. Returns count deleted."""
        ...


def build_metadata_filter(
    asset_class: str | None, metadata_filter: dict[str, str] | None
) -> dict[str, str]:
    """Merge the asset-class shortcut into one equality filter."""
    merged: dict[str, str] = dict(metadata_filter or {})
    if asset_class is not None:
        merged["asset_class"] = asset_class
    return merged


def metadata_matches(metadata: dict[str, Any], criteria: dict[str, str]) -> bool:
    """True when every criterion equals the stored metadata value."""
    return all(metadata.get(key) == value for key, value in criteria.items())


def ensure_model_matches(
    store: ShariahVectorStore, model: str, dimension: int, allow_reset: bool
) -> None:
    """Refuse to write into a collection built with a different model.

    Whitepaper 5.3 requires ingestion to stop rather than silently mix vectors
    from different models. Passing allow_reset clears the collection instead.
    """
    info = store.describe()
    if info is None or info.chunk_count == 0:
        return

    if info.embedding_model == model and info.dimension == dimension:
        return

    if allow_reset:
        logger.warning(
            "resetting collection built with a different embedding model",
            extra={
                "stored_model": info.embedding_model,
                "stored_dimension": info.dimension,
                "requested_model": model,
                "requested_dimension": dimension,
            },
        )
        store.reset()
        return

    raise EmbeddingModelMismatchError(
        f"collection was built with model {info.embedding_model} "
        f"(dimension {info.dimension}) but {model} (dimension {dimension}) was "
        f"requested; re-run with --reset to rebuild it"
    )


class JsonFileVectorStore:
    """Persistent collection backed by a single JSON file."""

    def __init__(self, persist_dir: Path | str) -> None:
        """Place the collection file inside the given directory."""
        self._path = Path(persist_dir) / JSON_STORE_FILENAME

    @property
    def backend(self) -> str:
        return "json-file"

    @property
    def path(self) -> Path:
        return self._path

    def _load(self) -> dict[str, Any]:
        if not self._path.is_file():
            return {
                "schema_version": STORE_SCHEMA_VERSION,
                "collection": COLLECTION_NAME,
                "embedding_model": None,
                "dimension": None,
                "updated_at": None,
                "records": {},
            }
        try:
            payload = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise VectorStoreError(
                f"cannot read the vector collection: {type(exc).__name__}"
            ) from exc
        if not isinstance(payload, dict) or "records" not in payload:
            raise VectorStoreError("vector collection file is malformed")
        return payload

    def _save(self, payload: dict[str, Any]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        handle = tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=self._path.parent,
            prefix=".shariah_corpus_",
            suffix=".tmp",
            delete=False,
        )
        try:
            with handle as stream:
                json.dump(payload, stream, ensure_ascii=False, indent=2, sort_keys=True)
                stream.write("\n")
            os.replace(handle.name, self._path)
        except BaseException:
            Path(handle.name).unlink(missing_ok=True)
            raise

    def describe(self) -> CollectionInfo | None:
        if not self._path.is_file():
            return None
        payload = self._load()
        model = payload.get("embedding_model")
        if model is None:
            return None
        return CollectionInfo(
            embedding_model=str(model),
            dimension=int(payload.get("dimension") or 0),
            chunk_count=len(payload.get("records") or {}),
            updated_at=payload.get("updated_at"),
            corpus_sha256=payload.get("corpus_sha256"),
            schema_version=payload.get("schema_version"),
        )

    def upsert(
        self,
        records: list[VectorRecord],
        model: str,
        dimension: int,
        corpus_sha256: str | None = None,
    ) -> UpsertResult:
        payload = self._load()
        stored: dict[str, Any] = dict(payload.get("records") or {})

        inserted = 0
        updated = 0
        for record in records:
            if len(record.embedding) != dimension:
                raise VectorStoreError(
                    f"chunk {record.chunk_id} has dimension {len(record.embedding)},"
                    f" expected {dimension}"
                )
            if record.chunk_id in stored:
                updated += 1
            else:
                inserted += 1
            stored[record.chunk_id] = {
                "document": record.document,
                "embedding": record.embedding,
                "metadata": record.metadata,
            }

        payload.update(
            {
                "schema_version": STORE_SCHEMA_VERSION,
                "collection": COLLECTION_NAME,
                "embedding_model": model,
                "dimension": dimension,
                "corpus_sha256": corpus_sha256 or payload.get("corpus_sha256"),
                "updated_at": datetime.now(tz=UTC).isoformat(),
                "records": stored,
            }
        )
        self._save(payload)
        return UpsertResult(inserted=inserted, updated=updated)

    def query(
        self,
        embedding: list[float],
        top_k: int,
        min_similarity: float,
        asset_class: str | None = None,
        metadata_filter: dict[str, str] | None = None,
    ) -> list[RetrievedChunk]:
        if top_k <= 0:
            raise ValueError("top_k must be positive")
        if not self._path.is_file():
            return []

        criteria = build_metadata_filter(asset_class, metadata_filter)
        payload = self._load()
        hits: list[RetrievedChunk] = []
        for chunk_id, record in (payload.get("records") or {}).items():
            metadata = record.get("metadata") or {}
            if metadata.get("is_active") is False:
                continue
            if not metadata_matches(metadata, criteria):
                continue
            similarity = cosine_similarity(embedding, record["embedding"])
            if similarity < min_similarity:
                continue
            hits.append(
                RetrievedChunk(
                    chunk_id=chunk_id,
                    document=record.get("document", ""),
                    metadata=metadata,
                    similarity=similarity,
                )
            )

        hits.sort(key=lambda hit: (-hit.similarity, hit.chunk_id))
        return hits[:top_k]

    def count(self) -> int:
        if not self._path.is_file():
            return 0
        return len(self._load().get("records") or {})

    def reset(self) -> None:
        self._path.unlink(missing_ok=True)

    def deactivate_by_document_id(self, document_id: uuid.UUID) -> int:
        if not self._path.is_file():
            return 0

        payload = self._load()
        records = payload.get("records") or {}
        doc_id_str = str(document_id)
        count = 0

        for _chunk_id, record in records.items():
            metadata = record.get("metadata") or {}
            if metadata.get("document_id") == doc_id_str:
                metadata["is_active"] = False
                record["metadata"] = metadata
                count += 1

        if count > 0:
            payload["updated_at"] = datetime.now(tz=UTC).isoformat()
            self._save(payload)

        return count

    def reactivate_by_document_id(self, document_id: uuid.UUID) -> int:
        if not self._path.is_file():
            return 0

        payload = self._load()
        records = payload.get("records") or {}
        doc_id_str = str(document_id)
        count = 0

        for _chunk_id, record in records.items():
            metadata = record.get("metadata") or {}
            if metadata.get("document_id") == doc_id_str:
                metadata["is_active"] = True
                record["metadata"] = metadata
                count += 1

        if count > 0:
            payload["updated_at"] = datetime.now(tz=UTC).isoformat()
            self._save(payload)

        return count

    def delete_by_document_id(self, document_id: uuid.UUID) -> int:
        if not self._path.is_file():
            return 0

        payload = self._load()
        records = payload.get("records") or {}
        doc_id_str = str(document_id)

        to_delete = [
            chunk_id
            for chunk_id, record in records.items()
            if (record.get("metadata") or {}).get("document_id") == doc_id_str
        ]

        for chunk_id in to_delete:
            del records[chunk_id]

        if to_delete:
            payload["updated_at"] = datetime.now(tz=UTC).isoformat()
            self._save(payload)

        return len(to_delete)


class ChromaVectorStore:
    """Collection stored in a persistent ChromaDB client."""

    def __init__(self, persist_dir: Path | str) -> None:
        try:
            import chromadb
        except ImportError as exc:
            raise VectorStoreError("chromadb is not installed in this environment") from exc

        self._client = chromadb.PersistentClient(path=str(persist_dir))
        self._collection = self._client.get_or_create_collection(
            name=COLLECTION_NAME, metadata=dict(DEFAULT_CHROMA_METADATA)
        )

    @property
    def backend(self) -> str:
        return "chromadb"

    def describe(self) -> CollectionInfo | None:
        metadata = self._collection.metadata or {}
        model = metadata.get("embedding_model")
        if model is None:
            return None
        return CollectionInfo(
            embedding_model=str(model),
            dimension=int(metadata.get("dimension") or 0),
            chunk_count=self._collection.count(),
            updated_at=metadata.get("updated_at"),
            corpus_sha256=metadata.get("corpus_sha256"),
            schema_version=metadata.get("schema_version"),
        )

    def upsert(
        self,
        records: list[VectorRecord],
        model: str,
        dimension: int,
        corpus_sha256: str | None = None,
    ) -> UpsertResult:
        if not records:
            return UpsertResult(inserted=0, updated=0)

        existing = set(self._collection.get(ids=[r.chunk_id for r in records])["ids"])
        self._collection.upsert(
            ids=[record.chunk_id for record in records],
            documents=[record.document for record in records],
            embeddings=[record.embedding for record in records],
            metadatas=[record.metadata for record in records],
        )

        existing_metadata = self._collection.metadata or {}
        merged = dict(existing_metadata)

        merged.update(
            {
                "embedding_model": model,
                "dimension": dimension,
                "schema_version": STORE_SCHEMA_VERSION,
                "updated_at": datetime.now(tz=UTC).isoformat(),
            }
        )
        if corpus_sha256 is not None:
            merged["corpus_sha256"] = corpus_sha256

        merged.pop("hnsw:space", None)
        self._collection.modify(metadata=merged)

        updated = sum(1 for record in records if record.chunk_id in existing)
        return UpsertResult(inserted=len(records) - updated, updated=updated)

    def query(
        self,
        embedding: list[float],
        top_k: int,
        min_similarity: float,
        asset_class: str | None = None,
        metadata_filter: dict[str, str] | None = None,
    ) -> list[RetrievedChunk]:
        if top_k <= 0:
            raise ValueError("top_k must be positive")

        criteria = build_metadata_filter(asset_class, metadata_filter)

        if not criteria:
            where = None
        elif len(criteria) == 1:
            where = dict(criteria)
        else:
            clauses = [{key: value} for key, value in sorted(criteria.items())]
            where = {"$and": clauses}

        collection_count = self._collection.count()
        if collection_count == 0:
            return []

        fetch_limit = min(collection_count, max(top_k * 3, 50))

        result = self._collection.query(
            query_embeddings=[embedding],
            n_results=fetch_limit,
            where=where,
            include=["documents", "metadatas", "distances"],
        )

        if not result["ids"] or not result["ids"][0]:
            return []

        hits: list[RetrievedChunk] = []
        for chunk_id, document, metadata, distance in zip(
            result["ids"][0],
            result["documents"][0],
            result["metadatas"][0],
            result["distances"][0],
            strict=True,
        ):
            is_active = (metadata or {}).get("is_active")
            if is_active is False:
                continue
            similarity = 1.0 - float(distance)
            if similarity < min_similarity:
                continue
            hits.append(
                RetrievedChunk(
                    chunk_id=chunk_id,
                    document=document,
                    metadata=metadata or {},
                    similarity=similarity,
                )
            )
            if len(hits) >= top_k:
                break

        return hits

    def count(self) -> int:
        return self._collection.count()

    def reset(self) -> None:
        self._client.delete_collection(name=COLLECTION_NAME)
        self._collection = self._client.get_or_create_collection(
            name=COLLECTION_NAME, metadata=dict(DEFAULT_CHROMA_METADATA)
        )

    def deactivate_by_document_id(self, document_id: uuid.UUID) -> int:
        doc_id_str = str(document_id)
        result = self._collection.get(
            where={"document_id": doc_id_str},
            include=["metadatas"],
        )

        if not result["ids"]:
            return 0

        updated_metadatas = []
        for metadata in result["metadatas"]:
            updated = dict(metadata or {})
            updated["is_active"] = False
            updated_metadatas.append(updated)

        self._collection.update(
            ids=result["ids"],
            metadatas=updated_metadatas,
        )

        return len(result["ids"])

    def reactivate_by_document_id(self, document_id: uuid.UUID) -> int:
        doc_id_str = str(document_id)
        result = self._collection.get(
            where={"document_id": doc_id_str},
            include=["metadatas"],
        )

        if not result["ids"]:
            return 0

        updated_metadatas = []
        for metadata in result["metadatas"]:
            updated = dict(metadata or {})
            updated["is_active"] = True
            updated_metadatas.append(updated)

        self._collection.update(
            ids=result["ids"],
            metadatas=updated_metadatas,
        )

        return len(result["ids"])

    def delete_by_document_id(self, document_id: uuid.UUID) -> int:
        doc_id_str = str(document_id)
        result = self._collection.get(
            where={"document_id": doc_id_str},
            include=[],
        )

        if not result["ids"]:
            return 0

        self._collection.delete(ids=result["ids"])
        return len(result["ids"])


def build_vector_store(persist_dir: Path | str, prefer_chroma: bool = True) -> ShariahVectorStore:
    """Return the ChromaDB store when available, else the JSON-file store."""
    if prefer_chroma:
        try:
            return ChromaVectorStore(persist_dir)
        except VectorStoreError:
            logger.info(
                "chromadb unavailable, using the json-file vector store",
                extra={"collection": COLLECTION_NAME},
            )
    return JsonFileVectorStore(persist_dir)
