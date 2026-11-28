# RĀHBAR — IMPLEMENTATION PLAN & ENGINEERING RULEBOOK

| Item | Value |
|---|---|
| Plan version | **1.3** |
| Last updated | 27 November 2026 |
| Governs | Rāhbar Technical Whitepaper **v2.2** (RHBR-FYP-01) — Release 1 (Gold Vertical Slice). Companion record: `docs/ARCHITECTURAL_ALIGNMENT_RECORD.md` v1.2 |
| Save in repo as | `docs/IMPLEMENTATION_PLAN.md` |
| Precedence | The Whitepaper (version in the Governs row) defines **what** to build. This plan defines **how** we build it and the rules that must never be broken. If they conflict, stop and ask the Architect (Claude). |

---

## 0. HOW TO USE THIS FILE

1. **Operator (you)** keeps this file in the repo and in every new Claude chat.
2. **Claude (Architect/QA)** issues one step at a time as a *Kiro prompt*. Claude never skips ahead.
3. **Kiro (builder)** implements exactly what the prompt says, runs the tests, and prints a **STEP REPORT**.
4. **Operator** runs the verification commands, pastes the STEP REPORT + evidence back to Claude.
5. **Claude** audits. If anything is wrong: bug-fix prompt. If everything is right: Git checkpoint, next step.

> **Update command.** When you write `UPDATE PLAN: <what to change>`, Claude returns the **complete** regenerated file with a bumped version and a new row in the Change Log (Section 16). Replace `docs/IMPLEMENTATION_PLAN.md` with it, then tell Kiro to re-sync steering files if rules changed. The same applies to `UPDATE WHITEPAPER: <what>`.

---

## 1. ROLES AND RESPONSIBILITIES

| Who | Does | Never does |
|---|---|---|
| **Claude (Architect, Tech Lead, QA gatekeeper)** | Plans steps, writes Kiro prompts, audits every report, diagnoses bugs, drafts the Shariah corpus text, keeps the master record of progress in the chat, regenerates this plan and the whitepaper on request. | Dumps giant unverifiable code; approves a step with failing evidence; guesses facts it cannot verify (it says so instead). |
| **Kiro (IDE agent)** | Writes code, tests, migrations, scripts, docs, CI; runs commands in the workspace; reports honestly including failures. | Invents requirements; changes scope; edits files outside the step; hides errors; hardcodes secrets. |
| **Operator (you, moderator)** | Does the **manual tasks** in Section 3 (accounts, keys, installs, clicking through the app), runs verification commands, pastes outputs, makes Git commits with the right account. | Pastes API keys or secrets into chat; skips verification; lets Kiro move to the next step on its own. |

**Two-developer rules (added v1.1).** Two humans now work in the repo. (1) Each step branch has exactly one owner, named in `PROGRESS.md`; the owner commits from their own account. (2) Before starting a branch: `git checkout dev`, `git pull`, then branch. Before opening the PR: rebase on the latest `dev` and re-run the verification commands. (3) `PROGRESS.md` is edited only by the owner of the step being closed, inside that step's PR; on a conflict keep both log entries. (4) Two people never work on the same step at the same time.

### 1.1 Three GitHub accounts, one machine (added v1.2)
The three team accounts commit from the Operator's machine. To keep this cheap and safe: **one step = one account**; never switch accounts inside a step. At the start of each step the Operator runs, for that step's owner account:
```
git config user.name "<owner name>"
git config user.email "<verified email of that GitHub account>"
git remote set-url origin https://<owner-github-username>@github.com/emandilshad9-cyber/rahbar-platform.git
```
Git Credential Manager remembers one login per username, so each account signs in once and is not asked again. All three accounts must be repo collaborators and the commit email must be a verified email on that account (otherwise GitHub will not credit the commit). The pull request must be **opened by the owner account** (use a separate browser profile): Squash and merge gives the squashed commit to the PR opener. Before every commit check `git config user.email`.

| Step | Owner (account) | Area |
|---|---|---|
| 1.2 Backend core | Backend-1 (done from Amna Lodhi's account `Am-Lodhi`, owner change of 27 Nov 2026, see `PROGRESS.md` F-036) | backend |
| 1.3 Models and migration | Frontend account | database |
| 1.4 Auth | Backend-2 | backend |
| 1.5 Profile | Backend-1 | backend |
| 1.6, 1.7 Frontend skeleton, onboarding | Frontend account | frontend |
| 2.1 Gold math | Backend-2 | backend |
| 2.2 Gold price, history seed and loader | Backend-2 | backend + database |
| 2.3 Portfolio | Backend-2 | backend |
| 2.4 Dashboard UI | Frontend account | frontend |
| 2.5 Corpus and ingestion | Backend-1 | database (vector) |
| 2.6 Chat backend | Backend-1 | backend |
| 2.7 Chat UI | Frontend account | frontend |
| 2.8 Hardening | Backend-1 | all |

The table may be changed by the team; the rule is only that each step has one owner recorded in `PROGRESS.md`. **Owner changes (added v1.3):** allowed at any time, for example when an account is not yet verified. Record the change in `PROGRESS.md`; the commit author, the `git config` identity, the `origin` URL username and the PR opener must all be the same account for that step. First use: Step 1.2 was done from Amna Lodhi's account (`Am-Lodhi`, `amna78058@gmail.com`) because the Backend-1 account's email verification was delayed.

**Claude's honest limit:** Claude cannot see your repo or run your code. Claude's audit is only as good as the **evidence** you paste (Section 4.3). Missing evidence = step not approved.

### 1.2 Command helper (added v1.3)

The Operator may use another AI (for example Gemini) as a **command and GitHub helper** that walks through commands and clicks. It cannot approve a step, cannot change code and must not give Kiro prompts of its own. Evidence is still the Operator's real pasted output (Section 4.3); approval stays with the Architect (Claude). A helper's summary of an output is not evidence.

---

---

## 2. LOCKED DECISIONS (do not re-debate; change only via `UPDATE PLAN`)

| Topic | Decision |
|---|---|
| Release 1 scope | Auth, onboarding profile, gold price + history analytics, Gold RAG chat, holdings log, dashboard P/L. **Nothing else.** |
| Gold model | Benchmark instrument like a stock. 999 fine (24K) reference. No purity input. Units: TOLA / GRAM / TEN_GRAM. |
| Gold PKR formula | `pkr_per_gram = usd_per_oz × usd_pkr ÷ 31.1034768`; `tola = ×11.6638038`; `10g = ×10`. Labelled **indicative**. |
| Prices vs. vectors | Prices in PostgreSQL; ChromaDB holds Shariah text only. LLM never calculates. |
| Backend | **Python 3.12** (pinned, ADR-008; never 3.13), FastAPI, Pydantic v2 + pydantic-settings, **sync** SQLAlchemy 2.x + psycopg3, Alembic, httpx. |
| Frontend | Next.js App Router, React, TypeScript `strict`, Tailwind, Zod, react-hook-form, TanStack Query, Recharts. |
| Auth | Firebase Authentication; backend verifies ID token with firebase-admin; role from PostgreSQL. No auth bypass flag. |
| LLM | Gemini behind `LLMAdapter` (model id from env). |
| Embeddings | Local `paraphrase-multilingual-MiniLM-L12-v2` behind `EmbeddingAdapter`. |
| Cache | `CacheInterface` — in-memory TTL now, Redis in Release 3. |
| LangChain | Text splitters only. |
| Chat language | English (multilingual embeddings keep Urdu possible later). |
| Branching | `main` ← `dev` ← `feature/NN-short-name`. PR per task, **Squash and merge** into `dev`; `dev` → `main` uses a merge commit (never squash). |
| Layering | Five layers (Alignment Record §4.1): routers → schemas/errors → services/adapters → repositories → models/core. No success-response envelope; only the error body is uniform (ADR-009). |
| Code hygiene | No `print()` / `console.log`, no commented-out code; Ruff `T20`, `ERA`, `DTZ`, `S`, `ANN`; ESLint `no-console`. See §5.9. |
| Purchase date | "Not in the future" is judged on the current date in Asia/Karachi. |
| CI file | `.github/workflows/ci.yml`. Data folder `data-pipeline/`. |
| Money | `Decimal` / `NUMERIC`; JSON money values are **strings**. |
| Citations | Built server-side from retrieved metadata, never from LLM text. |

---

## 3. MANUAL TASKS (ONLY YOU CAN DO THESE) AND WHAT WE DO FOR YOU

Everything not on this list is done by Claude/Kiro.

### 3.1 One-time setup checklist (do before Step 1.1 unless noted)

| # | Task | Details | Needed by |
|---|---|---|---|
| M0 | **Tell Claude your OS** | Windows / macOS / Linux. Commands are given in matching form. Default assumed: Windows 10/11 + PowerShell. | Step 1.1 |
| M1 | **Install tools** | Git, Python **3.12** (create the venv with `py -3.12`), Node.js LTS, Docker Desktop, Kiro IDE. Free disk ≥ 5 GB (embedding model + node_modules + Docker image). | Step 1.1 |
| M2 | **GitHub repo** | Create `rahbar-platform`. Add the 3 members as collaborators. Create branch `dev`. Protect `main` (require PR + passing CI). | Step 1.1 |
| M3 | **Each member's Git identity** | On *their own machine*: `git config user.name` / `user.email` matching their GitHub account. Clone the repo. | Step 1.1 |
| M4 | **Firebase project** | console.firebase.google.com → new project → Authentication → enable **Email/Password** → add a Web App → copy the web config values (public). Project settings → Service accounts → generate private key JSON (**secret**; store outside Git; path goes in `.env`). | Step 1.4 |
| M5 | **Gemini API key** | Google AI Studio → create API key (**secret**). | Step 2.6 |
| M6 | **Gold price API key** | metals.dev (or alternative Claude names at Step 2.2) → free account → API key (**secret**). Read the free-plan monthly limit on the pricing page and tell Claude the number. | Step 2.2 |
| M7 | **Test accounts** | Create 2 Firebase test users (for isolation tests). | Step 1.7 |
| M8 | **Shariah reviewer** | Identify one qualified reviewer (supervisor, Islamic-studies faculty member, or scholar) who will review the gold corpus once. Claude drafts it; the reviewer approves it. Without this, Release 1 is a **demo, not Shariah-reviewed**. | Before Release 1 demo |
| M9 | **Fill `.env` files** | Copy each `.env.example` to `.env` / `.env.local` and paste your own values. **Never** paste secrets in chat or in a Kiro prompt. | Per step |
| M10 | **Run verification and paste evidence** | Section 4.3. | Every step |
| M11 | **Manual smoke tests** | Click through the app as the step's checklist says; report exactly what you saw. | Every step |
| M12 | **Commit with the right identity** | Use the Git checkpoint Claude gives; the member who did the task commits it. | Every step |
| M13 | **Shariah corpus source files (optional)** | If your university has an AAOIFI subscription, drop PDFs in `data-pipeline/raw/` (never commit full copies to a public repo). Otherwise Claude uses the publicly hosted English text of Shariah Standard No. 57 on gold.org. | Step 2.5 |

### 3.2 What AAOIFI means for you (plain explanation)

- **AAOIFI** is an international body in Bahrain that writes the rule-books ("standards") for Islamic finance. **Shariah Standard No. 57** is its rule-book on **gold and how it may be traded**.
- Our AI must answer gold questions **from that rule-book, not from its own memory**, otherwise it may invent religious rulings.
- You do **not** need to type or understand the standard. **Claude reads the public English text and drafts the corpus** (short paraphrased chunks with the section reference). **Kiro loads it** into ChromaDB.
- Your only AAOIFI-related tasks: **M8** (get a qualified person to review the drafted corpus once) and optionally **M13**.
- The full standard is copyrighted, so the repo holds **our own paraphrases + references**, not the PDF.

### 3.3 Secret handling rules (non-negotiable)

- Secrets live only in `.env` / `.env.local` / a service-account JSON outside Git. All are in `.gitignore`.
- If a secret is ever pasted into chat, committed, or shown in a log: **rotate it immediately** (generate a new key, delete the old one) and tell Claude.

---

## 4. OPERATING LOOP AND MANDATORY FORMATS

### 4.1 Claude's response format when issuing a task (always these 4 sections)

1. **Current Milestone & Architectural Objective** (2–3 lines)
2. **Prompt for Kiro (Copy-Paste Ready)** (single code block)
3. **Verification & Smoke-Test Checklist** (exact commands + what to paste back)
4. **Git Commit Checkpoint** (branch, who commits, commit message)

### 4.2 Kiro prompt template (every prompt follows this skeleton)

```
STEP: <ID and name>
READ FIRST: docs/PROGRESS.md, docs/IMPLEMENTATION_PLAN.md, docs/WHITEPAPER_v2.md, .kiro/steering/*.md
OBJECTIVE: <2-3 lines>
BRANCH: <feature/NN-name>  (create from dev if it does not exist)
FILES TO CREATE / MODIFY (exact paths): <list>
REQUIREMENTS: <precise behaviour, signatures, constants, edge cases>
TESTS TO WRITE: <named test cases incl. boundary + failure cases>
DOCS TO UPDATE: <PROGRESS.md, API_CONTRACTS.md, ARCHITECTURE_DECISIONS.md, README.md as applicable>
DO NOT: <explicit out-of-scope list for this step>
WHEN DONE: run the verification commands, then print a STEP REPORT in the exact format below.
```

### 4.3 STEP REPORT (Kiro must print this) and EVIDENCE PACK (you paste back)

Kiro's **STEP REPORT**:

```
STEP REPORT <ID>
1. Files created/modified: <list with one-line purpose each>
2. Commands run and results: <command → pass/fail, last 15 lines of output>
3. Tests: <total / passed / failed / skipped, coverage % for touched modules>
4. Deviations from the prompt: <none | list and why>
5. Open questions / risks: <none | list>
6. Docs updated: <list>
```

Operator's **EVIDENCE PACK** (paste all of it; Claude does not approve without it):

```
git status
git log -1 --oneline
<the step's verification commands and their full output>
<the STEP REPORT>
<manual smoke-test result: what you clicked, what you saw, any error text/screenshot description>
```

### 4.4 Claude's audit checklist (applied to every report)

- [ ] Output matches the prompt and the whitepaper (paths, names, contracts, constants).
- [ ] Layering respected (router → service → repository; no business logic in routers; no SQL in services).
- [ ] No secrets, keys, or real credentials in code or fixtures.
- [ ] Money uses `Decimal`; no `float` on money paths.
- [ ] No `any` / `@ts-ignore` in TypeScript without a documented reason.
- [ ] Every external call has timeout + error handling + fallback.
- [ ] Tests exist for happy path, boundaries, failures, and user isolation; all pass.
- [ ] Lint/type/build clean.
- [ ] Docs updated.
- [ ] No scope creep.

---

## 5. NON-NEGOTIABLE ENGINEERING RULES

### 5.1 Backend architecture
- Layers: `routers/` (HTTP + DI only) → `services/` (logic, orchestration, calculations, fallbacks) → `repositories/` (SQLAlchemy, ChromaDB, cache) with `models/` (ORM) and `schemas/` (Pydantic v2 DTOs).
- Allowed imports: a router imports services, schemas and core (it gets the DB session only through a dependency and never queries). A service imports other services, repositories, adapters, schemas and core. A repository imports models and core and never imports services or HTTP objects. Schemas import nothing from models, services or repositories.
- Success responses are plain DTOs (Whitepaper §7). Only errors share one envelope.
- External providers only through `services/adapters/*` interfaces; selected by env; every adapter has a Mock.
- Endpoints are `def` (sync). Outbound HTTP via `httpx` with explicit timeouts. No blocking calls inside `async def`.
- One error body shape everywhere (Whitepaper §7.1). Global exception handlers. A 500 never leaks internals.
- Every request gets `request_id` (header `X-Request-ID`, included in logs and error bodies).
- Structured (JSON) logs. Never log tokens, API keys, passwords, or full profile values.

### 5.2 Frontend architecture
- `strict: true`; zero `any`; no `@ts-ignore` / `@ts-expect-error` without a comment explaining why.
- All forms with react-hook-form + Zod; all API responses parsed with Zod at the client boundary.
- Folders: `components/`, `hooks/`, `lib/api-client.ts`, `lib/validators.ts`, `types/`. Generated API types are never hand-edited.
- Every screen has **loading, empty, error** states. Buttons disable while submitting. No duplicate submissions.
- Accessibility baseline: labels on inputs, keyboard operable, visible focus, P/L never conveyed by colour alone.
- No secrets in client code except public Firebase web config.

### 5.3 Data and money
- `Decimal` in Python, `NUMERIC` in PostgreSQL, strings in JSON. Rounding `ROUND_HALF_UP`, 2 decimals, once at presentation.
- Dates `DATE` / `TIMESTAMPTZ` in UTC. Display in Asia/Karachi on the frontend only.
- Every schema change = Alembic migration, reviewed, with upgrade **and** downgrade tested.
- CHECK constraints mirror validation rules (Whitepaper §10).

### 5.4 Security
- Parameterised ORM only. Strict CORS from env. Request size limits. Security headers.
- JWT verified on every protected route; tenant isolation by internal user UUID; foreign-owned resource → 404.
- Chat input: length limit, control-char stripping, `[USER QUERY]` isolation, scope guard in code, server-built citations.
- Rate limits on chat and price refresh.
- `pip-audit` and `npm audit` run at each phase end; unresolved high/critical findings block release.

### 5.5 Resilience
- Timeouts: market 10 s, LLM 30 s (configurable). Retries: exponential backoff + jitter, bounded.
- Price fallback chain: fresh cache → live → stale cache → latest `gold_price_history`. Always 200 with `source`, `fetched_at`, `is_stale`.
- LLM failure → deterministic fallback message + logged error. Never an HTTP 500 for provider failure.

### 5.6 Testing rules
- Tests are written **with** the code in the same step, never "later".
- Backend tests run against **real PostgreSQL** (Docker locally, service container in CI).
- All external adapters mocked in automated tests; fixtures come from **real captured responses** (secrets removed). One manual live check per adapter at its step.
- Required cases per endpoint: success, validation error, unauthenticated (401), other-user access (404), pagination bounds, error-body shape.
- Required cases per calculation: zero, boundary, very large, very small, rounding, null/absent inputs.
- Coverage gates: 100 % branch on calculation modules (`gold_math`, profile math, portfolio math, prompt builder, guard rules); ≥ 85 % on `services/`. Enforced by commands, not by reading reports: `pytest --cov-branch --cov=<calculation modules> --cov-fail-under=100` and `pytest --cov-branch --cov=app/services --cov-fail-under=85`; both run in CI from Step 1.5 onward.
- Bug fix rule: **write the failing regression test first**, then fix, then run the whole suite.
- Flaky tests are bugs. Fix or delete-with-reason; never skip silently.

### 5.7 Documentation rules (living docs — updated in the same step as the change)
- `docs/PROGRESS.md` — phase checklist, current step, known issues (with owner), exact next step, last verified commit.
- `docs/ARCHITECTURE_DECISIONS.md` — ADR log (template in §9).
- `docs/API_CONTRACTS.md` — every endpoint: method, path, auth, request/response JSON, error codes, example.
- `docs/CORPUS_SOURCES.md` — every Shariah source: title, URL, access date, licence note, review status.
- `docs/TEST_REPORT.md` — per release: test counts, coverage, E2E results, RAG evaluation results, audits.
- `README.md` — from-zero setup (per OS), env variables, run, test, troubleshooting.
- A step without its doc updates is **not done**.

### 5.8 Git rules
- One task = one branch `feature/NN-short-name` from `dev`; PR into `dev`; CI must pass; **Squash and merge** with a clear message. `dev` → `main` release PRs use a regular merge commit. Never commit directly to `dev` or `main` (documented exceptions only).
- Branch protection on `main` is enabled if the GitHub plan allows; otherwise this rule is enforced by discipline and logged as a Known Issue.
- Conventional commit prefixes: `feat:`, `fix:`, `test:`, `docs:`, `chore:`, `refactor:`.
- Never commit: `.env*` (except `.env.example`), service-account JSON, `node_modules`, `.venv`, `chroma` data directory, build output.
- The member who did the task commits it from their own account. Releases tagged on `main` (`v0.1-r1`).

---

### 5.9 Code hygiene (added v1.1)
- No `print()` in backend code or tests, no `console.log` in frontend code; runtime output goes through `core/logging.py` (structured JSON, secrets and financial values redacted). `data-pipeline/` scripts also use logging.
- No commented-out code (Ruff `ERA`). Narrating comments are rejected in review (not machine-enforced). Docstrings only for module contracts and fixed domain constants.
- Ruff rule set: `E, F, I, B, UP, S, T20, ERA, DTZ, ANN`; `assert` allowed and `ANN` relaxed in tests; Alembic revision files exempt from `ERA`/`S`. Formatter: `ruff format`.
- `request_id` is taken from `X-Request-ID` only if it is a valid UUID; otherwise generated.
- Secret settings use `SecretStr`. `DATABASE_URL` must be PostgreSQL. `.env.example` keys must equal `Settings` fields (tested).

## 6. KIRO STEERING FILES (created in Step 1.1 under `.kiro/steering/`)

Kiro reads these automatically. Keep them short and exact. Claude supplies the final text in the Step 1.1 prompt; the intended content is:

**`product.md`** — What Rāhbar is, Release 1 scope, out-of-scope list, mandatory disclosures (indicative prices, not a fatwa, educational only).

**`tech.md`** — Locked stack (Section 2), exact commands for run/test/lint/build per OS, environment variable names.

**`structure.md`** — Folder blueprint (Whitepaper §4), layering rules (Section 5.1), naming conventions.

**`quality.md`** — Sections 5.3–5.9 condensed, Definition of Done (Section 8), STEP REPORT format (Section 4.3), and the line: *"If a requirement is ambiguous, stop and ask; never guess."*

---

## 7. ROADMAP — RELEASE 1 STEPS WITH ACCEPTANCE CRITERIA

Each step: branch, deliverables, **acceptance criteria (AC)**. Every step also needs tests, docs, and a smoke test, per Section 8.

### PHASE 1 — Foundation, Authentication, Onboarding

**Step 1.1 — Monorepo scaffolding & governance** · `feature/01-scaffold`
- Deliver: folder blueprint; `.gitignore`; per-app `.env.example`; `.kiro/steering/*`; `docs/` skeleton incl. this plan and the whitepaper `.md`; `ci.yml` skeleton (jobs present, run trivial checks); README skeleton; `dev` branch rules documented.
- AC: repo tree matches Whitepaper §4; CI green on a PR; no secrets tracked (`git ls-files | grep -i env` shows only `.env.example`).

**Step 1.2 — Backend skeleton** · `feature/02-backend-core`
- Deliver: `core/config.py` (pydantic-settings, fail-fast, field names exactly Whitepaper Appendix A, `SecretStr` for keys, PostgreSQL-only `DATABASE_URL`, `CORS_ORIGINS` parsed from comma-separated or JSON), `core/logging.py`, `core/errors.py` (error body + handlers for validation, HTTP, framework and unhandled errors incl. 404/405/413), request-id middleware, `GET /api/v1/health`, `GET /api/v1/health/ready` (pluggable checks; database only for now), `core/database.py` (sync session factory) and the session dependency, `docker-compose.yml` (`postgres:16-alpine`), Alembic init, pytest harness with PostgreSQL fixture, `requirements*.txt`, `pyproject.toml` (ruff rules per §5.9, pytest, coverage with `branch = true`), CORS from env, `backend/.env.example` aligned 1:1 with `Settings`, `ci.yml` upgraded (Python 3.12, PostgreSQL service, `ruff check`, `ruff format --check`, `alembic upgrade head`, `pytest` with coverage), ADR-008 (Python 3.12) and ADR-009 (layering, no success envelope).
- Not in this step: any model, auth, or vector-store check.
- AC: server starts; `/api/v1/health` 200; `/api/v1/health/ready` 200 with DB up and **503 `SERVICE_UNAVAILABLE` within about 7 s** with DB down (tested against an unreachable URL with the real engine, not with a mocked dependency); missing env var → clear startup error (tested and shown by hand); error body shape tested; `ruff check`, `ruff format --check` and `pytest` clean; `test_env_example_matches_settings` passes; tests that need PostgreSQL carry the marker `db`; CI green on a PostgreSQL service container (all tests, including `db`). A real-server smoke test (Section 10.1) is part of the evidence.

**Step 1.3 — ORM models & first migration** · `feature/03-models`
- Deliver: models + migration for `users`, `financial_profiles`, `portfolio_holdings`, `gold_price_history`, `chat_sessions`, `chat_messages` exactly per Whitepaper §10 v2.1 (all enums, CHECKs incl. upper bounds, indexes; `portfolio_holdings` with `entered_quantity`, `entered_price_pkr` and NUMERIC(18,8) canonical columns); repositories for each with CRUD used later; CI gains `alembic downgrade base` then `upgrade head`.
- AC: `alembic upgrade head` and `downgrade base` both clean; CHECK constraints reject bad data (tested); cascade delete tested; repository tests pass.

**Step 1.4 — Authentication** · `feature/04-auth`
- Deliver: `core/security.py` (Firebase ID token verification), `dependencies.py` (current user, role guard), `POST /auth/sync`, user repository upsert.
- AC: valid token → user upserted, `has_profile` correct; expired/invalid/missing token → 401 with standard error (tested with mocked verifier); role guard works; **tenant isolation test scaffold** (user A cannot see user B) exists; no bypass flag anywhere (grep proof).

**Step 1.5 — Profile module** · `feature/05-profile`
- Deliver: Pydantic schemas, `profile_service.py` (math per Whitepaper §5.2), `POST/GET/PUT /profile`.
- AC: all boundary values tested (income 0 rejected, expenses 0 → ratio null, negative surplus flagged, dependents 0/20/21, huge values, Decimal rounding); 100 % branch coverage on profile math; 409 on duplicate POST; PUT replaces; isolation tested.

**Step 1.6 — Frontend skeleton** · `feature/06-frontend-core`
- Deliver: Next.js strict TS, Tailwind, lint (incl. ESLint `no-console`), Jest + RTL, `lib/firebase.ts`, `lib/api-client.ts` (token interceptor, error mapping, Zod parsing), generated API types script (`npm run gen:types`) + CI freshness check, login/register screens, auth context, route guards (unauthenticated → `/login`; no profile → `/onboarding`).
- AC: `tsc --noEmit`, lint, tests, build all clean; login with a real Firebase test user works and `/auth/sync` is called; 401 handling signs out (tested); guards tested.

**Step 1.7 — Onboarding wizard & profile settings** · `feature/07-onboarding-ui`
- Deliver: multi-step wizard (6 inputs) with Zod mirroring backend rules, review step showing computed surplus/ratio from the API response, `/profile` edit screen.
- AC: validators tested at boundaries; backend 422 errors displayed field-by-field; completes onboarding → redirected to dashboard placeholder; data visible in PostgreSQL (operator checks with a query Claude provides).
- **Phase 1 gate:** full backend + frontend suites green in CI; manual end-to-end: register → onboard → edit profile → logout/login → data persists.

### PHASE 2 — Gold Vertical Slice

**Step 2.1 — Gold domain math** · `feature/08-gold-math`
- Deliver: `gold_math.py`: constants, unit conversion, benchmark formula, change-window analytics (7D/30D/90D/180D/365D/since-start, high/low 365D, "on or before" row lookup, `available=false` when history too short).
- AC: 100 % branch coverage; hand-calculated golden values in tests; Decimal only; no I/O in this module.

**Step 2.2 — Gold price service, adapters, history** · `feature/09-gold-price`
- Deliver: `CacheInterface` + in-memory TTL; `GoldPriceAdapter`, `FxAdapter`, Mock + real implementation(s) built from captured fixtures; `gold_price_service.py` with the fallback chain; `data-pipeline/seed_gold_history.py` + committed `gold_history_seed.csv` + loader; `GET /market/gold/current`, `GET /market/gold/history`.
- AC: every failure mode tested (timeout, 429, 5xx, malformed JSON, empty body, provider returns zero/negative); each rung of the fallback chain demonstrated by test; API never 500 on provider failure; manual live call succeeds once with the real key; seed CSV validated (no gaps > 7 days flagged, no non-positive values, sorted, unique dates) by a data-quality test.

**Step 2.3 — Portfolio service** · `feature/10-portfolio`
- Deliver: `portfolio_service.py` (P/L math per Whitepaper §5.6 v2.1: invested = entered price × entered quantity; "future date" judged in Asia/Karachi with an injectable clock; no `PRICE_DEVIATION` when no benchmark row exists), `POST/GET /portfolio/holdings`, `GET /portfolio/summary`, `DELETE /portfolio/holdings/{id}`; `PRICE_DEVIATION` warning.
- AC: 100 % branch coverage on math; unit conversion round-trips; empty portfolio returns zeros/nulls without error; stale-price metadata propagated; deletion returns updated summary; other-user holding → 404; limits (quantity, future date) enforced.

**Step 2.4 — Dashboard UI** · `feature/11-dashboard-ui`
- Deliver: price card with change windows and Last Updated, history chart with range selector, KPI blocks, Add Investment modal (unit selector TOLA/GRAM/TEN_GRAM, Zod), holdings table with neutral P/L indicators, delete with confirmation, stale-price banner.
- AC: component tests for loading/empty/error/stale states; P/L values on screen match hand calculation for a worked example Claude supplies; works with the Mock provider (offline demo mode).

**Step 2.5 — Shariah corpus & ingestion** · `feature/12-corpus-ingestion`
- Deliver: **Claude drafts** `shariah_gold_corpus.json` (25–40 paraphrased chunks, each with standard/section reference, `review_status: DRAFT`) after reading the public Standard 57 text; Kiro builds `ingest.py` (idempotent, model-name check), `EmbeddingAdapter` (+ Mock), vector repository (retrieve with similarity scores), `docs/CORPUS_SOURCES.md`, `docs/eval/gold_rag_eval.json` (~25 cases).
- AC: ingest twice → same chunk count; embedding-model mismatch refuses to run (tested); retrieval-hit test on the eval set reported; **corpus handed to the Shariah reviewer (M8)**; statuses updated when reviewed.

**Step 2.6 — Guard, prompt, LLM, chat service** · `feature/13-chat-backend`
- Deliver: `guard_service.py` (scope, fatwa, panic/FOMO flags), `prompt_builder.py`, `LLMAdapter` (Gemini + Mock), `rag_service.py` (Whitepaper §5.5 pipeline), rate limiter, chat endpoints (`POST/GET /chat/sessions`, `GET …/messages`, `DELETE …`, `POST /chat/message`).
- AC: 100 % branch coverage on guard rules and prompt builder; tests prove: out-of-scope refusal without LLM call; no-grounding response when nothing passes threshold; injection strings stay inside `[USER QUERY]`; four section headings validated, repair then fallback; citations come from metadata; PROFILE_REQUIRED enforced; rate limit returns 429; session isolation; LLM timeout → fallback message, HTTP 200 with flag. One manual live answer reviewed by the operator against the 4-section format.

**Step 2.7 — Chat UI** · `feature/14-chat-ui`
- Deliver: sessions sidebar, starter chips, message list rendering the 4 sections, source drawer with `review_status`, loading/error/rate-limit states, new/delete session.
- AC: component tests; works against Mock LLM; refusal and no-grounding messages render clearly; long text wraps; keyboard submit works.

**Step 2.8 — Hardening & Release 1 sign-off** · `feature/15-hardening`
- Deliver: Playwright E2E (login → onboarding → gold question → log purchase → dashboard P/L → delete), security checklist run, `pip-audit`/`npm audit`, full docs pass, README verified from scratch on a clean clone, demo script, `TEST_REPORT.md`, tag `v0.1-r1`.
- AC: Release 1 acceptance checklist (Section 12) fully ticked.

*(Phase 3 and Phase 4 are specified in Whitepaper §14 and will be expanded into steps via `UPDATE PLAN` when Release 1 is accepted.)*

---

## 8. DEFINITION OF DONE (every step) AND QUALITY GATE

A step is **DONE** only when **all** are true:

1. Backend starts cleanly; `ruff check` clean; `tsc --noEmit`, `npm run lint`, `npm run build` clean (where touched).
2. New logic has tests including boundaries and failures; **entire** suite passes (not only new tests).
3. CI is green on the PR.
4. Operator smoke checklist executed and result pasted.
5. Living docs updated (Section 5.7).
6. STEP REPORT shows no unexplained deviations.
7. Claude's audit (Section 4.4) found nothing outstanding.

**No next step until DONE.** Warnings that cannot be fixed immediately go to *Known Issues* in `PROGRESS.md` with owner and plan; unresolved *errors* are never carried forward.

### 8.1 Bug-fix protocol
1. Reproduce and describe (exact input, expected, actual).
2. Classify: **P0** wrong money/Shariah output, data leak, crash, secret exposure; **P1** feature broken; **P2** cosmetic/minor.
3. Claude finds the **root cause** (not the symptom) and issues a targeted fix prompt.
4. Kiro writes the **failing regression test first**, then fixes, then runs the full suite.
5. P0 triggers a review of related code paths for the same flaw class.
6. **A fix is proven where the bug appeared** (added v1.3): a bug seen on a real server is closed only by repeating the real-server check; a test that mocks the failing dependency does not prove it (F-030).
7. **A red CI `db` test is P1** (added v1.3). Without a local database the CI run is the only evidence; do not open the PR before CI on the branch is green.

### 8.2 Change-request protocol
Any new idea or scope change: operator says `CHANGE REQUEST: …`. Claude assesses impact (scope, schema, tests, docs, time), recommends, and on approval issues `UPDATE PLAN` / `UPDATE WHITEPAPER`. Kiro never self-initiates scope changes.

---

## 9. DOCUMENT TEMPLATES

### 9.1 `docs/PROGRESS.md`
The structure of the live `docs/PROGRESS.md` (v1.3) is the template: header table (version, last updated, governing documents, current step, last verified commit, repository); §0 handoff instructions; §1 snapshot; §2 working model; §3 environment and repository facts; §4 document register; §5 master step tracker; §6 step log (append-only); §7 audit findings register; §8 decisions log; §9 manual tasks tracker; §10 known issues, risks and change requests; §11 state-check commands; §12 exact next step; §13 maintenance rules; §14 glossary; §15 change log.

### 9.2 ADR entry (`docs/ARCHITECTURE_DECISIONS.md`)
```
## ADR-<nnn>: <title>   (<date>)
Context: <why>   Decision: <what>   Alternatives: <considered>   Consequences: <trade-offs>
Supersedes: <ADR or none>
```

### 9.3 API contract entry (`docs/API_CONTRACTS.md`)
```
### <METHOD> /api/v1/<path>   — Auth: <public|user|admin> — Release: R<n>
Request: <JSON example>      Response 200: <JSON example>
Errors: <codes>              Notes: <limits, pagination, idempotency>
```

---

## 10. VERIFICATION COMMAND REFERENCE

Run one command per line (works in Windows PowerShell 5 and later, macOS, Linux). Claude gives the exact set per step; these are the standard ones.

**Backend** (from `backend/`; activate venv first — Windows: `.venv\Scripts\Activate.ps1`; macOS/Linux: `source .venv/bin/activate`):
```
ruff check .
ruff format --check .
pytest -q --cov=app --cov-report=term-missing
alembic upgrade head
alembic downgrade base
alembic upgrade head
uvicorn app.main:app --reload
```

**Frontend** (from `frontend/`):
```
npm run lint
npx tsc --noEmit
npm test
npm run build
npm run gen:types
```

**Database up/down** (from repo root):
```
docker compose up -d
docker compose ps
docker compose down
```

**Hygiene gates** (Claude will ask for these at phase ends):
```
git ls-files | findstr /i ".env"           # Windows;  macOS/Linux: git ls-files | grep -i "\.env"
pip-audit
npm audit
```

### 10.1 Real-server smoke test (added v1.3)

Always from `backend\` with the venv active (`.\.venv\Scripts\Activate.ps1`). Terminal 1 runs the server and stays open; Terminal 2 runs `curl.exe`. If Terminal 1 is closed, curl says "Could not connect to server" (not a bug).
```
uvicorn app.main:app --port 8000
```
Terminal 2 (use `-s` to hide the progress meter):
```
curl.exe -s -i --max-time 20 http://127.0.0.1:8000/api/v1/health
curl.exe -s -i --max-time 20 http://127.0.0.1:8000/api/v1/health/ready
curl.exe -s -i --max-time 20 http://127.0.0.1:8000/nope
curl.exe -s -i --max-time 20 -X POST http://127.0.0.1:8000/api/v1/health
```
Expected: 200, 503 `SERVICE_UNAVAILABLE` (no database) within about 7 s, 404 `NOT_FOUND`, 405 `METHOD_NOT_ALLOWED` with an `allow` header; exactly one `x-request-id` per response, equal to the body `request_id`. Missing-env check: stop the server, `Rename-Item .env .env.bak`, start `uvicorn` (it must refuse to start and name the missing variables), `Rename-Item .env.bak .env`, `Test-Path .env`. Without a local database run tests with `pytest -q -m "not db"`; the `db` tests run in CI. Docker is optional for the Operator (decision 27 Nov 2026); decide before Step 1.3 (migrations) whether to install PostgreSQL natively or use Docker, because CI-only feedback is slow for migration work.

---

---

## 11. SESSION HANDOFF PROTOCOL (new chat or context lost)

1. Open a new Claude chat and attach: `IMPLEMENTATION_PLAN.md`, `WHITEPAPER_v2.md` (or the PDF once regenerated), `ARCHITECTURAL_ALIGNMENT_RECORD.md` and the latest `PROGRESS.md` (use the copy in the Operator's resources folder if it is newer than `docs/PROGRESS.md`), plus any handoff prompt files named in `PROGRESS.md` Section 12.
2. Paste this message:
   > "Resume as the Rāhbar Architect/QA Gatekeeper. Read the attached plan, whitepaper and PROGRESS.md. Tell me the current step, last verified commit and the exact next action. Do not start anything before confirming."
3. Claude confirms state; if `PROGRESS.md` and your memory differ, ask Kiro to run `git log --oneline -15` and `git status` and paste them.

`docs/PROGRESS.md` is the single source of truth; chat history is not.

---

## 12. RELEASE 1 ACCEPTANCE CHECKLIST

**Functional**
- [ ] Register/login with Firebase; `/auth/sync` creates user; logout/login works.
- [ ] Onboarding saves 6 inputs; surplus, reserve, ratio, liquidity priority correct for 3 worked examples (incl. zero expenses and negative surplus).
- [ ] Gold card shows PKR/tola and /10g, change windows, Last Updated; fallback demonstrated by disabling the provider key.
- [ ] Gold chat answers in 4 sections with server-built citations; refuses crypto/forex/interest/futures/margin; counsels patience on panic/FOMO prompts; refuses to forecast; says "no verified source" for unknown topics.
- [ ] Log purchase in tola, gram and 10 g; P/L matches hand calculation; delete works; summary updates.
- [ ] Prompt-injection attempts do not change behaviour.

**Quality**
- [ ] CI green on `dev` and `main`; coverage gates met; Playwright E2E passes.
- [ ] `pip-audit`/`npm audit`: no unresolved high/critical.
- [ ] No secrets in Git history (`git log -p` secret scan by Claude's checklist).
- [ ] README works from a clean clone on the operator's OS.
- [ ] All docs current; Known Issues reviewed.

**Shariah governance**
- [ ] Corpus reviewed by the qualified reviewer (M8) **or** UI/report clearly states "draft, not Shariah-certified".
- [ ] Every response carries the educational disclaimer and the indicative-price disclosure.

---

## 13. SHARIAH CORPUS DRAFTING PROTOCOL (Step 2.5)

1. Claude reads the public English text of AAOIFI Shari'ah Standard No. 57 (hosted by the World Gold Council) and any other sources listed in `CORPUS_SOURCES.md`.
2. Claude drafts chunks in **original wording**: one ruling or concept per chunk, 80–600 tokens, with `standard_reference` (section) and `review_status: DRAFT`.
3. Claude marks every point it cannot verify from the source as `NEEDS_VERIFICATION` instead of stating it.
4. Operator hands the file to the reviewer (M8). Reviewer edits/approves; statuses updated; Kiro re-ingests.
5. The advisor must never present anything beyond the corpus as a ruling.

---

## 14. KNOWN RISKS TO WATCH (Claude monitors)

| Risk | Early-warning sign | Action |
|---|---|---|
| Provider free-plan quota exhausted | Many `HISTORY_FALLBACK` sources | Raise TTL, switch provider, use Mock for demos |
| Embedding download/memory problems | Slow or failing install | Use API-based `EmbeddingAdapter` |
| Library version drift | Install/test failures after update | Pin exact versions; record ADR |
| Kiro scope creep | Unrequested files in STEP REPORT | Revert and re-prompt with tighter DO NOT list |
| Silent calculation errors | P/L differs from hand calculation | P0 bug protocol |

---

## 15. START HERE

1. Complete **M0–M3** now (OS, installs, GitHub repo, Git identities). M4–M7 can wait until their steps.
2. Keep this file and the whitepaper `.md` ready. In Step 1.1, after Kiro creates the repo skeleton, **you copy them into `docs/`** as `IMPLEMENTATION_PLAN.md` and `WHITEPAPER_v2.md` (Kiro cannot reach files outside the repo). Also keep the PDF in `docs/` for humans.
3. Tell Claude: **"Plan accepted, OS = <your OS>, begin Step 1.1."**

---

## 16. CHANGE LOG

| Plan version | Date | Change | Requested by |
|---|---|---|---|
| 1.0 | 22 Nov 2026 | Initial plan aligned to Whitepaper v2.0 (Release 1 Gold Vertical Slice). | Operator |
| 1.1 | 24 Nov 2026 | Aligned to Whitepaper v2.1 and Alignment Record v1.1: Python 3.12 pinned; layering clarified, no success envelope; hygiene rules §5.9; enforced coverage commands; squash/merge rules and two-developer rules; Step 1.2, 1.3, 1.5, 1.6 deliverables updated; PROGRESS template replaced by pointer to live file (closes C-001, C-002). | Operator |
| 1.2 | 24 Nov 2026 | Added §1.1 (three accounts on one machine, step owners, Squash-merge authorship rule). Decisions closed: `mypy` not added now; FX provider deferred to Step 2.2; `main` protection attempted, otherwise discipline. | Operator |
| 1.3 | 27 Nov 2026 | Aligned to Whitepaper v2.2 and Alignment Record v1.2. Owner changes allowed and recorded (first use: Step 1.2 from Amna Lodhi's account); §1.2 command helper; Step 1.2 health paths `/api/v1/...`, 503 `SERVICE_UNAVAILABLE` within about 7 s, `db` marker and real-server smoke test in the acceptance criteria; bug-fix rules 6 and 7; §10.1 real-server smoke test; handoff protocol mentions the newest PROGRESS copy; Precedence no longer names a Whitepaper version. | Operator |
