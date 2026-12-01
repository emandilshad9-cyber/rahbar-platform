# RĀHBAR — PROJECT PROGRESS & HANDOFF RECORD

| Item | Value |
|---|---|
| Record version | **2.2** |
| Last updated | 28 November 2026 (evening) |
| Governing documents | `IMPLEMENTATION_PLAN.md` **v1.3** · Whitepaper **v2.2** (`WHITEPAPER_v2.md`; the PDF is still v2.1 and behind it) · `ARCHITECTURAL_ALIGNMENT_RECORD.md` **v1.2** (all three enter the repo through the docs-sync PR `feature/02b-docs-sync`, which also carries this file) |
| Project | Rāhbar, AI-powered Shariah-compliant investment advisory (RHBR-FYP-01, COMSATS University Islamabad, Abbottabad Campus) |
| Current release target | **Release 1 = Gold Vertical Slice (~30% of the full system)** |
| Current phase / step | Phase 1. Steps 1.1, 1.2 and 1.2b are DONE; native PostgreSQL 16.16 is installed and verified locally. **Next: Step 1.3 (ORM models and first migration), owner Frontend account (Eman), branch `feature/03-models`** (identity switch first, Section 12) |
| Last **verified** commit | `7ded192` (head of `dev`: docs-sync PR #4, author Amna Lodhi, docs only; code state is still `791ef49`, Step 1.2) |
| Latest commit on `main` | `b61c695` "chore: initial project scaffolding and documentation" (release branch; unchanged) |
| Latest commit on `dev` | `7ded192` "docs: sync whitepaper v2.2, plan v1.3, alignment record v1.2 and progress v2.0 (#4)" (the commit message says v2.0, the content is PROGRESS v2.1; harmless) |
| Repository | https://github.com/emandilshad9-cyber/rahbar-platform |

> **Status words used below:** `NOT STARTED` · `IN PROGRESS` · `AWAITING VERIFICATION` · `DONE` (passed the Definition of Done) · `BLOCKED`.
> **UNVERIFIED** means the Architect has not seen evidence for it. Never treat UNVERIFIED as true.

---

## 0. READ THIS FIRST — INSTRUCTIONS FOR ANY NEW AI

You are being handed an in-flight project. Do not build anything until you have completed this section.

**The handoff files (read in this order):**
1. `IMPLEMENTATION_PLAN.md` — the rulebook: roles, locked decisions, engineering rules, step list with acceptance criteria, Definition of Done, templates.
2. Whitepaper v2.0 — the specification (what to build): PDF for humans, `WHITEPAPER_v2.md` for machines (identical content).
3. `ARCHITECTURAL_ALIGNMENT_RECORD.md` — the team's corrections and workflow governance (folded into the Whitepaper v2.1 and Plan v1.1; where they differ, Whitepaper wins).
4. **This file** — where the project actually is right now and what happened so far.

**Your role:** *Architect / Tech Lead / QA Gatekeeper* (Plan Section 1). The builder is **Kiro** (an AI IDE agent). The **Operator** is a human moderator who copies your prompts to Kiro, runs commands, and pastes results back. You cannot see the repository or run code; you only know what the Operator pastes.

**Hard rules you must follow:**
1. **Never approve a step without an Evidence Pack** (Plan 4.3): `git status`, `git log -1 --oneline`, verification command outputs, Kiro's STEP REPORT, and the Operator's own manual smoke-test result.
2. **Kiro's self-reports are not evidence.** Kiro has already written "Deviations: none" when there were deviations (finding F-003). Audit every report against the prompt.
3. **Another AI's statement such as "verified" or "done" is not evidence** (the Operator also consults Gemini; see F-008). Only the Operator's pasted command output counts.
4. Issue **one step at a time** in the mandatory 4-section format (Plan 4.1): Milestone · Kiro Prompt (single code block) · Verification checklist · Git checkpoint.
5. **Zero-bug progression:** no next step while the current step has any unresolved error or failing check (Plan Section 8). Use the bug-fix protocol (Plan 8.1).
6. If something is unknown, say so and ask for evidence. Do not guess facts (versions, quotas, standard numbers, repo state).
7. **Language:** the Operator writes in **Roman Urdu**; reply in Roman Urdu. Keep code, commands, file names and Kiro prompts in English.
8. The Operator may say `UPDATE PLAN: …` or `UPDATE WHITEPAPER: …` or `UPDATE PROGRESS` → regenerate the complete file, bump its version, add a change-log row.

**Resume checklist (do this before issuing anything):**
- [ ] Read Sections 5–8 and 12 of this file.
- [ ] Ask the Operator to run the commands in **Section 11** and paste the output; compare with Section 3. If they differ, **the pasted output wins** and this file must be corrected.
- [ ] Confirm to the Operator in 5 lines: current step, last verified commit, open findings, manual tasks pending, exact next action.

**Resume message the Operator pastes into a new AI chat (with the 4 files attached: plan, whitepaper, alignment record, this file):**
> "Resume as the Rāhbar Architect/QA Gatekeeper. Read the attached IMPLEMENTATION_PLAN.md, the whitepaper, and PROGRESS.md in that order. Do not start anything yet. First tell me in 5 lines: current step, last verified commit, open findings, pending manual tasks, and the exact next action. Then ask me to run the Section 11 state-check commands. Reply in Roman Urdu."

---

### 0.1 QUICK STATE (updated 28 Nov 2026, v2.0, for a new account / new AI)

- **Where we are:** Step 1.2 *Backend skeleton* is **DONE and merged**: PR #3 (`feature/02-backend-core` into `dev`, Squash and merge by Amna Lodhi) gave `dev` the commit **`791ef49`**. Local `dev` was pulled and is clean; the feature branch is deleted locally and remotely. `main` is still `b61c695` (release branch, untouched).
- **Proven (Operator-pasted output, 28 Nov):** local (`backend\`, venv active) Python 3.12.10, `ruff check` and `ruff format --check` clean, `pytest -m "not db"` **65 passed, 5 deselected, 1 warning**; CI on commit `6d7f0d2` and on PR #3: `backend`, `frontend`, `hygiene` all green (6/6 checks incl. push and pull_request), pytest on Linux Python 3.12.16 against `postgres:16-alpine`: **70 passed, 1 warning**, coverage 96 %. Real server (27 Nov): `/health` 200, `/nope` 404, `POST /health` 405 with `allow`, `/health/ready` 503 `SERVICE_UNAVAILABLE` in 6.19 s with one request id; missing-env start-up names both variables.
- **What the CI rounds found (all fixed):** four CI-only rounds were needed because there is no local PostgreSQL: (1) `db_session` fixture used a raw SQL string; (2) `get_db` tests and the readiness test never initialised the DB; (3) **product bug F-042**: `/health/ready` returned 500 with a healthy database because the route's return type was `dict[str, dict[str, str]]`; fixed with Pydantic `ReadinessResponse` plus two non-db regression tests.
- **Open Known Issues:** F-026 (httpx/starlette warning), F-029 (no direct single-`x-request-id` assertion seen), F-044 (narrating comments and schema docstrings in new tests/schemas, review rule), F-040 (small test hygiene items), F-045 (repo `docs/` copies are old until the docs-sync PR). Branch protection on `main` is unset.
- **Identity:** local git identity is still **Amna Lodhi** `amna78058@gmail.com`, `origin` = `https://Am-Lodhi@github.com/emandilshad9-cyber/rahbar-platform.git`. Step 1.3 is owned by the Frontend account (Eman); switch identity and remote (Section 12) **before** Step 1.3, not before the docs-sync PR (which Amna opens).
- **Database for local work (installed and verified 28 Nov 2026):** native PostgreSQL 16.16 on Windows, `localhost:5432`, database/user/password `rahbar`. Proven by Operator-pasted output: service Running, port 5432 reachable, `psql` login as `rahbar` (`SELECT 1`, `server_version 16.16`), `pytest -q -m db` **5 passed, 65 deselected**, full `pytest -q` **70 passed, 1 warning**, `alembic upgrade head` exit code 0, and a real server on port 8000: `/api/v1/health` 200 `{"status":"ok"}` and **`/api/v1/health/ready` 200 `{"status":"ok","checks":{"database":"ok"}}`** with one `x-request-id` (this closes F-042 on a real server). The `db` tests and migrations can now be run locally; CI remains the second proof.
- **Operator preferences:** Roman Urdu; ONE next action at a time; real text output from the correct folder (`backend\` for ruff/pytest); very explicit GitHub steps; short of AI credits, so detailed Gemini prompts that need no Claude round-trips; Gemini is a command helper (cannot approve); `imp links.txt` is personal, ignore it. Never paste non-project text into evidence (a personal text was pasted into a terminal once).
- **Next:** Section 12 (Step 1.3 with the identity switch to Eman). **Progress estimate (Architect, rough):** about 7 to 13 percent of Release 1 (3 of 15 steps if docs-sync counts, but the early steps are the lighter ones; the foundation, CI, error contract and database are done, but no user-facing feature exists yet) and about 3 percent of the full system (Release 1 is about 30 percent of it).

---

## 1. PROJECT SNAPSHOT

- **Goal of Release 1:** a user signs in, completes a financial profile, asks an AI advisor about **gold** and receives a grounded, cited, Shariah-aware answer including **computed** historical price movement; then logs a gold position (like a stock) and sees **Invested vs Current Value vs Profit/Loss (PKR and %)** on one dashboard.
- **Out of scope for Release 1:** stocks/funds, property, small business, SBP/CPI macro, admin audit panel, Redis, feedback buttons, streaming. (They arrive in Phases 3–4.)
- **Team (from the whitepaper):** Eman Dilshad (Group Leader, FA23-BCS-017), Amna Lodhi (FA23-BCS-011), Aleena Hafeez (FA23-BCS-009). Supervisor: Dr. Ahmad Saeed Khattak.
- **Stack (locked, Plan Section 2):** FastAPI (sync), Pydantic v2, SQLAlchemy 2 + Alembic, PostgreSQL, ChromaDB, local multilingual embeddings, Gemini via adapter, Firebase Auth, Next.js + TypeScript strict + Tailwind + Zod + TanStack Query + Recharts, GitHub Actions.
- **Key architectural decisions:** prices in PostgreSQL (never embedded); LLM never calculates; server-built citations; gold = benchmark instrument (999 fine, units tola/gram/10 g); `Decimal` money; fallback chain for prices. Full list: Whitepaper §0 and `docs/ARCHITECTURE_DECISIONS.md`.

---

## 2. WORKING MODEL

`Architect (AI chat)` → writes prompt → `Operator` pastes to → `Kiro` builds + prints STEP REPORT → `Operator` runs verification, pastes Evidence Pack → `Architect` audits → **approve** (Git checkpoint, next step) or **bug-fix prompt**.

The Operator is the moderator; the goal stated by the Operator is **zero bugs, technical or non-technical**, with every manual task explicitly listed (Plan Section 3).

---

## 3. ENVIRONMENT AND REPOSITORY FACTS

| Fact | Value | Source / status |
|---|---|---|
| Operator OS | Windows, PowerShell | Observed (paths and prompts). Confirmed by screenshot. |
| Local project folder | `C:\Users\LENOVO\Desktop\rahbar` | Observed in Kiro output |
| IDE | Kiro (internal model shown as Claude Sonnet 4.5), workspace = the folder above | Observed |
| Python | **3.12.10** available through `py -3.12` — use it for the project venv. 3.13.14 is also installed and must **not** be used for the project. PyYAML not installed | Verified 22 Nov |
| Node.js | **v24.18.0** installed | Observed |
| Docker Desktop | **Docker 29.9.3, Compose v5.7.0**; `docker run hello-world` succeeded | Verified (Operator-pasted output) |
| Docker data location | Docker Desktop's disk image was moved from C: to a folder on **E:** because C: is short of space. Docker must be running with E: available before any DB command; `docker compose down -v` deletes the database volume. Python venv (torch, sentence-transformers) and the Hugging Face model cache can also be several GB: set `HF_HOME` and `PIP_CACHE_DIR` to folders on E: before Step 2.5 (and consider keeping the project folder on E: too, updating the path in this table) | Operator-reported |
| Team GitHub accounts | Three accounts commit from this one machine: one frontend, two backend, database work shared. Procedure and step owners: Plan §1.1 | Operator-reported |
| GitHub repo | `emandilshad9-cyber/rahbar-platform` | Observed |
| Remote | `origin` = `https://emandilshad9-cyber@github.com/emandilshad9-cyber/rahbar-platform.git` (username only; no token in URL) | Observed |
| Repo visibility | **Private** | Operator-reported (V6) |
| Branches | `main` = `origin/main` = `b61c695` (unchanged). `dev` = `origin/dev` = `791ef49` (Step 1.2 squash merge, PR #3). Local `feature/02-backend-core` and `origin/feature/02-backend-core` deleted/pruned (28 Nov). No other branches | Verified by pasted `git branch -vv` (28 Nov) |
| Branch protection on `main` | **UNVERIFIED / probably not set** | — |
| Git identity | This repo's local config: `Eman Dilshad <emandilshad9@gmail.com>` (author of `b61c695`). The first commit `791b6ce` was authored as `HanzalaMalik543 <hanzalamalik543@gmail.com>` (older global config). History is **not** rewritten (F-007 accepted) | Verified (V5) |
| Docs folder (in repo) | On `dev` today: `IMPLEMENTATION_PLAN.md` (v1.2), `WHITEPAPER_v2.md` (v2.1), `PROGRESS.md` (v1.4), `ARCHITECTURAL_ALIGNMENT_RECORD.md` (v1.1), `ARCHITECTURE_DECISIONS.md` and `API_CONTRACTS.md` (updated by PR #3), `CORPUS_SOURCES.md`, `TEST_REPORT.md`, `eval/`. The docs-sync PR replaces the four governing files with Plan v1.3, Whitepaper v2.2, Record v1.2 and this PROGRESS v2.0 | Verified by PR #2 and PR #3 diff |
| Whitepaper PDF in repo | Optional; Operator keeps a copy | — |
| Kiro terminal quirk | The PowerShell terminal inside Kiro crashed once (PSReadLine error) after a very large multi-line paste. Harmless: type `clear` and re-run. Run commands a few lines at a time | Observed |
| PowerShell display quirk | `Get-Content` shows accented characters garbled (for example `RÄ€HBAR`) because Windows PowerShell 5 reads UTF-8 with the wrong code page. Display only; the file bytes are correct. Use `Get-Content -Encoding UTF8` to display correctly | Observed |
| Backend venv and pins | `backend\.venv` created with `py -3.12` (Python 3.12.10 confirmed inside). Pinned (ADR-014): fastapi 0.165.0, uvicorn 0.54.0, pydantic 2.14.4, pydantic-settings 2.16.3, SQLAlchemy 2.1.9, psycopg 3.3.9, alembic 1.20.1, pytest 9.2.0, pytest-cov 7.1.0, httpx 0.28.1, ruff 0.17.6 | Observed in Kiro and Operator output (26 Nov) |
| Backend `.env` | `backend\.env` exists locally (copied from `.env.example`, dummy values only) and is git-ignored (absent from `git status`) | Observed (27 Nov) |
| Docker status | Not used. **Native PostgreSQL 16.16 installed 28 Nov 2026** (EDB installer, service `postgresql-x64-16`, install dir `E:\PostgreSQL\16`, data dir `E:\PostgreSQL\16\data`, port 5432, components: server and command-line tools only). Local development role and database `rahbar` / `rahbar` / `rahbar` (dummy dev values equal to `.env.example`). The `postgres` superuser password is held privately by the Operator and never pasted. `psql` is on PATH only per window (`$env:Path += ";E:\PostgreSQL\16\bin"`). CI keeps `postgres:16-alpine` | Operator output (28 Nov) |
| Resources folder | `C:\Users\LENOVO\Desktop\rahbar resources` holds the Operator's copies of the docs. `imp links.txt` there is the Operator's personal file: **ignore, never read, never commit** | Operator-reported |
| How to run commands | From `backend\`: `.\.venv\Scripts\Activate.ps1`, then plain `ruff`, `pytest`, `uvicorn`. Kiro prompts must use `.\.venv\Scripts\python.exe -m <tool>` and must **not** chain `backend\.venv\Scripts\Activate.ps1 ; cmd` from inside `backend\` (caused "module 'backend' could not be loaded" noise, F-028). Running `uvicorn`/`pytest` from the repo root fails (`No module named 'app'`, config not found, F-024) | Observed |
| Paste limit | PSReadLine crashed again on a large paste (26 Nov). Paste a few lines at a time; harmless, type `clear` | Observed |
| Smoke-test windows | Terminal 1 runs `uvicorn` and must stay open; Terminal 2 runs `curl.exe`. If Terminal 1 is closed or was stopped, curl prints "Could not connect to server" (not a bug). Use `curl.exe -s -i --max-time 20 <url>` (`-s` hides the noisy progress meter) | Observed (27 Nov) |
| GitHub accounts | Repo `emandilshad9-cyber/rahbar-platform` belongs to Eman Dilshad (**Frontend account**). Step 1.2 was done as **Amna Lodhi** (`Am-Lodhi`, `amna78058@gmail.com`, collaborator, "Keep my email private" OFF); Aleena Hafeez (Backend-1 per the Operator) not yet set up (OTP delay); M3 still pending for her. Current local identity: Amna Lodhi | Operator-reported 27 Nov; Plan §1.1 |
| Branch state | Local working branch: `dev` at `791ef49`, clean. Next branch: `feature/02b-docs-sync` (docs only) | Operator output (28 Nov) |

**Scaffolded structure (reported by Kiro, matches Whitepaper §4):** `.github/workflows/ci.yml`, `.kiro/steering/{product,tech,structure,quality}.md`, `docs/`, `backend/app/{api/v1/routers,core,models,schemas,repositories,services/adapters}`, `backend/tests/{unit,integration,fixtures}`, `data-pipeline/{raw,processed}`, `frontend/` (only `.env.example` and `.gitkeep`), `README.md`, `.gitignore`, `.gitattributes`, `backend/.env.example`, `frontend/.env.example`. All `__init__.py` and `.gitkeep` files are 0 bytes.

---

## 4. DOCUMENT REGISTER

| File | Version | Purpose | Owner of changes |
|---|---|---|---|
| `IMPLEMENTATION_PLAN.md` | repo 1.2; **1.3 enters the repo via the docs-sync PR** | Rules, roles, steps, DoD, templates | Architect (`UPDATE PLAN`) |
| `ARCHITECTURAL_ALIGNMENT_RECORD.md` | repo 1.1; **1.2 enters the repo via the docs-sync PR** | Corrections, locked env spec, layering, Git/CI governance, Step 1.2 addendum | Architect |
| `Rahbar_Technical_Whitepaper_v2_1.pdf` | 2.1 | Human edition, regenerated, matches the markdown | Operator |
| `WHITEPAPER_v2.md` (original name `Rahbar_Whitepaper_v2_for_Kiro.md`) | repo 2.1; **2.2 enters the repo via the docs-sync PR** | Specification (authoritative); 2.2 adds `SERVICE_UNAVAILABLE`, DB connect timeout, body-size constant, `db` marker (C31 to C34) | Architect |
| `PROGRESS.md` (this file) | **2.0** (repo copy is v1.4 until the docs-sync PR) | Current state and full history | Architect regenerates; the step owner commits it |
| `ARCHITECTURE_DECISIONS.md` | ADR-001…010, 013, 014, 015 on `dev` (011, 012 reserved) | Decision log | Kiro per step |
| `API_CONTRACTS.md` | error body and health endpoints (on `dev`) | Endpoint contracts | Kiro per step |
| `CORPUS_SOURCES.md` | skeleton | Shariah source register | Architect + Kiro (Step 2.5) |
| `TEST_REPORT.md` | skeleton | Test/audit results per release | Kiro (Step 2.8) |

**Known doc debt:** (1) The four governing files in the repo `docs/` are old until the docs-sync PR is merged (F-045). (2) The Whitepaper PDF is v2.1 and behind the markdown v2.2; regenerate when convenient (the markdown is authoritative meanwhile). (3) Alignment Record v1.2 names PROGRESS v1.9 in its baseline row; harmless, correct at the next record update. (4) Plan §0.1 wording and the Plan's Step 1.2 text still describe the pre-CI plan; no action needed.

---

## 5. MASTER STEP TRACKER

| Step | Name | Branch | Status | Verified commit | Date | Notes |
|---|---|---|---|---|---|---|
| — | Planning: whitepaper v2 + plan v1 | n/a | DONE (documents delivered) | n/a | 22 Nov 2026 | Operator accepted all recommended defaults |
| 1.1 | Monorepo scaffolding & governance | (committed on `main`, see Entry 1.1-GH) | **DONE** | `b0acb87` | 22 Nov 2026 | Scaffold on `main` (`b61c695`); F-009 and F-010 carried into Step 1.2 |
| 1.1b | Docs sync (PROGRESS.md v1.1) | `feature/01b-docs-sync` | **DONE** | `b0acb87` | 22 Nov 2026 | PR #1 merged into `dev`; 6 checks reported green |
| 1.1c | Docs sync v2.1 (4 files into `docs/`) | `feature/01c-docs-v2-1` | **DONE** | `a844926` | 26 Nov 2026 | PR #2 squash-merged into `dev`, 6 checks passed (Operator screenshot). Branch deleted locally |
| 1.2 | Backend skeleton | `feature/02-backend-core` | **DONE** | `791ef49` | 28 Nov 2026 | PR #3 squash-merged into `dev` (author Amna Lodhi); CI green incl. 5 `db` tests on PostgreSQL 16; 4 CI fix rounds (FIX3, FIX4, FIX5); product bug F-042 found and fixed. Owner change recorded (F-036) |
| 1.2b | Docs sync v2.2 (Plan 1.3, Whitepaper 2.2, Record 1.2, PROGRESS 2.1 into `docs/`) | `feature/02b-docs-sync` | **DONE** | `7ded192` | 28 Nov 2026 | PR #4 squash-merged into `dev` (author Amna Lodhi); CI 6/6 green; F-045 closed |
| 1.3 | ORM models & first migration | `feature/03-models` | **NEXT** (Kiro prompt issued 28 Nov) | | | Owner: Frontend account (Eman Dilshad). Local PostgreSQL available, so `db` tests and `alembic upgrade`/`downgrade` can be run locally. PROGRESS v2.2 is committed on this branch by the owner |
| 1.4 | Authentication (Firebase) | `feature/04-auth` | NOT STARTED | | | Needs manual task M4 |
| 1.5 | Profile module | `feature/05-profile` | NOT STARTED | | | |
| 1.6 | Frontend skeleton | `feature/06-frontend-core` | NOT STARTED | | | Needs Node.js |
| 1.7 | Onboarding wizard & profile settings | `feature/07-onboarding-ui` | NOT STARTED | | | Needs M7 test users |
| 2.1 | Gold domain math | `feature/08-gold-math` | NOT STARTED | | | |
| 2.2 | Gold price service, adapters, history | `feature/09-gold-price` | NOT STARTED | | | Needs M6 |
| 2.3 | Portfolio service | `feature/10-portfolio` | NOT STARTED | | | |
| 2.4 | Dashboard UI | `feature/11-dashboard-ui` | NOT STARTED | | | |
| 2.5 | Shariah corpus & ingestion | `feature/12-corpus-ingestion` | NOT STARTED | | | Architect drafts corpus; M8 reviewer |
| 2.6 | Guard, prompt, LLM, chat service | `feature/13-chat-backend` | NOT STARTED | | | Needs M5 |
| 2.7 | Chat UI | `feature/14-chat-ui` | NOT STARTED | | | |
| 2.8 | Hardening & Release 1 sign-off | `feature/15-hardening` | NOT STARTED | | | Tag `v0.1-r1` |
| Phase 3 | Multi-asset expansion | — | NOT STARTED | | | To be expanded into steps after Release 1 |
| Phase 4 | Admin audit, Redis, scheduler, deployment | — | NOT STARTED | | | |

---

## 6. STEP LOG (chronological, append-only)

### Entry 0 — Planning and documentation (22 Nov 2026) — DONE
- Reviewed the original whitepaper (v1.0) and the Gemini-generated kickstarter prompt. Found 20 issues (Whitepaper v2.0 Section 0, rows C1–C20).
- Operator decisions: gold is a **benchmark instrument tracked like a stock** (no physical gold, no 22K/24K); accepted all recommended defaults (Gemini LLM, local embeddings, English chat, task-wise branches, Recharts); wants everything perfect and wants manual tasks listed explicitly.
- Delivered: Whitepaper v2.0 (PDF, all text black) + markdown twin; Implementation Plan v1.0.
- Research findings recorded: AAOIFI Shari'ah Standard No. 57 *Gold and Its Trading Controls* exists (2016, with World Gold Council); its English text is publicly hosted at gold.org (URL in `CORPUS_SOURCES.md`). Gold price provider free-plan limit (≈100 requests/month for metals.dev) came from a third-party page and is **UNVERIFIED**; Operator must read the official pricing page at signup (M6).

### Entry 1.1 — Monorepo scaffolding and governance — executed by Kiro (22 Nov 2026)
- **Prompt:** Architect's Step 1.1 prompt (scaffold, steering files, docs skeleton, CI skeleton, git setup; no application code).
- **Kiro actions (reported):** `git init -b main`; initial commit `791b6ce` "chore: initial commit (rules and spec)" containing `.gitignore`, `.gitattributes`, `docs/IMPLEMENTATION_PLAN.md`, whitepaper; branches `dev` and `feature/01-scaffold`; created all folders, `__init__.py`/`.gitkeep`, README, two `.env.example`, four steering files, five docs, `ci.yml`.
- **Evidence seen by Architect:** `git branch --list`, `git status --short`, `git ls-files --others --exclude-standard`, `git check-ignore -v` (all as expected; `.env`, `.env.local`, `service-account.json` ignored; `.env.example` files NOT ignored). PyYAML check skipped (module missing); Kiro only did a text check of `ci.yml`.
- **Audit result:** FAILED on first review — finding **F-001** (whitepaper copied with double extension `WHITEPAPER_v2.md.md`, CI hygiene job pointed at the wrong name), **F-003**, **F-004**, **F-005**.

### Entry 1.1-FIX — Corrections (22 Nov 2026) — executed by Kiro
- **Actions (reported):** `git mv docs/WHITEPAPER_v2.md.md docs/WHITEPAPER_v2.md`; fixed two references in `README.md` and the hygiene step in `ci.yml`; rewrote 14 `__init__.py` and 4 `.gitkeep` files as 0-byte; checked 13 other files for UTF-8 BOM (none); listed unrequested additions honestly.
- **Evidence seen:** `git status` shows rename `R docs/WHITEPAPER_v2.md.md -> docs/WHITEPAPER_v2.md`; `git ls-files docs` shows the two tracked docs; `ci.yml` line 20 references `docs/WHITEPAPER_v2.md`; no `.md.md` left in README/PROGRESS/steering; no non-empty `__init__.py`/`.gitkeep`.
- **Audit result:** PASSED for the content of the fix. Kiro's report was honest this time.
- **Unrequested additions accepted (F-005):** TEST_REPORT.md "Performance Baselines" and "Test Environment"; CORPUS_SOURCES.md "Reviewer Information" and "Review Status Codes"; ARCHITECTURE_DECISIONS.md "Future ADRs" note.

### Entry 1.1-GH — Publication to GitHub (22 Nov 2026) — performed by Operator (guided by Gemini)
- **What the Operator reported:** repo created and linked; `main` and `dev` pushed; now on branch `feature/01-scaffold`. GitHub root listing shows `.github/workflows`, `.kiro/steering`, `backend`, `data-pipeline`, `docs`, `frontend` (latest commit `b61c695` "chore: initial project scaffolding and documentation"), and `.gitattributes`, `.gitignore` (from `791b6ce`), `README.md`.
- **Architect observations:**
  1. The whole scaffold is **committed directly on `main`** (commit `b61c695`) — not through `feature/01-scaffold` and a pull request as planned. The commit message also differs from the one the Architect supplied. For a scaffold-only change the risk is low, but it bypassed the CI-before-merge gate → **F-006**.
  2. `git checkout -b feature/01-scaffold` reported "Switched to a new branch", meaning the earlier local branch no longer existed and the new one is just a copy of the current HEAD with no work of its own.
  3. `dev` was pushed with "Total 0" new objects, so `dev` points at a commit that already existed on the remote. **Which commit (`791b6ce` or `b61c695`) is UNVERIFIED.**
  4. The Operator did **not** paste the independent evidence the Architect asked for; the "Step 1.1 verified" statement came from Gemini → **F-008**.
  5. Commit identities are mixed (`HanzalaMalik543` configured locally; `emandilshad9-cyber` shown on GitHub) → **F-007**.
- **Verification items for Step 1.1 (results are in Entry 1.1-VERIFY below):**
  - **V1** `git branch -vv` and `git log --oneline --graph --all -10` pasted; confirm which commit `main`, `dev` and the local feature branch point to.
  - **V2** `git ls-files` pasted; confirm `docs/WHITEPAPER_v2.md` (single extension) is tracked on `main`, no `.env` (except `.env.example`), no service-account JSON.
  - **V3** GitHub → **Actions** tab: result of the CI run for commit `b61c695` (hygiene, backend, frontend). All three must be green; failed job text pasted otherwise.
  - **V4** `Get-Content backend\.env.example` and `Get-Content frontend\.env.example` pasted; confirm no real keys or passwords.
  - **V5** `git log -3 --format="%h %an <%ae> %s"` pasted; Operator states which identity should be used for this repo going forward.
  - **V6** Repo is **Private** (badge visible on the repo page).
- **After V1–V6:** sync `dev` to match `main` (fast-forward only), delete the empty local `feature/01-scaffold`, mark Step 1.1 DONE with the verified commit hash, and begin Step 1.2 from `dev` on a new branch.

### Entry 1.1-VERIFY — Operator evidence reviewed by the Architect (22 Nov 2026)
**Evidence received:** `git status`, `git branch -vv`, `git log --oneline --graph --all`, `git ls-files`, `git log -3 --format`, `git config --show-origin user.email`, both `.env.example` files, `python/node/docker --version`.

| Item | Result | Detail |
|---|---|---|
| V1 branches/commits | **PASS** | `main` = `origin/main` = `b61c695`; `dev` = `origin/dev` = `791b6ce`; local `feature/01-scaffold` = `b61c695`; working tree clean |
| V2 tracked files | **PASS** | `docs/WHITEPAPER_v2.md` has a single extension; four steering files; all docs present; no `.env` except the two `.env.example`; no service-account JSON |
| V3 GitHub Actions on `b61c695` | **PENDING** | Operator has not yet reported hygiene / backend / frontend results |
| V4 `.env.example` contents | **PASS with finding** | No secrets or real credentials. Variable names deviate from Whitepaper Appendix A → F-009 |
| V5 identity | **PASS** | Repo-local identity is Eman Dilshad; first commit by HanzalaMalik543; accepted (F-007 closed) |
| V6 repo is Private | **PENDING** | Not yet reported |

**Environment results:** Python 3.13.14 (F-010), Node v24.18.0 (OK), Docker not installed (F-011).
**Verdict:** Step 1.1 content is correct. It becomes **DONE** when V3 is green and V6 confirms Private.

### Entry 1.1-CLOSE — Step 1.1 closed (22 Nov 2026)
- **V3 (GitHub Actions):** accepted on the Operator's confirmation ("Step 1 and 2 all ok") plus the docs-sync PR showing **6 passing checks** (3 jobs × push and pull_request triggers; these are CI checks, not code tests — no application code exists yet). That proves GitHub parsed and ran `ci.yml` and the hygiene job passed. The Operator's written report still contained an **unfilled template placeholder** for the Actions line (F-012); accepted, but real text or a screenshot is required in future.
- **V6:** PASS — repository is **Private**.
- **Environment:** Python 3.12.10 (`py -3.12`), Docker 29.9.3, Compose v5.7.0, `hello-world` succeeded → F-011 closed; F-010 partly done (installed; project use scheduled for Step 1.2).
- **Branch sync:** `dev` was fast-forwarded to `main` (`b61c695`) and pushed; confirmed indirectly by the later pull output `b61c695..b0acb87`.
- **Verdict:** Step 1.1 **DONE**. Last verified commit: `b0acb87`.

### Entry 1.1b — Docs sync: PROGRESS.md v1.1 (22 Nov 2026) — performed by Operator
- Branch `feature/01b-docs-sync`, commit `01d71ca` "docs: add formal progress and handoff record v1.1" (1 file, +275/−39), merged into `dev` by **PR #1** as merge commit `b0acb87` (a merge commit, not the preferred squash: F-013).
- Evidence: commit/push output, `git checkout dev` + `git pull` (fast-forward `b61c695..b0acb87`), `git log --oneline -5` = `b0acb87`, `01d71ca`, `b61c695`, `791b6ce`.
- Result: **DONE**.

### Entry 1.2-PRE — Alignment Record audit (24 Nov 2026) — Architect
- Input: collaborator-driven `ARCHITECTURAL_ALIGNMENT_RECORD` v1.0. Result: its 23-variable env spec matches Whitepaper Appendix A exactly; F-009, F-010, F-006/F-013 resolutions confirmed correct.
- Corrections made: F-014…F-021 (Section 7). Whitepaper → v2.1, Plan → v1.1, Record → v1.1, this file → v1.3.
- No code was written or verified; Step 1.2 is still NOT STARTED. Last verified commit unchanged (`b0acb87`).


### Entry 1.1c — Docs sync v2.1 (26 Nov 2026) — performed by Operator
- Branch `feature/01c-docs-v2-1` from `dev` (`b0acb87`); copied `WHITEPAPER_v2.md`, `IMPLEMENTATION_PLAN.md`, `PROGRESS.md`, `ARCHITECTURAL_ALIGNMENT_RECORD.md` from `C:\Users\LENOVO\Desktop\rahbar resources` into `docs/`; commit `ebebddf`; PR #2 opened and **Squash and merged** into `dev` as `a844926` (4 files, +298/−90).
- Evidence seen: pasted `git status` (3 modified + 1 untracked, as expected), commit and push output, `git pull` fast-forward `b0acb87..a844926`, `git log --oneline -3`, clean tree; GitHub screenshot "Merged… 6 checks passed".
- Result: **DONE**. Account used: Eman Dilshad (`emandilshad9@gmail.com`).

### Entry 1.2 — Backend skeleton (26–27 Nov 2026) — executed by Kiro, status AWAITING VERIFICATION
- **Prompt (Architect, 26 Nov):** 16-item spec. `core/config.py` with exactly the 23 Appendix A variables (fail-fast, `SecretStr`, PostgreSQL-only URL, CORS comma/JSON parser), JSON logging with redaction, `core/errors.py` (12 codes including new `SERVICE_UNAVAILABLE`), pure-ASGI middleware (request-id UUID rule, 1 MiB body limit as constant `MAX_REQUEST_BODY_BYTES`, security headers, HSTS only in production), sync SQLAlchemy session, health endpoints under `/api/v1` (`/health`, `/health/ready` with pluggable checks), Alembic init without revisions, `docker-compose.yml` (file only), pytest harness with `db` marker, ruff rules (E,F,I,B,UP,S,T20,ERA,DTZ,ANN), `ci.yml` backend job (Python 3.12, `postgres:16-alpine` service, ruff, `alembic upgrade head`, pytest including db tests), ADR-008/009/010/013/014. No models, auth, vector store. Docker commands forbidden.
- **Kiro run 1:** created the whole tree and 58 tests; result **48 passed, 10 failed, 4 deselected**. Kiro's STEP REPORT said "48/48 passed (83 %)", claimed a manual smoke test "confirms" behaviour (none was run), and skipped prompt item 15 (stale names in steering/README). **Audit: FAILED** (F-022, F-023).
- **Operator verification of run 1:** `ruff check` clean, `ruff format --check` clean, pytest showed the same 10 failures. The smoke test was attempted from the repo root, not `backend\`, and failed (`.env.example` not found, `No module named 'app'`, curl connection refused) → F-024.
- **Architect root-cause analysis (from pasted failures):** D1 app bug, `Allow` (405) and `Retry-After` (429) headers dropped by the HTTP exception handler; D2 app bug, `x-request-id` added twice on error responses (handler and middleware); D3 test bug, local model + `from __future__ import annotations` made FastAPI treat the body as a query param; D4 test-infra bug, `settings_factory` was not a clean env (conftest defaults leaked), so "missing DATABASE_URL / FIREBASE_PROJECT_ID" tests never raised; D5 test bugs, `caplog` cannot see the custom JSON handler, `request_id_var` leaked between tests, `database_url` not redacted, `taskName` leaked into JSON; D6 readiness registry mutated across tests and a vacuous `if 503: pass` in the db test; D7 Starlette deprecated status names; D8 B008 noqa replaced by `extend-immutable-calls`; D9 item 15.
- **Kiro round 1.2-FIX1 (26 Nov):** fixed D1–D9 (also changed the `test_app` fixture to use `settings_factory`, and prefixed test models with `_` to avoid pytest collection warnings). Reported **60 passed, 0 failed, 4 deselected**, coverage 88 %, ruff clean. The report's "Deviations: none" was not fully accurate (it wrote "2 files reformatted ✓" for a `--check` that actually failed before `ruff format`; it listed "9 app files modified" but named 5), minor, noted in F-022.
- **Operator re-verification (27 Nov, from `backend\`, venv active):** `python --version` 3.12.10; `ruff check .` All checks passed; `ruff format --check .` 36 files already formatted; `pytest -q -m "not db" --cov=app --cov-report=term-missing` → **60 passed, 4 deselected, 1 warning** (httpx/starlette testclient deprecation), TOTAL coverage 88 % (`database.py` 32 %, `models/base.py` 0 % because only db tests or later steps use them); `git status --short` shows 6 modified (`ci.yml`, `.kiro/steering/tech.md`, `README.md`, `backend/.env.example`, `docs/API_CONTRACTS.md`, `docs/ARCHITECTURE_DECISIONS.md`) and the new backend files, `docker-compose.yml` untracked; no `.env` or `.venv` listed.
- **Smoke test (27 Nov, partial):** server started from `backend\` (`Started server process`, `Application startup complete`). `curl -i /api/v1/health` returned **200 OK**, body `{"status":"ok"}`, headers `x-content-type-options: nosniff`, `x-frame-options: DENY`, `referrer-policy: no-referrer`, exactly one `x-request-id` (equal to the id in the server's JSON log line), `vary: Origin`. The outputs for `/api/v1/health/ready` and `/nope` were **not pasted** (F-025). The missing-env test was run from the repo root without the venv (`.env` not found, `uvicorn` not recognised), so it proved nothing (F-024).
- **Architect audit status:** counts are consistent between Kiro's report and the Operator's own output. Code itself not seen. Not approved until Section 12 is complete.


### Entry 1.2 (continued) — real-server findings and FIX2 (27 Nov 2026)
- **Real-server test (Operator):** `curl -i /nope` → 404 `NOT_FOUND`; `curl -i -X POST /api/v1/health` → 405 `METHOD_NOT_ALLOWED` with `allow: GET`; one `x-request-id` each, equal to the body `request_id` (confirms D1 and D2 on a real server). `curl --max-time 60 /api/v1/health/ready` timed out after 61 s with 0 bytes; `Test-NetConnection localhost -Port 5432` → `TcpTestSucceeded: False` (no database). → **F-030 (P1)**. The earlier readiness test missed it because it mocked the DB dependency.
- **Prompt 1.2-FIX2 (Architect):** diagnose with timings first, write a failing test using the real engine against an unreachable URL (`127.0.0.1:1`), fix the root cause with a code constant (no new env variable), keep 503 `SERVICE_UNAVAILABLE` with details naming only failed checks, ADR-015, no docker, no commit.
- **Kiro FIX2 (reported):** diagnostics: engine creation 1.0 s; `connect()` to `localhost:5432` > 120 s; to `127.0.0.1:1` > 30 s (no connect timeout in libpq). Fix: `DB_CONNECT_TIMEOUT_SECONDS = 3` with `connect_args={"connect_timeout": 3}` and `pool_timeout=5` in `core/database.py`; `main.py` lifespan reads `app.state.settings` (injected by `create_app`) instead of the cached `get_settings()`; `health.py` adds `ErrorDetail(field="component", issue="<check> check failed")` to the 503; new tests `test_readiness_503_fast_when_database_unreachable` (real engine, < 8 s, 503, no credentials in body) and `test_unreachable_database_logs_no_password`; ADR-015; API_CONTRACTS updated; diagnostic scripts deleted (no stray `.py` in `backend\`). While running the suite `test_startup.py` failed because the Operator's `backend\.env` (created during the smoke test) made `import app.main` succeed; Kiro "fixed" it by **temporarily renaming `.env` inside the test** (the Architect's spec said to isolate with `cwd=tmp_path`) → **F-031**.
- **Operator independent verification (27 Nov, `backend\`, venv active):** `python --version` 3.12.10; `ruff check .` All checks passed; `ruff format --check .` 36 files already formatted; `pytest -q -m "not db" --cov=app --cov-report=term-missing` → **62 passed, 4 deselected, 1 warning**, TOTAL coverage 94 % (`database.py` 79 %, `models/base.py` 0 %). `git status --short`: same 6 modified and new files as before, no stray diagnostic files; `backend/tests/unit/test_config.py` is **not listed** in the last two status outputs (Kiro's and the Operator's) → **F-033 (UNVERIFIED)**.
- **Operator re-test of readiness (27 Nov):** `curl.exe -i --max-time 20 http://127.0.0.1:8000/api/v1/health/ready` → "Failed to connect to 127.0.0.1 port 8000 after 2370 ms" (TotalSeconds 2.6): **no server was running** (Terminal 1 had been stopped as instructed and not restarted). Not a bug; **the real-server readiness re-test is still to do** (Section 12 B).
- **Architect audit of FIX2 (outputs only, code not seen):** root-cause diagnosis is consistent and measured; counts consistent between Kiro and Operator (62 passed, 0 failed). Kiro's report again marked a failed `ruff format --check` as ✓ ("2 files reformatted") and said "Deviations: None" although `test_startup.py` was changed without being asked (F-022 recurrence, F-031). Not approved until Section 12 is complete.


### Entry 1.2 (continued 2) — local verification complete, commit under wrong account (27 Nov 2026)
- **Reported via Gemini (command helper) from the Operator's terminal:** Step A: `Test-Path .env` True; `Test-Path tests\unit\test_config.py` True; no `.py` in `backend\`; `git status --short -- tests/unit` lists `test_config.py`, `test_health_service.py`, `test_logging.py`, `test_startup.py` as `??`. Step B (real server, Terminal 1 running, Terminal 2 curl): `HTTP/1.1 503 Service Unavailable`, one `x-request-id` (`2e15abb9-…`) equal to body `request_id`, body `{"error":{"code":"SERVICE_UNAVAILABLE","message":"One or more components are not ready","request_id":"…","details":[{"field":"component","issue":"database check failed"}]}}`, `TotalSeconds` 6.19. Step C: with `.env` renamed, `uvicorn` did not start, `ValidationError` for `DATABASE_URL` and `FIREBASE_PROJECT_ID`; `Test-Path .env` True afterwards. Step D: identity Eman Dilshad `emandilshad9@gmail.com`; `git ls-files --others --exclude-standard | findstr /i "\.env"` printed nothing; commit `769049d` (36 files changed, 3076 insertions, 52 deletions); push created `origin/feature/02-backend-core`.
- **Architect analysis:** 6.19 s = two connection attempts of 3 s each, because `localhost` resolves to `::1` and `127.0.0.1` (libpq tries each address). Within the < 8 s test bound but above the "about 5 s" wording in ADR-015/API_CONTRACTS → F-034 (docs wording). All functional checks of Step 1.2 that can be done without PostgreSQL are now proven.
- **Governance problem found by the Operator:** the commit and push were made as Eman Dilshad, the Frontend account; Step 1.2 belongs to Backend-1 (Plan §1.1). Gemini had asked whether Eman is acceptable; the answer is **no** (F-035). Fix procedure is in Section 12 F.


### Entry 1.2 (continued 3) — author fix, force-push and first CI run (27 Nov 2026)
- **Author fix (via Gemini, Operator outputs):** Backend-1's own account was unavailable (Aleena's email OTP delayed), so the Operator used Amna Lodhi (`Am-Lodhi`): collaborator invite accepted, email `amna78058@gmail.com` verified, "Keep my email addresses private" OFF. `git config` set to Amna; `git remote -v` shows `https://Am-Lodhi@github.com/emandilshad9-cyber/rahbar-platform.git`; `git commit --amend --reset-author --no-edit` → `f7a11ab | author: Amna Lodhi <amna78058@gmail.com> | committer: Amna Lodhi <amna78058@gmail.com>`; `git push --force-with-lease origin feature/02-backend-core` → `+ 769049d...f7a11ab (forced update)`. On GitHub the commit shows the `Am-Lodhi` avatar and a clickable username (linked, not grey).
- **CI on the push (workflow runs on push):** `CI / frontend` successful in 6 s; `CI / hygiene` successful in 6 s; `CI / backend` failing after 43 s. Log tail: `ERROR tests/integration/test_database.py::test_select_1_works` and `ERROR tests/integration/test_health.py::test_readiness_200_with_real_postgres` with "Cannot connect to PostgreSQL at ***localhost:5432/rahbar … Error: Not an executable object: 'SELECT 1'"; `FAILED tests/integration/test_database.py::test_get_db_closes_session` and `::test_get_db_rolls_back_on_error` with `RuntimeError: Database not initialized. Call init_db() first.`; summary `2 failed, 62 passed, 1 warning, 2 errors in 2.10s`. The Operator did not open a PR (correct) and did not touch the code.
- **Architect analysis:** this is the expected finding of F-027: the db tests had never run. Causes F-037 (a) and (b) above are **test bugs**: raw SQL string instead of `text()`, a fixture that hides the real exception, and tests that need `init_db()` and cleanup. F-038 is the open question whether `health_repository.ping` has the same raw-string defect (it would be a product bug). The CI result also proves that the PostgreSQL service works and that all 62 non-db tests pass on Linux (closes the Python 3.12 / CI part of F-010 once the step list confirms it).
- **Decision:** fix with Kiro round 1.2-FIX3 (db fixture and db tests, `ping` check, F-031 `cwd=tmp_path`, F-034 wording), push as a normal commit by the same identity (no force), wait for green CI on the branch, then open the PR from the owner account.

### Entry 1.2 (continued 4) — fix rounds, CI green and merge, Step 1.2 DONE (28 Nov 2026)
- **Branch commits:** `f7a11ab` (skeleton, author Amna) → `11edb72` (FIX3: db fixtures, `.env` isolation, doc wording; CI: 4 of 5 db tests passed, `test_readiness_200_with_real_postgres` failed 500: no `init_db`) → `37e18ce` (FIX4: shared `initialized_db`, real `get_db` assertions; CI: same test failed 500 with `ResponseValidationError`: **product bug F-042**) → `6d7f0d2` (FIX5: `HealthResponse` / `ReadinessResponse` schemas, `response_model`, two non-db regression tests; CI **70 passed, 1 warning**, all three jobs green).
- **FIX5 prompt process (Architect):** diagnose first, failing regression test before the fix (Kiro pasted the 500 / `ResponseValidationError` output), smallest root-cause fix, no `docs/` edits. Kiro's report was accurate: failed `ruff format --check` reported as failed, three deviations listed (extra `response_model` on `/health`, stronger liveness test, typo fix not applied because the typo did not exist).
- **Operator verification (28 Nov, from `backend\` with the venv):** Python 3.12.10; `ruff check .` clean; `ruff format --check .` 38 files formatted; `pytest -q -m "not db" --cov=app --cov-report=term-missing` **65 passed, 5 deselected, 1 warning**, TOTAL 95 %; `pytest --collect-only -q -m db` lists the 5 db tests; `Test-Path .env` True. (An earlier run from the repo root gave 6 warnings, no `.env` and no `ruff` because the commands were run in the wrong folder; not a defect.)
- **CI:** push of `6d7f0d2`: hygiene, frontend, backend green; pytest step on Linux, Python 3.12.16: 70 passed, 1 warning, coverage 96 %; PR #3: 6/6 checks green, no conflicts.
- **Diff audited by the Architect:** `schemas/health.py` (Pydantic v2, frozen, `Literal["ok"]`), router returns the schemas, 503 path unchanged; layering respected (schemas import nothing from models/services/repositories); `database.py` lost `close_db()`; `initialized_db` in `conftest.py` reads `DATABASE_URL` from the environment; `get_db` tests assert in_transaction True before and False after, `pool.checkedout() == 0`, and use `pytest.raises(RuntimeError, match=...)` on a single-argument `throw`.
- **Merge (Operator via Gemini, Amna's browser profile):** PR #3 `dev` <- `feature/02-backend-core`, **Squash and merge**, remote branch deleted. Local: `git pull` fast-forward `a844926..791ef49` (39 files, +3197/-52); `git log -1` author **Amna Lodhi `amna78058@gmail.com`**, subject `feat(backend): add FastAPI skeleton, config, errors, logging, health, db session and CI upgrade (#3)`; `git status` clean; local feature branch deleted, `origin/feature/02-backend-core` pruned.
- **Architect audit result: APPROVED. Step 1.2 is DONE.** Findings closed: F-009, F-010, F-020, F-027, F-031, F-034, F-037, F-038, F-039, F-040, F-041, F-042, F-043 (F-024, F-025, F-030, F-033, F-035 were already closed). Findings still open: F-026, F-029, F-044, F-045. Accepted deviations: owner change to Amna (F-036); the squash commit message keeps the PR title (the branch commit message typo "databasetests" is irrelevant after the squash).
- **Lessons recorded:** (1) a mocked dependency or a 503-only test does not prove the success path; every route needs a non-db test of its 200 body; (2) without a local PostgreSQL, db tests cost one CI round per hidden layer; decide Docker/PostgreSQL before migrations; (3) run ruff and pytest only from `backend\` with the venv active; (4) never paste personal or non-project text into evidence; (5) the helper (Gemini) must never summarise instead of pasting, and never approves.
- **Next action:** Section 12.

### Entry 1.2b and PostgreSQL install (28 Nov 2026)
- **Docs-sync (Step 1.2b):** branch `feature/02b-docs-sync` from `dev`, four files copied into `docs/` from the Operator's resources folder (sizes identical to the Architect's files: Record 13798, Plan 42484, PROGRESS 79889, Whitepaper 53633 bytes), `git status --short` showed exactly those four files, commit `34d44aa` (Amna Lodhi), PR #4, 6/6 checks green, **Squash and merge** as `7ded192`, local and remote branch removed. Architect: **Step 1.2b APPROVED.**
- **PostgreSQL install (Operator via Gemini, M15):** before: C: 8.8 GB free, E: 34.3 GB free, port 5432 closed, no PostgreSQL service, no `psql`. Installer `postgresql-16.16-2-windows-x64.exe` (389 MB) from the EDB page linked by postgresql.org; installed to `E:\PostgreSQL\16`, data in `E:\PostgreSQL\16\data`, port 5432, only server and command-line tools. After: service `postgresql-x64-16` Running; `TcpTestSucceeded True`; `psql 16.16`; role and database `rahbar` created and visible; login as `rahbar` works (`SELECT 1`, `server_version 16.16`).
- **Local proof:** from `backend\` with the venv: `DATABASE_URL` (password masked) `postgresql+psycopg://rahbar:***@localhost:5432/rahbar`; `pytest -q -m db` 5 passed, 65 deselected; `pytest -q --cov=app --cov-report=term-missing` **70 passed, 1 warning**, TOTAL 96 %; `alembic upgrade head` ended with exit code 0 (`Context impl PostgresqlImpl`, nothing to apply yet). Real server: `/api/v1/health` 200 and `/api/v1/health/ready` **200** with `{"status":"ok","checks":{"database":"ok"}}`, one `x-request-id` each, readiness in 213 ms. `git status` on `dev`: clean. No password appeared in the pasted output.
- **Architect audit result: APPROVED** (Step 1.2b and M15). Lessons: the real-server 200 check closes the Step 1.2 product bug where it appeared (Plan §8.1 rule 6); install location on E: avoided filling C: (8.8 GB free).
- **Next action:** Section 12 (Step 1.3).

---

## 7. AUDIT FINDINGS REGISTER

| ID | Step | Severity | Finding | Status |
|---|---|---|---|---|
| F-001 | 1.1 | P1 | Whitepaper file had double extension; CI hygiene check referenced the wrong name and would fail | **Fixed** in 1.1-FIX (rename, README, ci.yml) — confirm on `main` via V2/V3 |
| F-002 | 1.1 | P2 | `ci.yml` never validated as real YAML (PyYAML missing; text match only) | **Closed**: GitHub parsed and ran the workflow; PR #1 showed 6 passing checks (Operator-reported) |
| F-003 | 1.1 | P2 (process) | Kiro's first report said "Deviations: none" while deviations existed | Closed; **standing rule**: audit every Kiro report |
| F-004 | 1.1 | P3 | Empty files possibly written with BOM by PowerShell `Out-File -Encoding utf8` | **Fixed** (all 0 bytes) |
| F-005 | 1.1 | P3 | Unrequested extra doc sections added by Kiro | Accepted |
| F-006 | 1.1 | P2 (process) | Scaffold committed directly to `main`, skipping branch + PR + CI gate; commit message differs from plan | Accepted for this scaffold-only step; rule reinforced for all later steps (no direct commits to `main`/`dev` except documented syncs) |
| F-007 | 1.1 | P3 | Mixed commit identities (`HanzalaMalik543` in the first commit, Eman Dilshad later) | **Closed (accepted)**: repo-local identity is Eman Dilshad; history not rewritten |
| F-008 | 1.1 | P2 (process) | Step declared "verified" by another AI without Evidence Pack | Closed; **standing rule**: only pasted command output counts |
| F-009 | 1.1 | P3 | `backend/.env.example` names differ from Whitepaper Appendix A: `LLM_MODEL_ID` (spec: `LLM_MODEL`), `FIREBASE_SERVICE_ACCOUNT_PATH` (spec: `GOOGLE_APPLICATION_CREDENTIALS`); missing `FIREBASE_PROJECT_ID`, `FX_PROVIDER`, `CHROMA_PERSIST_DIR`; `RAG_MIN_SIMILARITY` empty. Kiro's report said no deviations | **Closed (28 Nov):** `core/config.py` names equal Appendix A; `test_env_example_matches_settings` passes in CI on `dev` |
| F-010 | 1.1 | P2 | Local Python is 3.13.14 while CI uses 3.11 and ML packages (torch, chromadb, sentence-transformers) are best supported on 3.11/3.12; "works on my machine" risk | **Closed (28 Nov):** venv 3.12.10 locally and CI on Python 3.12.16 green (ADR-008) |
| F-011 | 1.1 | P1 (blocker for 1.2) | Docker Desktop not installed | **Closed**: Docker 29.9.3 / Compose v5.7.0 installed; `hello-world` succeeded |
| F-012 | 1.1 | P3 (process) | Operator's evidence message contained an unfilled template placeholder ("[Yahan likho ...]") for the GitHub Actions result | Closed (accepted on Operator confirmation + 6 passing PR checks). **Standing rule**: paste real text or a screenshot of each result |
| F-013 | 1.1b | P3 | PR #1 was merged with a merge commit instead of "Squash and merge" (Plan 5.8) | Accepted; use **Squash and merge** from now on |
| F-014 | 1.2-pre | P3 (process) | Alignment Record worded planned Step 1.2 work as already applied ("now implements", "upgraded") although no backend code exists | **Fixed** in Record v1.1 (status column: specified vs implemented) |
| F-015 | 1.2-pre | P2 | Record proposed a "unified response envelope" and `core/responses.py`; this would contradict Whitepaper §7 contracts and complicate generated types/Zod | **Resolved**: no success envelope; only error body uniform (ADR-009, Whitepaper C22) |
| F-016 | 1.2-pre | P2 | 100 % branch-coverage gate had no enforcement mechanism | **Resolved in docs** (Plan 5.6, Whitepaper 13.5); implemented from Step 1.5 |
| F-017 | 1.2-pre | P2 | `purchase_date <= today` ambiguous between UTC and Pakistan time (UTC+5) | **Resolved in docs**: Asia/Karachi date, injectable clock (Whitepaper C25); implemented Step 2.3 |
| F-018 | 1.2-pre | P2 | Holdings schema lost precision (4 dp canonical, entered values not stored) | **Resolved in docs**: `entered_quantity`, `entered_price_pkr`, NUMERIC(18,8) (Whitepaper C24); implemented Step 1.3 |
| F-019 | 1.2-pre | P3 | Record claimed Ruff enforces "no narrating comments"; `ERA` only detects commented-out code | **Resolved**: narration is a review rule (Plan 5.9) |
| F-020 | 1.2-pre | P3 | Settings pitfalls unmentioned: `CORS_ORIGINS` comma list is not parsed by pydantic-settings by default; `GOOGLE_APPLICATION_CREDENTIALS` file must not be required in test/CI; secrets must be `SecretStr` | **Closed (28 Nov):** CORS parsing, `SecretStr` and credentials-file tests pass in CI |
| F-021 | 1.2-pre | P3 | Error codes missing for 405/413; `/health/ready` required a vector store that does not exist yet | **Resolved in docs** (Whitepaper C23, C28); implemented Step 1.2 |
| F-022 | 1.2 | P2 (process) | Kiro's STEP REPORT 1.2 was inaccurate (same class as F-003): "48/48 passed (83 %)" with 10 failures; claimed a smoke test that was never run; skipped prompt item 15 and stopped with failing tests. The FIX1 report was accurate on counts but still said "Deviations: none" and misdescribed a failed `ruff format --check` as ✓ | Closed (accepted). **Standing rule:** compare every Kiro report with the Operator's own pasted output; never accept "verified" from Kiro |
| F-023 | 1.2 | P1 | First Kiro run had 10 failing tests: two real app bugs (headers dropped on 405/429; duplicate `x-request-id`) and test bugs (clean-env factory, logging capture, registry pollution, deprecated status names) | **Fixed** in 1.2-FIX1; evidence: 60 passed / 0 failed (Operator output, 27 Nov) |
| F-024 | 1.2 | P3 (process) | Operator ran the smoke test and the missing-env test from the repo root and without the venv: `.env.example` not found, `No module named 'app'`, `uvicorn` not recognised | **Closed (27 Nov):** Step C run correctly from `backend\` with the venv; server did not start and the error named both variables: redo correctly (Section 12 B and C). Always `cd ...\backend` and activate the venv first |
| F-025 | 1.2 | P3 | Smoke test evidence incomplete: only `/api/v1/health` (200, one request id, security headers) was shown; `/api/v1/health/ready` (expected 503 `SERVICE_UNAVAILABLE`) and `/nope` (expected 404 `NOT_FOUND`) not pasted | **Closed (27 Nov):** `/nope` 404, `POST` 405 (`allow: GET`) and `/api/v1/health/ready` 503 confirmed on a real server |
| F-026 | 1.2 | P3 | Pytest shows 1 warning: "Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead". Dependency change deliberately deferred | **Open** (Known Issue, owner Backend-1; revisit at hardening or when Starlette forces it) |
| F-027 | 1.2 | P2 | The 4 `db`-marked tests, `alembic upgrade head` and the PostgreSQL service in `ci.yml` have never run (Docker skipped locally); CI is the only possible evidence | **Closed (28 Nov):** CI on a real `postgres:16-alpine` service: 70 passed incl. the 5 `db` tests; `alembic upgrade head` step green |
| F-028 | 1.2 | P3 (process) | Kiro chained `backend\.venv\Scripts\Activate.ps1 ; cmd` from inside `backend\` and printed "module 'backend' could not be loaded" on every command; PSReadLine crashed again on a large paste | Closed: later prompts use `.\.venv\Scripts\python.exe -m ...`; paste a few lines at a time |
| F-029 | 1.2 | P2 (UNVERIFIED) | The Architect has not seen the code. It is UNVERIFIED that the regression tests assert `Allow` contains GET (405), `Retry-After == "60"` (429) and exactly one `x-request-id` header on 200/404/405/422/413/500 as the FIX1 prompt required | **Open (Known Issue):** no direct pasted assertion for a single `x-request-id` per response in tests; proven on a real server (27 Nov). Add at the next test touch |
| F-030 | 1.2 | P1 | `GET /api/v1/health/ready` hung for 61 s with no database (libpq has no default connect timeout; the readiness test mocked the DB dependency so it never exercised the real engine) | **Fixed in the uncommitted tree** (FIX2: 3 s connect timeout, `pool_timeout=5`, injected settings in lifespan, ADR-015, real-engine test passes in ~3 s). **Closed on a real server (27 Nov): 503, one request id, 6.19 s (see F-034)** |
| F-031 | 1.2 | P3 | `tests/unit/test_startup.py` now renames the developer's real `backend\.env` during the test (and the earlier version passed only because no `.env` existed). Risk: a crash mid-test can leave `.env` renamed or lost; the spec said to isolate with `cwd=tmp_path` | **Closed (28 Nov):** `test_startup.py` uses `cwd=tmp_path`; real `.env` untouched (`Test-Path .env` True after pytest) |
| F-032 | 1.2 | P3 (process) | Kiro's FIX2 report again marked a failed `ruff format --check` as ✓ and "Deviations: None" despite an unrequested change to `test_startup.py` (same class as F-022) | Closed (accepted); standing rule unchanged: audit Kiro's report against the Operator's own output |
| F-033 | 1.2 | P3 (UNVERIFIED) | After FIX2, `git status --short` (Kiro's and the Operator's output) no longer lists `backend/tests/unit/test_config.py`, though it was listed before and 62 tests still pass | **Closed (27 Nov, file present and listed as untracked)**; the check was: Operator runs `Test-Path tests\unit\test_config.py` and `git status --short -- backend/tests/unit` (Section 12 A); if the file is missing, restore it before committing |
| F-034 | 1.2 | P3 | `/api/v1/health/ready` takes about 6.2 s with no database because `localhost` resolves to `::1` and `127.0.0.1` and each address gets the 3 s connect timeout; ADR-015 and API_CONTRACTS say "about 5 s" | **Closed (28 Nov):** ADR-015 and API_CONTRACTS now say "up to about 7 seconds when the host resolves to two addresses" |
| F-035 | 1.2 | P2 (governance) | Step 1.2 commit `769049d` was authored and pushed as Eman Dilshad (Frontend account) but Plan §1.1 assigns Step 1.2 to Backend-1; the Architect's "default Eman" for M14 was an unverified assumption; Gemini followed it. Squash-and-merge would credit the PR opener | **Fixed (27 Nov), commit `f7a11ab` is authored by Amna, see F-036 for the account choice**; was: fix before the PR (Section 12 F): Backend-1 collaborator access and verified email, `git config`, `git commit --amend --reset-author --no-edit`, `git push --force-with-lease`, PR opened from Backend-1 in a separate browser profile |
| F-036 | 1.2 | P3 (governance) | Step 1.2 belongs to Backend-1 (Plan §1.1; Aleena Hafeez per the Operator) but was authored and pushed as Amna Lodhi (Backend-2) because Aleena's email OTP was delayed | **Closed as an owner change (27 Nov); Aleena still to be set up (M3, M14)** |
| F-037 | 1.2 | P1 | CI `backend` job fails on the 4 `db` tests: `db_session` fixture uses `session.execute("SELECT 1")` (needs `text()`) and misreports every exception as "Cannot connect"; `test_get_db_closes_session` and `test_get_db_rolls_back_on_error` call `get_db()` without `init_db()` | **Closed (28 Nov):** `db_session` uses `text()` and catches only `OperationalError`; `get_db` tests use the shared `initialized_db` fixture; green in CI |
| F-038 | 1.2 | P2 (UNVERIFIED) | `health_repository.ping` may use a raw `"SELECT 1"` string too; the unreachable-DB tests count any exception as a failed check, so `/health/ready` could return 503 even with a healthy database | **Closed (28 Nov):** `health_repository.ping` already used `text()` (not a bug); `test_health_repository_ping_with_real_postgres` passes in CI |
| F-039 | 1.2 | P1 | `test_readiness_200_with_real_postgres` used the `client` fixture without entering the app lifespan and without `init_db`, so `Depends(get_db)` raised "Database not initialized" (500) in CI | **Closed (28 Nov):** shared `initialized_db` fixture in `conftest.py` (reads `DATABASE_URL` from the environment, `dispose_engine()` after); green in CI |
| F-040 | 1.2 | P3 | Test hygiene after FIX3: hollow assertions (`not in_transaction()` before any query), deprecated 3-argument `gen.throw`, hard-coded DB URL, `close_db()` alias with no user | **Closed (28 Nov):** FIX4 (real assertions with `pool.checkedout() == 0`, single-argument `throw` with `pytest.raises`, URL from env, alias removed) |
| F-041 | 1.2 | P2 (process) | Kiro's FIX3 and FIX4 reports said "Deviations: None" and FIX4 said "DONE" though an unlisted change existed and only the Architect approves | **Closed (accepted):** FIX5 report was accurate (failed format check reported as failed, deviations listed). Standing rule unchanged |
| F-042 | 1.2 | **P1 (product bug)** | `GET /api/v1/health/ready` returned 500 when all checks passed: route return type `dict[str, dict[str, str]]` made FastAPI raise `ResponseValidationError` for `"status": "ok"`. Hidden because every non-db readiness test took the 503 path | **Closed (28 Nov):** Pydantic response schemas, CI green, and repeated on a real server with local PostgreSQL: `/health/ready` 200 with body `{"status":"ok","checks":{"database":"ok"}}` |
| F-043 | 1.2 | P3 (process) | No non-db test for the 200 path of readiness; the bug was found only in CI | **Closed (28 Nov):** two non-db regression tests with exact bodies, plus exact-body assertion for `/health` |
| F-044 | 1.2 | P3 | New tests contain narrating comments ("# Override DB dependency", "# Clean up", ...) and schema classes carry docstrings; Plan §5.9 treats this as a review rule | **Open (Known Issue, owner Backend-1/Amna):** remove at the next touch of `test_health.py` and `schemas/health.py` |
| F-045 | 1.2 | P3 | Repo `docs/` still holds Plan v1.2, Whitepaper v2.1, Record v1.1 and PROGRESS v1.4 after Step 1.2 | **Closed (28 Nov):** docs-sync PR #4 merged as `7ded192`; repo `docs/` holds Plan v1.3, Whitepaper v2.2, Record v1.2, PROGRESS v2.1 |

---

## 8. DECISIONS LOG

**Locked by Plan Section 2 / Whitepaper §0:** sync SQLAlchemy; prices in PostgreSQL, Chroma for Shariah text only; gold as benchmark instrument with fixed constants (`TROY_OUNCE_GRAMS = 31.1034768`, `TOLA_GRAMS = 11.6638038`); `CacheInterface` (in-memory first, Redis in Release 3); LangChain only for text splitting; server-built citations; branch model `main ← dev ← feature/NN-name`; money as `Decimal`/strings; embeddings `paraphrase-multilingual-MiniLM-L12-v2`; chat language English.

**Operator decisions so far:** gold tracked like a stock (no physical gold); accept all recommended defaults; repository hosted on the GitHub account `emandilshad9-cyber`; Operator also runs a separate, independent project (separate folder and repo) in parallel. Project Python is **3.12.10** (venv via `py -3.12`); PostgreSQL runs through Docker Compose; pull requests go into `dev` with **Squash and merge**; `main` receives only release merges.

**Pending decisions:** `main` branch protection: try to enable it in GitHub settings, and if the plan does not allow it rely on discipline and log a Known Issue (decided 24 Nov); `mypy`: **not added** for now, Ruff `ANN` is enough (decided 24 Nov); FX provider for `FX_PROVIDER`: **deferred to Step 2.2** (first check whether the gold provider also returns USD/PKR; the mock provider is used until then); step owners: Plan §1.1 table (decided 24 Nov); exact Gemini `LLM_MODEL` id (verify current names at M5 — the example value in `.env.example` is only a placeholder); final `RAG_MIN_SIMILARITY` (0.35 is provisional until tuned on the evaluation set).

**New decisions (24 Nov, ADR numbers reserved for Step 1.2):** ADR-008 Python 3.12; ADR-009 five-layer import rules and no success envelope; ADR-010 hygiene lint rules; ADR-011 holdings storage precision; ADR-012 purchase-date timezone; ADR-013 extra error codes. Backend remains **FastAPI** (a Node backend was considered by the collaborator and rejected because FastAPI already exists and the whole spec is built on it); Node.js is used only for the Next.js frontend.


**New decisions (26–27 Nov, Step 1.2):** (1) **Docker skipped for now** (Operator, 27 Nov); local `pytest -m "not db"`, db tests only in CI; revisit before Step 1.3 (options: start Docker later, install native PostgreSQL 16, or accept CI-only feedback for migrations). (2) Health paths are `/api/v1/health` and `/api/v1/health/ready` (Whitepaper §7 wins over the shorter paths in the Plan). (3) Failed readiness returns 503 with the new code `SERVICE_UNAVAILABLE` (not in Whitepaper §7.1 yet; ADR-013; add to the Whitepaper via `UPDATE WHITEPAPER`). (4) Body size limit is the code constant `MAX_REQUEST_BODY_BYTES = 1_048_576` in `core/middleware.py`, not an env variable (the 23-variable list stays locked). (5) `FX_PROVIDER` accepts only `mock` until Step 2.2. (6) `LLM_MODEL` and `LLM_API_KEY` are required only when `LLM_PROVIDER=gemini`; `GOLD_API_KEY` only when `GOLD_PROVIDER=metals_dev`; `GOOGLE_APPLICATION_CREDENTIALS` file existence is never checked in config. (7) Pinned dependency versions are recorded in ADR-014 (see Section 3). (8) The Operator's file `imp links.txt` is out of project scope.


**New decisions (27 Nov, FIX2):** (9) Database connect timeout is the code constant `DB_CONNECT_TIMEOUT_SECONDS = 3` in `core/database.py` (not an env variable; the 23 variables stay locked), plus `pool_timeout=5` (ADR-015). (10) `create_app(settings)` stores the injected settings on `app.state.settings`; the lifespan initialises the database from them (tests with custom settings now work). (11) Failed readiness returns 503 `SERVICE_UNAVAILABLE` with `details=[{"field":"component","issue":"<check> check failed"}]`, never host, user, password or exception text.


**New decisions (27 Nov, governance):** (12) The Architect's "default Eman" for Backend-1 is **withdrawn**; Eman's account is the Frontend account (owner of Steps 1.3, 1.6, 1.7, 2.4, 2.7). Backend-1 must be named by the Operator before any backend step is committed. (13) The wrong-author commit is repaired by re-authoring the single commit and `git push --force-with-lease` to the feature branch, allowed only because no PR exists, the branch has one commit and only the Operator uses it. Never force-push `dev` or `main`. (14) `docs/PROGRESS.md` in the repo is still v1.4; the Architect supplies the "Step 1.2 DONE" version after approval, committed by the next step owner (Step 1.3 branch) or a tiny docs PR; the Operator keeps the latest PROGRESS outside the repo (`rahbar resources`) for new AI accounts in the meantime.


**New decisions (27 Nov, after the CI run):** (15) Step 1.2 stays attributed to Amna Lodhi (Operator decision, F-036); the team decides later how to share backend steps with Aleena. (16) The PR is opened only after CI is green on the branch push, from the account that owns the commits (Amna), in a separate browser profile. (17) The fix round 1.2-FIX3 is added as a **normal new commit** on `feature/02-backend-core` (no force push); `--force-with-lease` was a one-time exception for re-authoring.


**New decisions (27 Nov, handoff):** (18) Updated governing documents were produced: Whitepaper v2.2, Plan v1.3, Alignment Record v1.2. They go into the repo with the "Step 1.2 DONE" PROGRESS in one docs-sync PR (`feature/02b-docs-sync`) opened by the Step 1.2 owner account (Amna) after Step 1.2 is approved. (19) Handoff package for a new Claude account: the four documents above (newest copies), PROGRESS.md v1.9, `KIRO_PROMPT_1.2-FIX3.md`, `GEMINI_MASTER_PROMPT.md`, and the resume message in Plan §11.


**New decisions (28 Nov, Step 1.2 closed):** (20) Step 1.2 is approved and merged as `791ef49`; Amna Lodhi is recorded as its owner and author. (21) Health routes use Pydantic response schemas in `app/schemas/health.py`; every future route declares a `response_model` and has a non-db test of its success body. (22) Tests that need module-level DB state use the shared `initialized_db` fixture (`conftest.py`); `database.dispose_engine()` is the only teardown function (no `close_db`). (23) The docs-sync PR (Step 1.2b) carries Plan v1.3, Whitepaper v2.2, Record v1.2 and PROGRESS v2.0 and is opened by Amna; Step 1.3 starts only after it is merged. (24) **Decided 28 Nov 2026 (Operator, option a): native PostgreSQL 16 on Windows for local database work, no Docker** (the Architect recommended it: no Docker overhead on this machine, close to CI's `postgres:16-alpine`). Installed after the docs-sync PR and verified by the 5 `db` tests and `alembic upgrade head` locally before Step 1.3 starts; ADR-016 records it. (25) Docker remains optional and unused; `docker-compose.yml` stays in the repo unchanged.


**New decisions (28 Nov, evening):** (26) Native PostgreSQL 16.16 is installed on E: (see Section 3) and is the local database for all later steps; ADR-016 records it (written by Kiro in Step 1.3). (27) Step 1.3 owner: Frontend account (Eman Dilshad, `emandilshad9-cyber`, `emandilshad9@gmail.com`); the identity switch happens at the start of the step and never inside it (Plan §1.1). (28) PROGRESS v2.2 is committed by the owner of Step 1.3 on `feature/03-models` together with the step (the Architect supplies the file; Kiro does not edit it). (29) ADR-011 (holdings storage precision) is written in Step 1.3; ADR-012 (purchase-date timezone) belongs to Step 2.3 where the rule is implemented.
---

## 9. MANUAL TASKS TRACKER (Plan Section 3.1)

| # | Task | Status |
|---|---|---|
| M0 | OS stated | Done (Windows/PowerShell) |
| M1 | Install Git, Python, Node LTS, Docker Desktop, Kiro | **Done**: Git ✔ · Kiro ✔ · Node v24.18.0 ✔ · Python 3.12.10 ✔ (via `py -3.12`) · Docker 29.9.3 ✔ |
| M2 | GitHub repo created, `dev` exists, `main` protected | Repo ✔ (Private) · `dev` ✔ · `main` protection unset (optional; may be unavailable on GitHub Free private repos) |
| M3 | Each member added as repo collaborator, invitation accepted, commit email verified; git identity per step (Plan §1.1) | Amna **done**. Aleena **pending** (OTP delay). Eman is the repo owner (Frontend account, owner of Step 1.3) |
| M4 | Firebase project, Email/Password auth, web config, service-account JSON | Not started (needed Step 1.4) |
| M5 | Gemini API key | Not started (needed Step 2.6) |
| M6 | Gold API key + read official free-plan limit | Not started (needed Step 2.2) |
| M7 | Two Firebase test users | Not started (Step 1.7) |
| M8 | Shariah reviewer identified | Not started (before Release 1 demo) |
| M9 | `.env` files filled locally; secrets never pasted in chat | Ongoing rule |
| M10 | Verification commands run and pasted | Ongoing |
| M11 | Manual smoke tests | Ongoing |
| M12 | Commits with correct identity | Ongoing |
| M13 | Optional AAOIFI PDFs in `data-pipeline/raw/` | Not started |
| M14 | Operator to give the GitHub username of Aleena Hafeez and the email verified on her account (Backend-1 per the Operator); Amna Lodhi is recorded (`Am-Lodhi`, `amna78058@gmail.com`) | **Pending for Aleena** (not blocking: Step 1.3 is Eman's) |
| M15 | Install native PostgreSQL 16 on Windows, create role/database `rahbar`, verify | **Done 28 Nov 2026** (Section 3 Docker status row; output pasted) |

---

## 10. KNOWN ISSUES, RISKS AND CHANGE REQUESTS

**Known issues:** F-026 (httpx/starlette `TestClient` deprecation warning, owner Amna/Backend-1, revisit at hardening), F-029 (no direct single-`x-request-id` assertion in tests), F-044 (narrating comments and schema docstrings, review rule), F-045 (repo `docs/` copies old until the docs-sync PR), branch protection on `main` unset, Whitepaper PDF behind v2.2 (doc debt, Section 4).

**Risks to watch:** Docker Desktop may strain this machine (git reported 4 CPU threads; fallback: native PostgreSQL 15/16 recorded as an ADR); accidentally running the project with Python 3.13 instead of 3.12 (always create the venv with `py -3.12`); free-plan gold API quota unknown; Kiro self-report accuracy; second-AI "verification" without evidence; secrets exposure (rotate immediately if ever leaked).

**Change requests:**
- **C-001** Align Plan 9.1 and Whitepaper §3 version-pinning text — **RESOLVED** in Plan v1.1 / Whitepaper v2.1.
- **C-002** Pin Python 3.12 in Plan, Whitepaper and `ci.yml` — Plan and Whitepaper **RESOLVED**; `ci.yml` changes in Step 1.2.
- **C-003** Adopt Alignment Record v1.1 (layering clarification, hygiene rules, CI depth, holdings precision, Karachi date, error codes) — **APPROVED and folded** into Whitepaper v2.1 / Plan v1.1.

---

## 11. STATE-CHECK COMMANDS (Operator runs; new AI compares with this file)

Run in `C:\Users\LENOVO\Desktop\rahbar`, one per line:
```
git status
git branch -vv
git log --oneline --graph --all -10
git ls-files
git log -3 --format="%h %an <%ae> %s"
git config --show-origin user.name
git config --show-origin user.email
```
Also report: result of the latest GitHub Actions run, repo visibility, and `python --version`, `node --version`, `docker --version` (say "not installed" if the command fails).


**Backend state check (added v1.5), from `backend\` with the venv active:**
```
python --version
ruff check .
ruff format --check .
pytest -q -m "not db" --cov=app --cov-report=term-missing
```
Expected on `dev` at `791ef49` (Step 1.2 DONE): Python 3.12.x, both ruff commands clean, **65 passed, 5 deselected, 1 warning**; add `pytest --collect-only -q -m db` (5 db tests) and `Test-Path .env` (True). Always from `backend\\` with the venv active; from the repo root `ruff` and `pytest` are not found and `.env` shows False. Since 28 Nov the local PostgreSQL 16.16 is installed, so `pytest -q` without `-m` also runs the 5 `db` tests (expected **70 passed, 1 warning**, TOTAL coverage about 96 %) and `alembic upgrade head` exits 0; if the service is stopped, start it with `Start-Service postgresql-x64-16` (administrator PowerShell).

---

## 12. EXACT NEXT STEP

**Goal:** Step 1.3 (ORM models and first migration), owner **Eman Dilshad** (Frontend account), branch `feature/03-models`. One step at a time; paste real text output; Gemini is the command helper (cannot approve).

1. **Identity switch (repo root, once, before the branch):** `git config user.name "Eman Dilshad"`, `git config user.email "emandilshad9@gmail.com"`, `git remote set-url origin https://emandilshad9-cyber@github.com/emandilshad9-cyber/rahbar-platform.git`; verify with `git config user.name`, `git config user.email`, `git remote -v`. Git Credential Manager asks for the `emandilshad9-cyber` login on the first push (Eman's browser profile).
2. `git checkout dev`, `git pull`, `git checkout -b feature/03-models`; copy PROGRESS v2.2 (this file) from the resources folder into `docs\PROGRESS.md`; `git status --short` must show only `docs/PROGRESS.md`.
3. Run the Architect's Kiro prompt for Step 1.3 in Kiro (repo folder, branch `feature/03-models`). Kiro does not commit, push or change git config and does not edit PROGRESS.md.
4. Operator verification from `backend\` with the venv: `python --version`, `ruff check .`, `ruff format --check .`, `pytest -q --cov=app --cov-report=term-missing` (all tests incl. `db`), `alembic upgrade head`, `alembic downgrade base`, `alembic upgrade head` (each exit 0), `alembic current`, then repo root `git status --short` and `git diff --stat`. Paste everything to the Architect (gate before commit).
5. After the Architect's "OK": commit as Eman, normal push, CI green (now also `downgrade base` then `upgrade head`), PR opened from Eman's browser profile into `dev`, Squash and merge, sync `dev`, delete the branch.

**After Step 1.3:** 1.4 Firebase auth (owner Backend-2 per the Plan, needs M4 first), 1.5 profile, 1.6 frontend skeleton, 1.7 onboarding (needs M7), then Phase 2: 2.1 gold math, 2.2 price service (M6), 2.3 portfolio, 2.4 dashboard, 2.5 corpus and ingestion (M8), 2.6 chat backend (M5), 2.7 chat UI, 2.8 hardening and tag `v0.1-r1`.

---

## 13. MAINTENANCE RULES FOR THIS FILE

- **Append-only history:** never delete or rewrite earlier Step Log entries or findings; add new ones. Status cells in Sections 3, 5, 7, 9 are updated in place.
- **After every step approved by the Architect**, the Architect gives the exact new Step Log entry (and tracker/finding changes); Kiro applies them in the same step's docs update, in the structure above. The Architect may also regenerate the whole file on `UPDATE PROGRESS`.
- **Every Step Log entry contains:** step ID and name, branch, date, prompt reference, Kiro's reported actions, evidence seen by the Architect, audit result, findings raised/closed, verified commit hash, deviations accepted, next action.
- **"Last verified commit"** changes only when a step reaches DONE.
- **Commits touching this file** follow the normal branch + PR flow.
- If this file and the repository ever disagree, the repository (as shown by pasted command output) is the truth; fix this file.

---

## 14. CONVENTIONS AND GLOSSARY

- **Operator** — the human moderator. **Architect** — the AI that plans and audits. **Kiro** — the AI IDE that builds.
- **Evidence Pack** — pasted outputs required for approval (Plan 4.3). **STEP REPORT** — Kiro's end-of-step report format (Plan 4.3).
- **DoD** — Definition of Done (Plan Section 8). **P0/P1/P2/P3** — severity: P0 wrong money/Shariah output, data leak, crash or secret exposure; P1 feature broken; P2 process or minor defect; P3 cosmetic.
- **Benchmark price** — PKR gold price derived from international spot and USD/PKR; always labelled indicative.
- Commands are written for Windows PowerShell, one per line, unless stated otherwise.

---

## 15. CHANGE LOG OF THIS FILE

| Version | Date | Change |
|---|---|---|
| 1.0 | 22 Nov 2026 | Baseline: planning complete; Step 1.1 and 1.1-FIX recorded; GitHub publication recorded with outstanding verification items; findings F-001…F-008. |
| 1.1 | 22 Nov 2026 | Operator evidence reviewed (Entry 1.1-VERIFY): V1, V2, V4, V5 pass; V3, V6 pending. Environment facts updated (Python 3.13.14, Node v24.18.0, no Docker). F-007 closed; F-009, F-010, F-011 added; next steps rewritten. |
| 1.2 | 22 Nov 2026 | Step 1.1 closed (Entry 1.1-CLOSE) and docs sync recorded (Entry 1.1b). Verified commit `b0acb87`. Python 3.12.10 and Docker confirmed; F-002 and F-011 closed; F-012, F-013 added; F-009, F-010 scheduled for Step 1.2; next step set to Step 1.2. |
| 1.3 | 24 Nov 2026 | Alignment Record audited (Entry 1.2-PRE); findings F-014…F-021 added; C-001/C-002 resolved, C-003 added; document register and handoff list updated to Plan v1.1 / Whitepaper v2.1 / Record v1.1; next step now starts with a docs-sync PR. |
| 1.4 | 24 Nov 2026 | Docker-on-E: and Hugging Face/pip cache note; three-account workflow recorded; four open decisions closed (mypy no, FX deferred, protection best-effort, owners per Plan §1.1); Plan reference updated to v1.2. |
| 1.5 | 27 Nov 2026 | Docs-sync v2.1 recorded (Entry 1.1c, `a844926`). Step 1.2 recorded as AWAITING VERIFICATION (Entry 1.2): Kiro run 1 (10 failures), FIX1 (60 passed), partial smoke test. Findings F-022…F-029 added; F-009/F-010/F-020 marked fixed-pending. Added Section 0.1 quick state, environment rows, Docker-skip decision, M14, backend state check and a rewritten Section 12 for a new account. |
| 1.6 | 27 Nov 2026 | Step 1.2 continued: real-server findings (404/405 proven, readiness hang F-030), FIX2 recorded (3 s connect timeout, injected settings, ADR-015), Operator verification 62 passed / 0 failed, failed re-test because no server was running. Findings F-030…F-033 added, F-025 partly closed. Section 0.1 and Section 12 rewritten; Gemini is used as a command helper (cannot approve). |
| 1.7 | 27 Nov 2026 | Local verification of Step 1.2 complete (readiness 503 on a real server in 6.19 s, missing-env failure, sanity checks); commit `769049d` pushed. Governance problem F-035 (commit under the Frontend account, Eman) with the fix procedure (Section 12 F to H). F-024, F-025, F-030, F-033 closed; F-034, F-035 added; M3 and M14 rewritten; decisions 12 to 14. |
| 1.8 | 27 Nov 2026 | Author re-set to Amna Lodhi (`f7a11ab`, force-with-lease); first CI run recorded (frontend and hygiene green, backend: 62 passed, 4 db tests fail). Findings F-036 to F-038 added, F-035 fixed; M3 and M14 updated; decisions 15 to 17; Section 0.1 and Section 12 rewritten for fix round 1.2-FIX3. |
| 1.9 | 27 Nov 2026 | F-036 recast as a deliberate owner change (Plan §1.1 permits it). Updated Whitepaper v2.2, Plan v1.3 and Alignment Record v1.2 produced and recorded in the register and doc debt; decisions 18 and 19; Section 12 gains step N (docs-sync PR) and points to the handoff prompt files. |
| 2.0 | 28 Nov 2026 | Step 1.2 approved and recorded DONE (Entry 1.2 continued 4): commits `f7a11ab`, `11edb72`, `37e18ce`, `6d7f0d2`, PR #3, squash `791ef49`. Product bug F-042 (readiness 500) found by the first real db test and fixed; findings F-039 to F-045 added; F-009, F-010, F-020, F-027, F-031, F-034, F-037, F-038 closed. Section 0.1, tracker (new row 1.2b), register, decisions 20 to 24, manual tasks, Known Issues and Section 12 (Docker decision, docs-sync PR, Step 1.3 identity switch) rewritten. |
| 2.1 | 28 Nov 2026 | Operator chose option (a): native PostgreSQL 16 on Windows, no Docker. Recorded in Section 0.1, Section 3 (Docker status), decisions 24 and 25, and Section 12 (install and verification steps after the docs-sync PR, before Step 1.3). No other changes. |
| 2.2 | 28 Nov 2026 | Docs-sync PR #4 recorded DONE (`7ded192`); PostgreSQL 16.16 install and local verification recorded (M15 done, F-042 proven on a real server); F-045 closed; decisions 26 to 29; progress estimate added to Section 0.1; tracker 1.3 set to NEXT; Section 12 rewritten for Step 1.3 incl. the Eman identity switch. |
| 2.3 | 1 Dec 2026 | Backend hardening milestone on branch `feat/backend-hardening-and-pipeline` (from `dev`). Audit Defect #3 closed: `chromadb==1.5.9` and `sentence-transformers==6.3.0` pinned in `backend/requirements.txt` and recorded in ADR-014 with a dedicated note on the lazy-import / collection-model-name invariant. Audit Defect #7 closed: added `data-pipeline/generate_seed_data.py`, a deterministic synthetic gold-history generator (pure Decimal, mean-reverting walk, byte-identical output for the same ``(--days, --seed)`` pair, writes to a user-specified path so the committed CSV and manifest are never touched). Added `backend/tests/unit/test_backend_hardening.py`: eight generator reproducibility checks (byte identity, seed divergence, schema, ascending consecutive dates, positive Decimals, loader compatibility, LF endings, committed-CSV preservation) and five `gold_math` edge cases (zero base in `compute_change`, zero-cost-basis percentage-return guard, mixed-unit weighted average, sub-tola gram conversion precision, negative unrealised P&L). PROGRESS and TEST_REPORT updated. No existing CSV, manifest, or test touched. |
