# RĀHBAR — ARCHITECTURAL ALIGNMENT, CORRECTIONS & WORKFLOW RECORD

| Attribute | Detail |
|---|---|
| **Project** | Rāhbar — AI-Powered Shariah-Compliant Investment Advisory & Portfolio Tracking System (`RHBR-FYP-01`) |
| **Record version** | **1.2** (27 November 2026; adds the Step 1.2 addendum, Section 8; supersedes v1.1) |
| **Document purpose** | Audit trail of configuration/process deviations, locked resolutions, architectural additions and Git/CI governance |
| **Governing baseline** | `WHITEPAPER_v2.md` (**v2.2**), `IMPLEMENTATION_PLAN.md` (**v1.3**), `PROGRESS.md` (**v1.9**). If this record and the Whitepaper differ, the Whitepaper wins and the difference is logged as an ADR |
| **Applicable phase** | Phase 1 — Step 1.2 (`feature/02-backend-core`) onward |

> **Status wording (updated 27 Nov 2026).** Step 1.2 is implemented on branch `feature/02-backend-core` (locally verified; CI on PostgreSQL still to be green and the PR merged). Everything else in this record is still **specified now** and **implemented in the step named**. (v1.0 phrased several items as already done; that was corrected, finding F-014.)

---

## 1. EXECUTIVE SUMMARY

Before Step 1.2, the findings of `PROGRESS.md` (F-001…F-013) were reconciled with the Whitepaper, the Plan and extra production-readiness standards (strict layering, uniform error body, syntactic/semantic validation, hygiene rules, CI branch gating). The audit confirmed the core of v1.0 and corrected eight points (Section 7). Backend stays **FastAPI**; Node.js is used only for the Next.js frontend.

---

## 2. CORRECTIONS LOG

| ID / Area | Previous state | Risk | Locked resolution | Implemented in |
|---|---|---|---|---|
| **F-009 Env naming** | `.env.example` used `LLM_MODEL_ID`, `FIREBASE_SERVICE_ACCOUNT_PATH`; lacked `FIREBASE_PROJECT_ID`, `FX_PROVIDER`, `CHROMA_PERSIST_DIR`; `RAG_MIN_SIMILARITY` blank | Startup failures or silent fallbacks | `core/config.py` uses exactly the Whitepaper Appendix A names; `.env.example` matches 1:1; test `test_env_example_matches_settings` fails CI on drift | Step 1.2 |
| **F-010 Python drift** | Local 3.13.14 + 3.12.10; CI on 3.11 | Dependency compatibility and "works on my machine" | Python **3.12** (`py -3.12 -m venv .venv`) locally and in `ci.yml`; ADR-008 | Step 1.2 |
| **F-006 / F-013 Merge discipline** | Scaffold committed straight to `main`; PR #1 merged with a merge commit | CI bypass; noisy history | Feature branches from `dev`, CI green, **Squash and merge** into `dev`; `dev` → `main` by release PR with a **regular merge commit** (squashing would make `dev` and `main` diverge) | Every step |
| **CI depth** | `ci.yml` skeleton, trivial checks, no database | Code and migrations unverifiable | `ci.yml` gains `postgres:16-alpine` service (same image in `docker-compose.yml`), `ruff check .`, `ruff format --check .`, `alembic upgrade head`, `pytest` with coverage; from Step 1.3 also `alembic downgrade base` then `upgrade head` | Step 1.2 (+1.3) |
| **Server/DB/core** | Placeholders only | No runtime foundation | FastAPI entry, sync SQLAlchemy 2 session (`core/database.py`), Docker Compose PostgreSQL, Alembic init, `/health`, `/health/ready` | Step 1.2 |
| **Hygiene** | No rule against debug output or dead code | Log leakage, clutter | Ruff `T20` (no print), `ERA` (no commented-out code), `DTZ`, `S`, `ANN`; ESLint `no-console` from Step 1.6; telemetry only via `core/logging.py` | Step 1.2 / 1.6 |

---

## 3. LOCKED ENVIRONMENT VARIABLES (23, equal to Whitepaper Appendix A)

| Category | Variable | Example in `.env.example` | Validation |
|---|---|---|---|
| Runtime | `APP_ENV` | `development` | `Literal["development","test","production"]` |
| | `LOG_LEVEL` | `INFO` | `DEBUG`/`INFO`/`WARNING`/`ERROR`/`CRITICAL` |
| | `CORS_ORIGINS` | `http://localhost:3000` | list of origins; accept comma-separated **or** JSON (needs a custom validator, pydantic-settings only parses JSON by default) |
| Database | `DATABASE_URL` | `postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar` | required; must be a PostgreSQL URL (SQLite rejected) |
| Auth | `FIREBASE_PROJECT_ID` | `rahbar-dev` | required string |
| | `GOOGLE_APPLICATION_CREDENTIALS` | `./secrets/firebase-service-account.json` | path string; file existence is checked only when the verifier is built (Step 1.4), never in `APP_ENV=test` or CI |
| LLM | `LLM_PROVIDER` | `mock` | `Literal["mock","gemini"]` |
| | `LLM_API_KEY` | empty | `SecretStr`; required when provider is `gemini` |
| | `LLM_MODEL` | placeholder, e.g. `gemini-2.5-flash` | non-empty; **verify the current Gemini model id at M5**, never hard-code in code |
| | `LLM_TIMEOUT_SECONDS` | `30` | int > 0 |
| Embeddings | `EMBEDDING_PROVIDER` | `local` | `Literal["local","api"]` (`api` raises a clear "not implemented" in R1) |
| | `EMBEDDING_MODEL` | `paraphrase-multilingual-MiniLM-L12-v2` | locked id |
| | `CHROMA_PERSIST_DIR` | `./chroma_data` | non-empty path |
| RAG | `RAG_TOP_K` | `5` | int 1..20 |
| | `RAG_MIN_SIMILARITY` | `0.35` | float 0..1; **provisional** until tuned on the eval set; similarity = 1 − cosine distance, so the Chroma collection must be created with cosine space (Step 2.5) |
| | `CHAT_MAX_QUERY_CHARS` | `1000` | int 100..5000 |
| Market | `GOLD_PROVIDER` | `mock` | `Literal["mock","metals_dev"]` |
| | `GOLD_API_KEY` | empty | `SecretStr`; required when provider is `metals_dev` |
| | `FX_PROVIDER` | `mock` | `mock` plus one real provider chosen at Step 2.2 (the name `exchangerate` is a placeholder) |
| | `FX_API_KEY` | empty | `SecretStr` |
| | `GOLD_PRICE_TTL_SECONDS` | `28800` | int >= 60 |
| Rate limit | `RATE_LIMIT_CHAT_PER_MINUTE` | `20` | int >= 1 |
| | `RATE_LIMIT_CHAT_PER_DAY` | `200` | int >= 1 |

CI sets dummy values for required variables (`DATABASE_URL` to the service container, `FIREBASE_PROJECT_ID`, `APP_ENV=test`).

---

## 4. ARCHITECTURAL STANDARDS

### 4.1 Five-layer backend (ADR-009)

1. **Presentation** — `app/api/v1/routers/`, `app/api/v1/dependencies.py`. HTTP, parsing, `Depends` only. Imports services, schemas, core. Gets the DB session only through a dependency and never queries.
2. **Contract** — `app/schemas/`, `app/core/errors.py`. Pydantic v2 DTOs and the global exception handlers. Every non-2xx response, including 404/405/413 and unhandled errors, uses Whitepaper §7.1 (`error.code`, `message`, `details`, `request_id`). **There is no success-response envelope and no `core/responses.py`:** success bodies are the plain DTOs of Whitepaper §7. Schemas import nothing from models, services or repositories.
3. **Business logic and adapters** — `app/services/`, `app/services/adapters/`. Calculations in `Decimal` (`ROUND_HALF_UP`), RAG orchestration, guards, provider adapters. Services may import other services, repositories, adapters, schemas, core; never HTTP objects.
4. **Data access** — `app/repositories/`. PostgreSQL, ChromaDB, `CacheInterface`. Imports models and core; never services.
5. **Domain and infrastructure** — `app/models/`, `app/core/` (`config`, `database`, `logging`, `security`, `cache`, `rate_limit`), `alembic/`. ORM tables with database `CHECK` constraints, migrations, fail-fast config.

### 4.2 Syntactic vs semantic validation

- **Syntactic** (Pydantic + DB `CHECK`): types, required fields, lengths (`CHAT_MAX_QUERY_CHARS`), enums (`TOLA`, `GRAM`, `TEN_GRAM`), numeric bounds (`monthly_income > 0`, `dependents 0..20`, `purchase_date` not in the future). Failure → `422 VALIDATION_ERROR`. "Today" for `purchase_date` is the **current date in Asia/Karachi**, computed with an injectable clock (UTC would wrongly reject early-morning Pakistani entries).
- **Semantic** (services): zero expenses → `emergency_ratio = null` and liquidity priority from surplus alone; negative surplus allowed, saved and flagged; purchase price deviating > 25 % from the benchmark saves with `PRICE_DEVIATION` (skipped if no benchmark row exists on or before that date); out-of-scope and Shariah-forbidden queries refused by the guard before any LLM call.

### 4.3 Clean code and observability

- No `print()` in code or tests (Ruff `T20`); no `console.log` (ESLint `no-console`). No commented-out code (Ruff `ERA`). "No narrating comments" is a **code-review rule**, not machine-enforced (`ERA` cannot detect it). Docstrings only for module contracts and fixed domain constants.
- Every request has a UUID `request_id` (header `X-Request-ID`, accepted from the client only if it is a valid UUID). Logs are structured JSON and redact tokens, keys and personal financial figures.

---

## 5. GIT, CI AND MERGE GOVERNANCE

| Stage | Branch | Base | Work | CI gate | Merge |
|---|---|---|---|---|---|
| Docs sync (done) | `feature/01c-docs-v2-1` | `dev` | Whitepaper v2.1, Plan v1.2, PROGRESS v1.4 and this record v1.1 placed in `docs/` (PR #2, `a844926`) | hygiene | Squash and merge |
| 1.2 | `feature/02-backend-core` | `dev` | FastAPI skeleton, config, errors, logging, database, health, Docker PostgreSQL, Alembic init, CI upgrade | ruff check + format, alembic upgrade, pytest on PostgreSQL 16 | Squash and merge |
| 1.2b (new) | `feature/02b-docs-sync` | `dev` | After Step 1.2 is approved: Whitepaper v2.2, Plan v1.3, this record v1.2 and the PROGRESS version that closes Step 1.2, copied into `docs/` by the Step 1.2 owner account | hygiene | Squash and merge |
| 1.3 | `feature/03-models` | `dev` | 6 ORM models (holdings per Whitepaper §10 v2.1), repositories, first migration | + `downgrade base`/`upgrade head`, repository tests | Squash and merge |
| 1.4 | `feature/04-auth` | `dev` | Firebase verification, `/auth/sync`, role guard, isolation tests | mocked verifier tests | Squash and merge |
| 1.5 | `feature/05-profile` | `dev` | Schemas, `Decimal` math, `/profile` | 100 % branch coverage command on profile math | Squash and merge |
| 1.6–1.7 | `feature/06-frontend-core`, `feature/07-onboarding-ui` | `dev` | Next.js strict, api-client, generated types, login, wizard | + `tsc`, lint, jest, build, `gen:types` freshness | Squash and merge |
| Phase 2 | `feature/08-gold-math` … `feature/15-hardening` | `dev` | per Plan §7 | full backend + frontend + E2E | Squash and merge |
| Release 1 | PR `dev` → `main` | `dev` | Sign-off (`TEST_REPORT.md`, `pip-audit`, `npm audit`, corpus review status) | all gates | **Regular merge commit**, then tag `v0.1-r1` |

Collaboration rules (account switching and step owners: Plan §1.1): one owner per branch (named in `PROGRESS.md`), commits from the owner's own account; `git checkout dev && git pull` before branching and rebase on `dev` before the PR; `PROGRESS.md` edited only by the owner of the step being closed (on conflict keep both entries); never two people on one step. Branch protection on `main` may be unavailable on GitHub Free private repositories; if so, discipline replaces it and it is logged as a Known Issue.

---

## 6. EXECUTION CHECKLIST (updated)

1. Create `feature/01c-docs-v2-1` from `dev`, copy the four updated files into `docs/`, PR, Squash and merge once CI is green.
2. Step 1.2 on `feature/02-backend-core`: run Kiro on Step 1.2 only, verify with Docker PostgreSQL + `pytest` + `ruff`, paste the Evidence Pack, push, Squash and merge.
3. Step 1.3 on `feature/03-models` (pull updated `dev` first).
4. Manual task M4 in parallel (Firebase project, Email/Password, service-account JSON stored outside the repo) before Step 1.4.

---

## 7. AUDIT RESULT OF v1.0 → v1.1

Confirmed correct: the 23 variable names and count; F-009, F-010, F-006/F-013 resolutions; the overall layering intent; the Step 1.2–1.5 chain.
Corrected: (1) planned work was described as already done (F-014); (2) the "unified response envelope" and `responses.py` contradicted the Whitepaper contracts (F-015); (3) "100 % coverage enforced" had no mechanism (F-016); (4) purchase-date timezone (F-017); (5) holdings precision and missing entered values (F-018); (6) Ruff cannot enforce "no narrating comments" (F-019); (7) env validation pitfalls: CORS parsing, credentials file in CI, `SecretStr` (F-020); (8) missing 405/413 codes and a vector-store readiness check that cannot exist before Step 2.5 (F-021). All eight are reflected in Whitepaper v2.1 and Plan v1.1.

---

## 8. ADDENDUM v1.2 (27 NOVEMBER 2026): LESSONS FROM STEP 1.2

1. **Error codes:** failed readiness uses `SERVICE_UNAVAILABLE` (503); recorded in Whitepaper v2.2 (C31) and ADR-013.
2. **Every external call is bounded, including the database:** connect timeout 3 s as a code constant, pool timeout 5 s (ADR-015, Whitepaper C32). A mocked dependency does not prove a timeout; one test must use the real component against an unreachable target.
3. **Tests that need PostgreSQL** carry the `db` marker (Whitepaper C34). Without a local database only CI proves them, so a red CI `db` test is a P1 until fixed. Test fixtures must not swallow the real exception and must use `sqlalchemy.text()` for raw SQL.
4. **Smoke tests run from `backend\` with the venv active** (server in one terminal, `curl.exe -s -i` in another). Running them from the repository root fails and proves nothing (F-024).
5. **Step owners may change** (Plan §1.1: "each step has one owner recorded in `PROGRESS.md`"). Step 1.2 was done from Amna Lodhi's account because Backend-1's account was not yet verified. The commit author, the PR opener and the `git config` identity must always be the same account; Squash and merge credits the PR opener.
6. **Re-authoring a pushed commit** with `git commit --amend --reset-author` plus `git push --force-with-lease` is allowed only on a feature branch with one commit, before any PR exists, never on `dev` or `main`.
7. **Reports are not evidence:** Kiro's STEP REPORT is checked against the Operator's own pasted output (findings F-003, F-022, F-032).
