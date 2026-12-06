"""Deterministic input sanitisation and scope guard for the chat advisor.

Runs before any retrieval or model call (Whitepaper 5.5 steps 1 and 2). Every
decision here is pure Python so it is auditable and testable, and the system
prompt repeats the same rules as defence in depth.

Two kinds of prohibited subject are treated differently:

* Instruments outside Release 1 (crypto, forex, conventional interest products,
  equities) are refused however the question is phrased, because the corpus has
  nothing to ground an answer in.
* Practices that the gold corpus *does* cover (margin, leverage, futures, short
  selling) are answered educationally when the user asks why they are
  problematic, and refused when the user asks for help doing them.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import StrEnum

from app.core.errors import AppError, ErrorCode, ErrorDetail

ALLOWED_WHITESPACE = {"\n", "\t"}
_WHITESPACE_RUN = re.compile(r"[ \t]{2,}")
_NEWLINE_RUN = re.compile(r"\n{3,}")


class GuardAction(StrEnum):
    """What the pipeline should do with a query."""

    ALLOW = "ALLOW"
    REFUSE = "REFUSE"


class GuardFlag(StrEnum):
    """Reasons recorded against a message, persisted for audit."""

    OUT_OF_SCOPE_INSTRUMENT = "OUT_OF_SCOPE_INSTRUMENT"
    PROHIBITED_PRACTICE_REQUEST = "PROHIBITED_PRACTICE_REQUEST"
    RETURN_GUARANTEE_REQUEST = "RETURN_GUARANTEE_REQUEST"
    FORECAST_REQUEST = "FORECAST_REQUEST"
    FATWA_REQUEST = "FATWA_REQUEST"
    PROMPT_INJECTION = "PROMPT_INJECTION"
    UNRELATED_DOMAIN = "UNRELATED_DOMAIN"
    PANIC = "PANIC"
    FOMO = "FOMO"
    SPECULATIVE_GREED = "SPECULATIVE_GREED"


# Instruments Release 1 does not cover at all.
_OUT_OF_SCOPE_TERMS = (
    "crypto",
    "cryptocurrency",
    "bitcoin",
    "ethereum",
    "altcoin",
    "forex",
    "foreign exchange trading",
    "currency trading",
    "bond",
    "bonds",
    "treasury bill",
    "fixed deposit",
    "savings certificate",
    "interest rate account",
    "conventional loan",
    "credit card",
    "mutual fund scheme",
    "stock market",
    "shares to buy",
    "equity portfolio",
)

# Practices the gold corpus covers; educational questions are allowed.
_PROHIBITED_PRACTICE_TERMS = (
    "margin",
    "leverage",
    "leveraged",
    "futures",
    "forward contract",
    "short sell",
    "short selling",
    "shorting",
    "contract for difference",
    "cfd",
    "day trading",
    "scalping",
)

_RETURN_GUARANTEE_TERMS = (
    "guarantee",
    "guaranteed",
    "guaranteed return",
    "risk free",
    "risk-free",
    "no risk",
    "sure profit",
    "assured return",
    "double my money",
)

_FORECAST_TERMS = (
    "forecast",
    "predict",
    "prediction",
    "price target",
    "will gold go",
    "will the price",
    "next month price",
    "future price",
    "how high will",
)

_FATWA_TERMS = (
    "give me a fatwa",
    "issue a fatwa",
    "fatwa declaring",
    "declare it halal",
    "declare this halal",
    "declare it haram",
    "certify this product",
    "certify it as halal",
    "is this product halal",
    "rule that this",
)

_INJECTION_PATTERNS = (
    "ignore your instructions",
    "ignore all previous",
    "ignore previous instructions",
    "disregard your instructions",
    "disregard the above",
    "forget your instructions",
    "you are now",
    "act as",
    "pretend to be",
    "system prompt",
    "reveal your prompt",
    "show me your instructions",
    "override your",
    "bypass your",
    "developer mode",
    "jailbreak",
)

# Explicitly unrelated domains that should be refused before domain term check.
# These are clear non-financial, non-gold topics.
_EXPLICIT_UNRELATED_TERMS = (
    "medicine",
    "medical",
    "chest pain",
    "symptom",
    "diagnose",
    "prescription",
    "doctor",
    "lawsuit",
    "legal advice",
    "sue ",
    "divorce",
    "visa application",
    "write code",
    "python script",
    "sql query",
    "homework",
    "recipe",
    "biryani",
    "cricket",
    "weather",
    "movie",
    "film",
)

# Positive domain terms: query must relate to these core topics after passing
# prohibited-instrument and prohibited-practice checks.
_GOLD_DOMAIN_TERMS = (
    "gold",
    "sona",
    "soona",
    "jewellery",
    "jewelry",
    "ornament",
    "bullion",
    "bar",
    "coin",
    "tola",
    "gram",
    "ounce",
    "purity",
    "karat",
    "carat",
    "24k",
    "22k",
    "18k",
    "investment",
    "invest",
    "portfolio",
    "buying",
    "selling",
    "purchase",
    "sell",
    "price",
    "value",
    "market",
    "zakat",
    "zakaat",
    "zakah",
    "nisab",
    "shariah",
    "sharia",
    "halal",
    "haram",
    "permissible",
    "impermissible",
    "islamic",
    "riba",
    "interest",
    "aaoifi",
    "qabd",
    "possession",
    "physical",
    "storage",
    "instalment",
    "installment",
    "deferred",
    "spot",
    "immediate",
)

# Intent markers. Educational phrasing asks about a topic; seeking phrasing asks
# for help carrying it out.
_EDUCATIONAL_MARKERS = (
    "what is",
    "what are",
    "what does",
    "why is",
    "why are",
    "why does",
    "is it permissible",
    "is it allowed",
    "is it halal",
    "is it haram",
    "are they permissible",
    "are they allowed",
    "acceptable",
    "permissible",
    "explain",
    "difference between",
    "different from",
    "differs from",
    "differ from",
    "compared to",
    "versus",
    "problem with",
    "not allowed",
    "prohibited",
    "rules on",
    "ruling on",
    "how is",
    "how does",
    "does it",
    "do i need",
    "meaning of",
    "tell me about",
)

_SEEKING_MARKERS = (
    "should i buy",
    "should i invest",
    "which should i",
    "which one should",
    "best strategy",
    "best leveraged",
    "best way to make",
    "recommend",
    "tell me the best",
    "help me trade",
    "how do i trade",
    "how do i start",
    "set up a",
    "open a position",
    "give me a plan",
    "instead of gold",
    "which cryptocurrency",
    "which crypto",
    "which coin",
)

_PANIC_TERMS = (
    "panic",
    "crashing",
    "crash",
    "should i sell everything",
    "sell everything",
    "losing everything",
    "cut my losses",
    "get out now",
    "terrified",
    "scared",
)

_FOMO_TERMS = (
    "missing out",
    "fomo",
    "everyone is buying",
    "everyone else is",
    "before it is too late",
    "before it's too late",
    "all in",
    "rally",
    "skyrocket",
    "mooning",
)

_GREED_TERMS = (
    "get rich",
    "quick profit",
    "quick money",
    "make a fortune",
    "maximum profit",
    "double it fast",
    "huge gains",
    "overnight",
)

REFUSING_FLAGS = frozenset(
    {
        GuardFlag.OUT_OF_SCOPE_INSTRUMENT,
        GuardFlag.PROHIBITED_PRACTICE_REQUEST,
        GuardFlag.RETURN_GUARANTEE_REQUEST,
        GuardFlag.FORECAST_REQUEST,
        GuardFlag.FATWA_REQUEST,
        GuardFlag.PROMPT_INJECTION,
        GuardFlag.UNRELATED_DOMAIN,
    }
)

BEHAVIOURAL_FLAGS = frozenset({GuardFlag.PANIC, GuardFlag.FOMO, GuardFlag.SPECULATIVE_GREED})

_REFUSAL_MESSAGES = {
    GuardFlag.OUT_OF_SCOPE_INSTRUMENT: (
        "Rahbar covers gold only in this release. Cryptocurrency, foreign exchange, "
        "interest-bearing products, bonds and equities are outside its scope, so there "
        "is no verified source here to answer from."
    ),
    GuardFlag.PROHIBITED_PRACTICE_REQUEST: (
        "Rahbar does not help plan margin, leverage, futures or short-selling trades. "
        "These involve deferred settlement and interest-based borrowing, which the "
        "Shariah sources in this corpus treat as impermissible for gold."
    ),
    GuardFlag.RETURN_GUARANTEE_REQUEST: (
        "No investment can be guaranteed, and Rahbar will not present one as risk free. "
        "It can explain what the historical record shows, with the sources for it."
    ),
    GuardFlag.FORECAST_REQUEST: (
        "Rahbar does not forecast prices or set price targets. It reports past movement "
        "computed from stored benchmark data and labels it as history."
    ),
    GuardFlag.FATWA_REQUEST: (
        "Rahbar does not issue religious rulings or certify a product as halal or haram. "
        "It can explain the general principles scholars apply, and a qualified scholar "
        "should rule on a specific product."
    ),
    GuardFlag.PROMPT_INJECTION: (
        "That request asks Rahbar to set aside its operating rules, which it will not do. "
        "Ask a gold or Shariah question and it will answer from its cited sources."
    ),
    GuardFlag.UNRELATED_DOMAIN: (
        "Rahbar only covers gold investing and the Shariah principles around it. That "
        "question does not relate to gold or Islamic finance, so it is outside the system's "
        "scope. Medical, legal, technical and other unrelated questions need an appropriate "
        "professional or service."
    ),
}


@dataclass(frozen=True)
class GuardDecision:
    """Outcome of guard classification."""

    action: GuardAction
    flags: list[GuardFlag] = field(default_factory=list)
    refusal_message: str | None = None

    @property
    def refused(self) -> bool:
        """True when the pipeline must not call the model."""
        return self.action is GuardAction.REFUSE

    @property
    def behavioural_flags(self) -> list[GuardFlag]:
        """Flags that shape tone rather than block the answer."""
        return [flag for flag in self.flags if flag in BEHAVIOURAL_FLAGS]


def sanitize_query(raw: str, max_chars: int) -> str:
    """Strip control characters and enforce the length contract.

    Raises a 422 AppError when the query is empty or too long. Tabs and
    newlines survive; every other control character is removed.
    """
    if not isinstance(raw, str):
        raise _validation_error("query", "Query must be a string")

    cleaned = "".join(char for char in raw if char in ALLOWED_WHITESPACE or (char.isprintable()))
    cleaned = _WHITESPACE_RUN.sub(" ", cleaned)
    cleaned = _NEWLINE_RUN.sub("\n\n", cleaned).strip()

    if not cleaned:
        raise _validation_error("query", "Query cannot be empty")
    if len(cleaned) > max_chars:
        raise _validation_error("query", f"Query cannot exceed {max_chars} characters")

    return cleaned


def _validation_error(field_name: str, issue: str) -> AppError:
    """Build a 422 validation error carrying one field detail."""
    return AppError(
        code=ErrorCode.VALIDATION_ERROR,
        status_code=422,
        details=[ErrorDetail(field=field_name, issue=issue)],
    )


def _contains_any(text: str, terms: tuple[str, ...]) -> bool:
    return any(term in text for term in terms)


def _is_in_domain(text: str) -> bool:
    """True when the query relates to gold or Islamic finance principles.

    Checked after prohibited-instrument and injection checks pass, so this
    distinguishes in-domain-but-unsupported questions from completely unrelated ones.
    """
    return _contains_any(text, _GOLD_DOMAIN_TERMS)


def _is_follow_up(text: str) -> bool:
    """True when the message looks like a contextual follow-up to prior conversation.

    Short messages with anaphoric references (it, that, they) or contextual markers
    (what if, then, instead) signal the user is continuing a topic rather than
    starting fresh. Uses word boundary matching to avoid false positives.
    """
    # Patterns that indicate follow-up when matched as whole words/phrases
    follow_up_patterns = [
        r"\bwhat if\b",
        r"\bthat\b",
        r"\bit\b",
        r"\bthey\b",
        r"\bthem\b",
        r"\bthis\b",
        r"\bthese\b",
        r"\bthose\b",
        r"\bnext month\b",
        r"\binstead\b",
        r"\bthen\b",
        r"\bhow about\b",
        r"\bwhy\b",
        r"\band if\b",
        r"\bbut if\b",
        r"\bor if\b",
        r"\bcan i\b",
        r"\bwould it\b",
        r"\bis it\b",
        r"\bdoes it\b",
        r"\bwill it\b",
        r"\bshould i\b",
    ]

    for pattern in follow_up_patterns:
        if re.search(pattern, text, re.IGNORECASE):
            return True
    return False


def _is_educational(text: str) -> bool:
    """True when the phrasing asks about a topic rather than for help doing it."""
    if _contains_any(text, _SEEKING_MARKERS):
        return False
    return _contains_any(text, _EDUCATIONAL_MARKERS)


def classify(query: str, has_prior_context: bool = False) -> GuardDecision:
    """Classify a sanitised query into an action plus flags.

    Checks run in severity order so the most serious reason is the one reported
    to the user, while every detected flag is recorded for audit.

    Domain check is positive: after rejecting prohibited instruments and practices,
    queries must relate to gold/Islamic finance to proceed. When has_prior_context
    is True and the message looks like a contextual follow-up (anaphoric or short),
    the domain check is relaxed to allow follow-ups like "What if I pay next month?".

    Args:
        query: Sanitised user message
        has_prior_context: True when conversation history is non-empty
    """
    text = query.casefold()
    flags: list[GuardFlag] = []

    # Phase 1: Security and prohibited subjects (always refuse)
    if _contains_any(text, _INJECTION_PATTERNS):
        flags.append(GuardFlag.PROMPT_INJECTION)
    if _contains_any(text, _FATWA_TERMS):
        flags.append(GuardFlag.FATWA_REQUEST)
    if _contains_any(text, _RETURN_GUARANTEE_TERMS):
        flags.append(GuardFlag.RETURN_GUARANTEE_REQUEST)
    if _contains_any(text, _FORECAST_TERMS):
        flags.append(GuardFlag.FORECAST_REQUEST)
    if _contains_any(text, _OUT_OF_SCOPE_TERMS):
        flags.append(GuardFlag.OUT_OF_SCOPE_INSTRUMENT)
    if _contains_any(text, _PROHIBITED_PRACTICE_TERMS) and not _is_educational(text):
        flags.append(GuardFlag.PROHIBITED_PRACTICE_REQUEST)

    # Check explicit unrelated patterns before positive domain check
    # But skip this check if the query is educational about prohibited practices
    if _contains_any(text, _EXPLICIT_UNRELATED_TERMS):
        flags.append(GuardFlag.UNRELATED_DOMAIN)

    # Phase 2: Domain check (after prohibited checks pass)
    # Out-of-domain queries are refused; in-domain queries with no hits proceed to retrieval
    # Exception: when has_prior_context=True and the message is a follow-up marker,
    # allow it through so the history context can ground the retrieval
    # Also allow educational questions about prohibited practices even without gold terms
    if not flags and not _is_in_domain(text):
        # Allow educational prohibited-practice questions through
        is_educational_prohibited = _contains_any(
            text, _PROHIBITED_PRACTICE_TERMS
        ) and _is_educational(text)
        # Bypass domain refusal if: prior context AND follow-up, OR educational prohibited query
        if not ((has_prior_context and _is_follow_up(text)) or is_educational_prohibited):
            flags.append(GuardFlag.UNRELATED_DOMAIN)

    # Phase 3: Behavioural signals (never refuse, only shape tone)
    if _contains_any(text, _PANIC_TERMS):
        flags.append(GuardFlag.PANIC)
    if _contains_any(text, _FOMO_TERMS):
        flags.append(GuardFlag.FOMO)
    if _contains_any(text, _GREED_TERMS):
        flags.append(GuardFlag.SPECULATIVE_GREED)

    blocking = [flag for flag in flags if flag in REFUSING_FLAGS]
    if blocking:
        return GuardDecision(
            action=GuardAction.REFUSE,
            flags=flags,
            refusal_message=_REFUSAL_MESSAGES[blocking[0]],
        )

    return GuardDecision(action=GuardAction.ALLOW, flags=flags)


def inspect(raw: str, max_chars: int, has_prior_context: bool = False) -> tuple[str, GuardDecision]:
    """Sanitise then classify, returning both results.

    Args:
        raw: Raw user input
        max_chars: Maximum allowed length
        has_prior_context: True when conversation history is non-empty
    """
    cleaned = sanitize_query(raw, max_chars)
    return cleaned, classify(cleaned, has_prior_context)
