"""Chat completion providers behind one protocol.

The deterministic mock is the default so development and CI need no API key and
make no network call. The HTTP adapter is used only when a provider and key are
configured. Prompts and keys are never logged: failures record the exception
class name alone.
"""

from __future__ import annotations

import json
import logging
import time
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

from app.services import prompt_builder

if TYPE_CHECKING:
    from app.core.config import Settings

logger = logging.getLogger(__name__)

MOCK_MODEL_NAME = "mock-shariah-advisor-v1"
GEMINI_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models"
MAX_ATTEMPTS = 2


class LlmError(Exception):
    """The model could not produce a usable completion."""


@runtime_checkable
class ChatCompletionAdapter(Protocol):
    """Turns a system mandate plus a prompt into completion text."""

    @property
    def model_name(self) -> str:
        """Identifier persisted against generated messages."""
        ...

    def complete(self, system: str, prompt: str, timeout_seconds: int) -> str:
        """Return completion text, raising LlmError on failure."""
        ...


class MockShariahLlmAdapter:
    """Deterministic, grounded completion built from the supplied prompt.

    It never invents figures: each section is assembled from the retrieved
    chunks and numbers already present in the prompt, which keeps offline tests
    meaningful and makes the four-section contract verifiable.
    """

    def __init__(self, model_name: str = MOCK_MODEL_NAME, fail_sections: bool = False) -> None:
        """Optionally emit an unstructured answer to exercise the repair path."""
        self._model_name = model_name
        self._fail_sections = fail_sections
        self.calls: list[str] = []

    @property
    def model_name(self) -> str:
        """Identifier persisted against generated messages."""
        return self._model_name

    def complete(self, system: str, prompt: str, timeout_seconds: int) -> str:
        """Compose a four-section answer from the prompt's own content."""
        self.calls.append(prompt)

        if self._fail_sections and len(self.calls) == 1:
            return "Gold is generally permissible when settled immediately."

        chunk_ids = _extract_chunk_ids(prompt)
        citation = ", ".join(chunk_ids) if chunk_ids else "no retrieved chunk"
        question = _extract_user_query(prompt)

        return (
            f"{prompt_builder.SECTION_EXECUTIVE}\n"
            "Based only on the retrieved Shariah sources, gold held as a spot purchase "
            "with immediate settlement is the form discussed most favourably. This is "
            "educational information, not a ruling.\n\n"
            f"{prompt_builder.SECTION_PROFILE_FIT}\n"
            "The guidance is read against the profile figures supplied in this prompt, "
            "including the investable surplus and emergency reserve position. Where a "
            "liquidity priority is flagged, a liquid reserve comes before market "
            "exposure.\n\n"
            f"{prompt_builder.SECTION_MARKET}\n"
            "Benchmark prices and change windows quoted here are the stored values "
            "provided above, labelled indicative and historical. No forecast is given.\n\n"
            f"{prompt_builder.SECTION_SHARIAH}\n"
            f"The basis is drawn from the retrieved passages ({citation}), which are "
            "draft paraphrases pending scholarly review. For a ruling on a specific "
            "product, consult a qualified scholar.\n"
            f"Question considered: {question}"
        )


def _extract_chunk_ids(prompt: str) -> list[str]:
    """Pull chunk identifiers out of the retrieved-knowledge block."""
    ids: list[str] = []
    for line in prompt.splitlines():
        marker = "chunk_id="
        if line.strip().startswith("- ") and marker in line:
            remainder = line.split(marker, 1)[1]
            ids.append(remainder.split("|", 1)[0].strip())
    return ids


def _extract_user_query(prompt: str) -> str:
    """Pull the isolated user text back out, for echoing only."""
    if prompt_builder.USER_QUERY_OPEN not in prompt:
        return "not supplied"
    after = prompt.split(prompt_builder.USER_QUERY_OPEN, 1)[1]
    return after.split(prompt_builder.USER_QUERY_CLOSE, 1)[0].strip()


class GeminiHttpAdapter:
    """Calls Gemini over HTTP with a bounded timeout and one retry."""

    def __init__(self, api_key: str, model: str) -> None:
        """Store credentials; the key is never logged or echoed."""
        if not api_key:
            raise LlmError("LLM_API_KEY is required for the gemini provider")
        if not model:
            raise LlmError("LLM_MODEL is required for the gemini provider")
        self._api_key = api_key
        self._model = model

    @property
    def model_name(self) -> str:
        """Identifier persisted against generated messages."""
        return self._model

    def complete(self, system: str, prompt: str, timeout_seconds: int) -> str:
        """Request a completion, retrying once on a transport failure."""
        import httpx

        url = f"{GEMINI_ENDPOINT}/{self._model}:generateContent"
        payload = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.2},
        }

        last_error = "UnknownError"
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                with httpx.Client(timeout=timeout_seconds) as client:
                    response = client.post(url, params={"key": self._api_key}, json=payload)
                response.raise_for_status()
                return _parse_gemini_payload(response.text)
            except (httpx.HTTPError, ValueError, KeyError, json.JSONDecodeError) as exc:
                last_error = type(exc).__name__
                logger.warning(
                    "llm request failed",
                    extra={"provider": "gemini", "attempt": attempt, "error_type": last_error},
                )

        logger.error(
            "llm request exhausted retries",
            extra={"provider": "gemini", "attempts": MAX_ATTEMPTS, "error_type": last_error},
        )
        raise LlmError("gemini did not return a usable completion")


def _parse_gemini_payload(body: str) -> str:
    """Extract the first candidate's text from a Gemini response body."""
    if not body or not body.strip():
        raise ValueError("empty response body")
    payload: dict[str, Any] = json.loads(body)
    candidates = payload.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        raise ValueError("response contained no candidates")
    parts = candidates[0].get("content", {}).get("parts")
    if not isinstance(parts, list) or not parts:
        raise ValueError("candidate contained no parts")
    text = parts[0].get("text")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("candidate text was empty")
    return text


def build_llm_adapter(settings: Settings) -> ChatCompletionAdapter:
    """Return the configured adapter, defaulting to the offline mock."""
    if settings.LLM_PROVIDER == "gemini":
        key = settings.LLM_API_KEY.get_secret_value()
        if key:
            return GeminiHttpAdapter(api_key=key, model=settings.LLM_MODEL)
        logger.warning("gemini selected without a key; using the deterministic mock")

    return MockShariahLlmAdapter()


def complete_with_structure(
    adapter: ChatCompletionAdapter,
    system: str,
    prompt: str,
    timeout_seconds: int,
) -> tuple[str, bool, bool]:
    """Call the model and enforce the four-section contract.

    Returns the text, whether a repair attempt was needed, and whether the
    result is well formed. Raises LlmError only when the adapter itself fails.
    """
    started = time.monotonic()
    text = adapter.complete(system, prompt, timeout_seconds)
    repaired = False

    if not prompt_builder.is_well_formed(text):
        repaired = True
        remaining = max(1, timeout_seconds - int(time.monotonic() - started))
        text = adapter.complete(system, prompt_builder.build_repair_instruction(text), remaining)

    return text, repaired, prompt_builder.is_well_formed(text)
