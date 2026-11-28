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

ADR-011 and ADR-012 are reserved for Steps 1.3 and 2.3.

---

## ADR-008: Python 3.12 Pinned   (2024-11-24)

**Context:** Initial scaffold used Python 3.11 in CI while local machines had 3.13. Version drift causes "works on my machine" issues. ML packages (torch, chromadb, sentence-transformers) have varying compatibility.

**Decision:** Python **3.12** is pinned everywhere: local venv (via `py -3.12 -m venv`), CI `python-version: "3.12"`, and documentation. Version recorded in this ADR. 3.13 must not be used for the project.

**Alternatives considered:** Python 3.11 (previous choice), 3.13 (too new). 3.12 chosen as stable middle ground with good ML support.

**Consequences:** Reproducible builds. CI and local environments match. Documented in `README.md`, `.github/workflows/ci.yml`, and test evidence.

**Supersedes:** none

---

## ADR-009: Five-Layer Backend and No Success Envelope   (2024-11-24)

**Context:** Layering rules needed clarification (service-to-service imports, schema placement, DB session injection). A "unified response envelope" was proposed but would contradict Whitepaper §7 contracts and complicate generated types.

**Decision:**

Five backend layers (top to bottom):
1. **Routers** (`api/v1/routers/`, `dependencies.py`) — HTTP, parsing, `Depends` only. Imports services, schemas, core. Gets DB session only through a dependency; never queries.
2. **Schemas and errors** (`schemas/`, `core/errors.py`) — Pydantic v2 DTOs and global exception handlers. Schemas import nothing from models, services, or repositories.
3. **Business logic and adapters** (`services/`, `services/adapters/`) — Calculations, orchestration, provider adapters. Services may import other services, repositories, adapters, schemas, core; never HTTP objects.
4. **Data access** (`repositories/`) — PostgreSQL, ChromaDB, cache. Imports models and core; never services.
5. **Domain and infrastructure** (`models/`, `core/`, `alembic/`) — ORM, config, middleware.

**Success responses are plain DTOs (Whitepaper §7).** Only error responses share a uniform envelope: `{"error":{"code","message","details","request_id"}}`. No `core/responses.py`.

**Alternatives considered:** Success envelope wrapping all 2xx responses. Rejected because it would require frontend to unpack `{data: {...}}` for every response, complicate Zod validators, and drift from OpenAPI-generated types.

**Consequences:** Simple contracts. Generated types map 1:1 to Pydantic schemas. Only errors are uniform. Clear layering enforced by imports and reviews.

**Supersedes:** none

---

## ADR-010: Ruff Hygiene Rules   (2024-11-24)

**Context:** Debug output and dead code clutter logs and complicate audits. Automated enforcement is better than manual review.

**Decision:** Ruff rules `E, F, I, B, UP, S, T20, ERA, DTZ, ANN` applied. Per-file ignores: `tests/**` exempts `S101` (assert) and `ANN` (type annotations); `alembic/versions/*.py` exempts `ERA` (commented-out code) and `S` (security, since migrations may have raw SQL). `T20` (no `print()`) and `ERA` (no commented-out code) are enforced everywhere else. Narrating comments are a **review rule**, not machine-enforced (Ruff `ERA` cannot detect them).

**Alternatives considered:** `mypy` for type checking. Deferred; Ruff `ANN` is enough for now.

**Consequences:** No `print()` in code or tests. Telemetry only via `core/logging.py`. Commented-out code rejected. Type hints required (but `Any` allowed with reason).

**Supersedes:** none

---

## ADR-013: Error Code Extensions   (2024-11-24)

**Context:** Initial error codes (Whitepaper §7.1 v2.0) lacked METHOD_NOT_ALLOWED (405) and PAYLOAD_TOO_LARGE (413). Readiness check needed SERVICE_UNAVAILABLE (503) separate from INTERNAL_ERROR.

**Decision:** Added error codes:
- `METHOD_NOT_ALLOWED` (405) — HTTP method not allowed for the route; `Allow` header preserved.
- `PAYLOAD_TOO_LARGE` (413) — request body exceeds `MAX_REQUEST_BODY_BYTES = 1_048_576` (1 MB).
- `SERVICE_UNAVAILABLE` (503) — used by `/health/ready` when a component check fails; also for temporary outages.

Mapping: other 4xx status codes that don't have a specific code map to `VALIDATION_ERROR` with the original status preserved.

**Alternatives considered:** Reuse VALIDATION_ERROR for 405/413. Rejected for clarity and correct HTTP semantics.

**Consequences:** Standard error body covers all HTTP status codes. Clients can distinguish method/size issues from validation.

**Supersedes:** none

---

## ADR-014: Backend Dependency Versions and Test Marker   (2024-11-24)

**Context:** Exact versions ensure reproducible builds. Package manager pins should be recorded.

**Decision:** Backend dependencies installed into Python 3.12 venv and pinned with `==`:

**Runtime (`requirements.txt`):**
- fastapi==0.165.0
- uvicorn[standard]==0.54.0
- pydantic==2.14.4
- pydantic-settings==2.16.3
- sqlalchemy==2.1.9
- psycopg[binary]==3.3.9
- alembic==1.20.1

**Dev (`requirements-dev.txt`):**
- pytest==9.2.0
- pytest-cov==7.1.0
- httpx==0.28.1
- ruff==0.17.6

**Test marker:** `db: needs a real PostgreSQL` for tests that require a running database. Command `pytest -m "not db"` skips them on machines without Docker.

**Alternatives considered:** Version ranges (e.g. `>=2.0,<3.0`). Rejected to avoid unexpected breakage on minor updates.

**Consequences:** Builds are reproducible. CI and local tests use the same versions. Upgrades are explicit.

**Supersedes:** none

---

## ADR-015: Database Connect Timeout and Bounded Readiness   (2024-11-27)

**Context:** When the database is unreachable (network down, wrong host, closed port), psycopg (libpq) has no default connect timeout. The `/api/v1/health/ready` endpoint hung for >60 seconds trying to connect, violating the Whitepaper rule that no external failure may hang an endpoint. Measured timings confirmed: `engine.connect()` to `127.0.0.1:1` blocked indefinitely (timed out at 120s in diagnostics).

**Decision:**

1. **Database engine configuration** (`core/database.py`): add `connect_args={"connect_timeout": DB_CONNECT_TIMEOUT_SECONDS}` where `DB_CONNECT_TIMEOUT_SECONDS = 3` (a code constant, not an environment variable; the 23-variable spec is locked). Also set `pool_timeout=5` to bound waiting for a connection from the pool. Keep `pool_pre_ping=True`.

2. **Application settings injection**: the lifespan handler (`app/main.py`) now reads settings from `app.state.settings` (injected by `create_app()`), not from `get_settings()` (the cached singleton), so tests with custom settings work correctly.

3. **Readiness error response**: when a check fails, the 503 response body includes `details` listing the failed component names (e.g. `{"field": "component", "issue": "database check failed"}`). No connection details (host, user, password, URL, exception text) are exposed.

4. **Wall-clock bound**: not needed. With the 3-second connect timeout, the worst case for one database check is ~3s. Total readiness response (including FastAPI overhead) measured <4s in tests.

**Alternatives considered:**
- Wrapping each check in `concurrent.futures` with a 5-second timeout: adds complexity and doesn't address the root cause (unbounded libpq connect).
- Increasing the timeout: 3 seconds is enough to detect a down database; longer delays degrade user experience.
- Making `DB_CONNECT_TIMEOUT_SECONDS` an environment variable: rejected to keep the 23-variable spec locked.

**Consequences:**
- Readiness endpoint responds within up to about 7 seconds when the database host resolves to two addresses (for example localhost: ::1 and 127.0.0.1, 3 s connect timeout each) even when the database is unreachable.
- Tests with unreachable databases (`127.0.0.1:1`) pass in <8 seconds.
- Settings injection via `app.state.settings` allows testing with custom DATABASE_URL.
- 503 error body names failed components without leaking credentials.

**Supersedes:** none
