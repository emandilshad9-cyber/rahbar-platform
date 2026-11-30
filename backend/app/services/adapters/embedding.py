"""Embedding providers behind a single protocol.

Ingest and query must always use the same model, so every adapter exposes its
`model_name` and `dimension`. The vector store records those values and refuses
to mix models (Whitepaper 5.3).

Embeddings are plain floats: they are similarity scores, not money, so the
Decimal rule does not apply here.
"""

from __future__ import annotations

import hashlib
import logging
import math
import re
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from app.core.config import Settings

logger = logging.getLogger(__name__)

DETERMINISTIC_MODEL_NAME = "deterministic-hashing-384-v1"
DETERMINISTIC_DIMENSION = 384

_TOKEN_PATTERN = re.compile(r"[a-z0-9]+")
_MIN_TOKEN_LENGTH = 3

# Spelling variants and domain synonyms folded to one canonical term. These are
# general vocabulary rules for this corpus, not per-query tuning: British and
# American spellings, transliteration variants of Arabic terms, and common
# wording for the same instrument.
_CANONICAL_TERMS = {
    "installment": "instalment",
    "installments": "instalment",
    "instalments": "instalment",
    "zakah": "zakat",
    "zakaat": "zakat",
    "jewelry": "jewellery",
    "jeweler": "jewellery",
    "jeweller": "jewellery",
    "jewellers": "jewellery",
    "ornament": "jewellery",
    "etf": "fund",
    "etfs": "fund",
    "funds": "fund",
    "qabz": "qabd",
    "hawl": "lunar",
    "riba": "interest",
    "ribawi": "ribawi",
    "monthly": "instalment",
    "deferred": "deferment",
    "deferral": "deferment",
    "spot": "immediate",
    "immediately": "immediate",
    "threshold": "nisab",
    "karat": "purity",
    "carat": "purity",
    "bar": "bullion",
    "bars": "bullion",
    "coin": "bullion",
    "coins": "bullion",
    "leveraged": "leverage",
    "margin": "leverage",
    "short": "shorting",
    "sell": "selling",
    "sold": "selling",
    "buy": "buying",
    "bought": "buying",
    "purchase": "buying",
    "purchased": "buying",
    "forecast": "forecasts",
    "predict": "forecasts",
    "prediction": "forecasts",
    "guarantee": "guaranteed",
    "fatwas": "fatwa",
    "ruling": "fatwa",
    "crypto": "cryptocurrency",
    "bitcoin": "cryptocurrency",
    "forex": "foreign",
}

# Suffix rules applied only when the stem stays long enough to stay meaningful.
_SUFFIX_RULES = (("ies", "y"), ("sses", "ss"), ("ches", "ch"), ("shes", "sh"), ("s", ""))
_STOPWORDS = frozenset(
    {
        "and",
        "are",
        "but",
        "can",
        "for",
        "from",
        "has",
        "have",
        "its",
        "not",
        "that",
        "the",
        "their",
        "there",
        "they",
        "this",
        "was",
        "were",
        "what",
        "when",
        "where",
        "which",
        "with",
        "you",
        "your",
    }
)


class EmbeddingError(Exception):
    """The configured embedding provider is unavailable."""


@runtime_checkable
class EmbeddingAdapter(Protocol):
    """Turns text into a fixed-length vector."""

    @property
    def model_name(self) -> str:
        """Identifier recorded alongside stored vectors."""
        ...

    @property
    def dimension(self) -> int:
        """Vector length produced by this adapter."""
        ...

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed corpus documents."""
        ...

    def embed_query(self, text: str) -> list[float]:
        """Embed a single search query."""
        ...


def _stem(token: str) -> str:
    """Strip a plural suffix when a meaningful stem remains."""
    for suffix, replacement in _SUFFIX_RULES:
        if token.endswith(suffix) and len(token) - len(suffix) + len(replacement) >= 4:
            return token[: -len(suffix)] + replacement
    return token


def canonicalize(token: str) -> str:
    """Fold a token to its canonical domain term.

    Applied before and after stemming so that both `instalments` and
    `installment` reach the same term.
    """
    direct = _CANONICAL_TERMS.get(token)
    if direct is not None:
        return direct
    stemmed = _stem(token)
    return _CANONICAL_TERMS.get(stemmed, stemmed)


def tokenize(text: str) -> list[str]:
    """Lowercase, split, drop short and common words, then canonicalize."""
    return [
        canonicalize(token)
        for token in _TOKEN_PATTERN.findall(text.lower())
        if len(token) >= _MIN_TOKEN_LENGTH and token not in _STOPWORDS
    ]


def _bucket(term: str, dimension: int) -> int:
    """Map a term to a vector slot with a stable, process-independent hash."""
    digest = hashlib.blake2b(term.encode("utf-8"), digest_size=8).digest()
    return int.from_bytes(digest, "big") % dimension


class DeterministicEmbeddingAdapter:
    """Offline lexical embedding used for development, CI and tests.

    Hashes unigrams and bigrams into a fixed number of buckets with sublinear
    term weighting, then L2-normalises, so cosine similarity reflects word and
    phrase overlap. It carries its own model name because it is a lexical
    approximation and must never be mistaken for the real sentence-transformer
    model in a stored collection.
    """

    def __init__(self, dimension: int = DETERMINISTIC_DIMENSION) -> None:
        """Fix the output dimension."""
        if dimension <= 0:
            raise ValueError("dimension must be positive")
        self._dimension = dimension

    @property
    def model_name(self) -> str:
        """Identifier recorded alongside stored vectors."""
        return DETERMINISTIC_MODEL_NAME

    @property
    def dimension(self) -> int:
        """Vector length produced by this adapter."""
        return self._dimension

    def _vectorize(self, text: str) -> list[float]:
        tokens = tokenize(text)
        if not tokens:
            return [0.0] * self._dimension

        counts: dict[str, int] = {}
        for token in tokens:
            counts[token] = counts.get(token, 0) + 1
        for first, second in zip(tokens[:-1], tokens[1:], strict=True):
            bigram = f"{first}_{second}"
            counts[bigram] = counts.get(bigram, 0) + 1

        vector = [0.0] * self._dimension
        for term, count in counts.items():
            weight = 1.0 + math.log(count)
            vector[_bucket(term, self._dimension)] += weight

        norm = math.sqrt(sum(value * value for value in vector))
        if norm == 0.0:
            return vector
        return [value / norm for value in vector]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed corpus documents."""
        return [self._vectorize(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        """Embed a single search query."""
        return self._vectorize(text)


class LocalSentenceTransformerAdapter:
    """Wraps a local sentence-transformers model.

    The heavy dependency is imported lazily so environments without the model
    installed can still run ingestion with the deterministic adapter.
    """

    def __init__(self, model_name: str) -> None:
        """Load the named model, raising EmbeddingError when unavailable."""
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise EmbeddingError(
                "sentence-transformers is not installed in this environment"
            ) from exc

        self._model_name = model_name
        self._model = SentenceTransformer(model_name)
        self._dimension = int(self._model.get_sentence_embedding_dimension())

    @property
    def model_name(self) -> str:
        """Identifier recorded alongside stored vectors."""
        return self._model_name

    @property
    def dimension(self) -> int:
        """Vector length produced by this adapter."""
        return self._dimension

    def _encode(self, texts: list[str]) -> list[list[float]]:
        vectors = self._model.encode(texts, normalize_embeddings=True)
        return [[float(value) for value in vector] for vector in vectors]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed corpus documents."""
        return self._encode(texts)

    def embed_query(self, text: str) -> list[float]:
        """Embed a single search query."""
        return self._encode([text])[0]


def build_embedding_adapter(
    settings: Settings, allow_deterministic_fallback: bool = True
) -> EmbeddingAdapter:
    """Return the configured adapter, falling back to the offline one.

    When `EMBEDDING_PROVIDER` is `local` the real model is preferred. If it is
    not installed the deterministic adapter is returned instead, under its own
    model name so the collection records what actually produced the vectors.
    """
    if settings.EMBEDDING_PROVIDER == "local":
        try:
            return LocalSentenceTransformerAdapter(settings.EMBEDDING_MODEL)
        except EmbeddingError:
            if not allow_deterministic_fallback:
                raise
            logger.warning(
                "falling back to the deterministic embedding adapter",
                extra={
                    "requested_model": settings.EMBEDDING_MODEL,
                    "fallback_model": DETERMINISTIC_MODEL_NAME,
                },
            )
            return DeterministicEmbeddingAdapter()

    if not allow_deterministic_fallback:
        raise EmbeddingError(
            f"no embedding provider available for EMBEDDING_PROVIDER={settings.EMBEDDING_PROVIDER}"
        )

    logger.warning(
        "using the deterministic embedding adapter",
        extra={"provider": settings.EMBEDDING_PROVIDER},
    )
    return DeterministicEmbeddingAdapter()


def cosine_similarity(left: list[float], right: list[float]) -> float:
    """Cosine similarity of two equal-length vectors, 0.0 when either is zero."""
    if len(left) != len(right):
        raise ValueError("vectors must have the same dimension")

    dot = sum(a * b for a, b in zip(left, right, strict=True))
    left_norm = math.sqrt(sum(a * a for a in left))
    right_norm = math.sqrt(sum(b * b for b in right))
    if left_norm == 0.0 or right_norm == 0.0:
        return 0.0
    return dot / (left_norm * right_norm)
