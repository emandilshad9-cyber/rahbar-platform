# Architecture Decision Records

**Project:** Rāhbar Investment Advisory Platform  
**Plan version:** 1.0  
**Whitepaper version:** 2.0

---

## ADR Template

```
## ADR-NNN: <Title>   (<Date>)

**Context:** <Why this decision was needed>

**Decision:** <What was decided>

**Alternatives considered:** <What else was evaluated>

**Consequences:** <Trade-offs, benefits, limitations>

**Supersedes:** <ADR-XXX or none>
```

---

## ADR-001: Synchronous SQLAlchemy with def Endpoints   (2024-11-22)

**Context:** FastAPI supports both sync and async database access. Async SQLAlchemy with greenlet can introduce subtle event-loop and session-management bugs, especially with complex transactions.

**Decision:** Use synchronous SQLAlchemy 2.x sessions with `def` endpoint functions. External HTTP calls use `httpx` with explicit timeouts.

**Alternatives considered:** Async SQLAlchemy + async/await endpoints. Rejected due to added complexity and limited throughput benefit at this scale.

**Consequences:** Simpler debugging, clearer stack traces, no greenlet issues. Throughput is adequate for Release 1 user base. Future scaling can use connection pooling and horizontal replicas.

**Supersedes:** none

---

## ADR-002: Prices in PostgreSQL, Vectors Only in ChromaDB   (2024-11-22)

**Context:** Embeddings retrieve semantically similar text, not exact numerical data. Storing gold prices in ChromaDB would make percentage-change calculations unreliable.

**Decision:** ChromaDB holds Shariah text only. Gold prices, history, and all numeric analytics live in PostgreSQL. The LLM never performs calculations; computed facts are injected into the prompt.

**Alternatives considered:** Hybrid storage with price metadata in ChromaDB. Rejected because retrieval by date range or exact value would require fragile metadata filters.

**Consequences:** Clean separation of concerns. Deterministic calculations. RAG retrieval focused purely on textual knowledge.

**Supersedes:** none

---

## ADR-003: Gold as Benchmark Instrument with Fixed Formula   (2024-11-22)

**Context:** Physical gold has variable purity (22K, 24K, 18K), making charges, and dealer premiums. Modelling every variant adds complexity with no educational benefit.

**Decision:** Gold is tracked as a benchmark instrument (like a stock ticker) using 999 fine (24K) reference. PKR price formula: `pkr_per_gram = usd_per_oz × usd_pkr ÷ 31.1034768`. Constants: TROY_OUNCE_GRAMS = 31.1034768, TOLA_GRAMS = 11.6638038. UI displays mandatory disclaimer: "indicative benchmark values."

**Alternatives considered:** User-input purity field. Rejected to avoid confusion and keep Release 1 scope tight.

**Consequences:** Simple, reproducible calculations. Users must understand this is not a physical appraisal tool.

**Supersedes:** none

---

## ADR-004: CacheInterface with In-Memory First, Redis in Release 3   (2024-11-22)

**Context:** Redis adds setup and operational cost. Release 1 has a single backend instance, so in-memory cache suffices.

**Decision:** Define `CacheInterface` with TTL get/set/delete methods. Ship in-memory dict-based implementation in Release 1. Add Redis implementation in Release 3 without changing callers.

**Alternatives considered:** Redis from day one. Rejected due to unnecessary complexity for single-instance deployment.

**Consequences:** Faster initial development. Cache does not survive restarts, but gold price fallback chain handles this. Easy future upgrade.

**Supersedes:** none

---

## ADR-005: LangChain Limited to Text Splitting   (2024-11-22)

**Context:** Full LangChain chains reduce testability and make prompt logic opaque. The project needs full control over prompt assembly and guardrails.

**Decision:** Use LangChain text splitters only. Prompt assembly, guard logic, and orchestration are plain, unit-tested Python functions.

**Alternatives considered:** LangChain Agent + RetrievalQA chains. Rejected for lack of transparency and testability.

**Consequences:** Prompt builder is a pure function with 100% test coverage. Guard rules are deterministic and explicit. Debugging is straightforward.

**Supersedes:** none

---

## ADR-006: Server-Built Citations, Never from LLM   (2024-11-22)

**Context:** LLMs can hallucinate citations or misattribute sources.

**Decision:** Citations are constructed by the backend from retrieved chunk metadata (source_title, standard_reference, chunk_id). The LLM response is appended with server-built citations and never trusted to write its own.

**Alternatives considered:** Asking the LLM to cite sources in its response. Rejected due to hallucination risk.

**Consequences:** Guaranteed accurate citations. Auditable source trail.

**Supersedes:** none

---

## ADR-007: Task-Branch Git Workflow   (2024-11-22)

**Context:** Three developers working on different layers could create merge conflicts with separate layer branches. Vertical task slicing is cleaner.

**Decision:** Branch model: `main` (protected) ← `dev` ← `feature/NN-short-name`. One task = one branch, authored by the member who did the work. PR required to merge into `dev`. CI must pass. Squash-merge with conventional commit message.

**Alternatives considered:** Long-lived layer branches (ui, backend, db). Rejected due to merge complexity and cognitive load.

**Consequences:** Clear task ownership. Clean git history. CI validates every feature branch.

**Supersedes:** none

---

## Future ADRs

Package versions will be recorded here when apps are scaffolded (Steps 1.2 and 1.6).
