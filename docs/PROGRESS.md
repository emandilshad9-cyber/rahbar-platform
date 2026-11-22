# RĀHBAR — PROJECT PROGRESS & HANDOFF RECORD

| Item | Value |
|---|---|
| Record version | **1.1** |
| Last updated | 22 November 2026 |
| Governing documents | `IMPLEMENTATION_PLAN.md` v1.0 · Whitepaper v2.0 (`Rahbar_Technical_Whitepaper_v2.pdf`, `WHITEPAPER_v2.md`) |
| Project | Rāhbar, AI-powered Shariah-compliant investment advisory (RHBR-FYP-01, COMSATS University Islamabad, Abbottabad Campus) |
| Current release target | **Release 1 = Gold Vertical Slice (~30% of the full system)** |
| Current phase / step | Phase 1 / Step 1.1 — **content VERIFIED; final sign-off waits for V3 and V6** (Section 6). Step 1.2 is blocked until Docker Desktop and Python 3.12 are installed |
| Last **verified** commit | **none yet** — candidate: `b61c695` (becomes verified when V3 and V6 pass) |
| Latest commit on `main` | `b61c695` "chore: initial project scaffolding and documentation" |
| Repository | https://github.com/emandilshad9-cyber/rahbar-platform |

> **Status words used below:** `NOT STARTED` · `IN PROGRESS` · `AWAITING VERIFICATION` · `DONE` (passed the Definition of Done) · `BLOCKED`.
> **UNVERIFIED** means the Architect has not seen evidence for it. Never treat UNVERIFIED as true.

---

## 0. READ THIS FIRST — INSTRUCTIONS FOR ANY NEW AI

You are being handed an in-flight project. Do not build anything until you have completed this section.

**The four handoff files (read in this order):**
1. `IMPLEMENTATION_PLAN.md` — the rulebook: roles, locked decisions, engineering rules, step list with acceptance criteria, Definition of Done, templates.
2. Whitepaper v2.0 — the specification (what to build): PDF for humans, `WHITEPAPER_v2.md` for machines (identical content).
3. **This file** — where the project actually is right now and what happened so far.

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

**Resume message the Operator pastes into a new AI chat (with the 4 files attached):**
> "Resume as the Rāhbar Architect/QA Gatekeeper. Read the attached IMPLEMENTATION_PLAN.md, the whitepaper, and PROGRESS.md in that order. Do not start anything yet. First tell me in 5 lines: current step, last verified commit, open findings, pending manual tasks, and the exact next action. Then ask me to run the Section 11 state-check commands. Reply in Roman Urdu."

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
| Python | **3.13.14** installed (PyYAML not installed). Decision: standardise on **Python 3.12** for the local venv and CI (F-010) | Observed 22 Nov |
| Node.js | **v24.18.0** installed | Observed |
| Docker Desktop | **NOT INSTALLED** (`docker` not recognised) — blocks Step 1.2 (F-011) | Observed |
| GitHub repo | `emandilshad9-cyber/rahbar-platform` | Observed |
| Remote | `origin` = `https://emandilshad9-cyber@github.com/emandilshad9-cyber/rahbar-platform.git` (username only; no token in URL) | Observed |
| Repo visibility | **UNVERIFIED** — should be **Private** | Pending V6 |
| Branches | `main` = `origin/main` = `b61c695`. `dev` = `origin/dev` = `791b6ce` (one commit behind `main`; to be fast-forwarded). `feature/01-scaffold` exists **locally only** at `b61c695` (a plain copy of `main`; to be deleted) | Verified by `git branch -vv` (V1) |
| Branch protection on `main` | **UNVERIFIED / probably not set** | — |
| Git identity | This repo's local config: `Eman Dilshad <emandilshad9@gmail.com>` (author of `b61c695`). The first commit `791b6ce` was authored as `HanzalaMalik543 <hanzalamalik543@gmail.com>` (older global config). History is **not** rewritten (F-007 accepted) | Verified (V5) |
| Docs folder (in repo) | `IMPLEMENTATION_PLAN.md`, `WHITEPAPER_v2.md`, `PROGRESS.md`, `ARCHITECTURE_DECISIONS.md`, `API_CONTRACTS.md`, `CORPUS_SOURCES.md`, `TEST_REPORT.md`, `eval/` | Reported by Kiro |
| Whitepaper PDF in repo | Optional; Operator keeps a copy | — |
| Kiro terminal quirk | The PowerShell terminal inside Kiro crashed once (PSReadLine error) after a very large multi-line paste. Harmless: type `clear` and re-run. Run commands a few lines at a time | Observed |

**Scaffolded structure (reported by Kiro, matches Whitepaper §4):** `.github/workflows/ci.yml`, `.kiro/steering/{product,tech,structure,quality}.md`, `docs/`, `backend/app/{api/v1/routers,core,models,schemas,repositories,services/adapters}`, `backend/tests/{unit,integration,fixtures}`, `data-pipeline/{raw,processed}`, `frontend/` (only `.env.example` and `.gitkeep`), `README.md`, `.gitignore`, `.gitattributes`, `backend/.env.example`, `frontend/.env.example`. All `__init__.py` and `.gitkeep` files are 0 bytes.

---

## 4. DOCUMENT REGISTER

| File | Version | Purpose | Owner of changes |
|---|---|---|---|
| `IMPLEMENTATION_PLAN.md` | 1.0 | Rules, roles, steps, DoD, templates | Architect (`UPDATE PLAN`) |
| `Rahbar_Technical_Whitepaper_v2.pdf` | 2.0 | Specification (human edition) | Architect (`UPDATE WHITEPAPER`) |
| `WHITEPAPER_v2.md` (original name `Rahbar_Whitepaper_v2_for_Kiro.md`) | 2.0 | Specification (machine edition, identical content) | Architect |
| `PROGRESS.md` (this file) | 1.1 | Current state and full history | Kiro updates per step; Architect regenerates on request |
| `ARCHITECTURE_DECISIONS.md` | ADR-001…007 | Decision log | Kiro per step |
| `API_CONTRACTS.md` | index only | Endpoint contracts | Kiro per step |
| `CORPUS_SOURCES.md` | skeleton | Shariah source register | Architect + Kiro (Step 2.5) |
| `TEST_REPORT.md` | skeleton | Test/audit results per release | Kiro (Step 2.8) |

**Known doc debt:** Plan Section 9.1 has a smaller PROGRESS template than this file. This file's structure supersedes it. Plan v1.1 should align (change request C-001, Section 10).

---

## 5. MASTER STEP TRACKER

| Step | Name | Branch | Status | Verified commit | Date | Notes |
|---|---|---|---|---|---|---|
| — | Planning: whitepaper v2 + plan v1 | n/a | DONE (documents delivered) | n/a | 22 Nov 2026 | Operator accepted all recommended defaults |
| 1.1 | Monorepo scaffolding & governance | (committed on `main`, see Entry 1.1-GH) | **VERIFIED (content); sign-off pending V3 + V6** | candidate `b61c695` | 22 Nov 2026 | V1, V2, V4, V5 passed; F-009 carried into Step 1.2 |
| 1.2 | Backend skeleton | `feature/02-backend-core` | NOT STARTED (prerequisites missing) | | | Needs Docker Desktop (or native PostgreSQL fallback) and Python 3.12; also resolves F-009, F-010 |
| 1.3 | ORM models & first migration | `feature/03-models` | NOT STARTED | | | |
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

---

## 7. AUDIT FINDINGS REGISTER

| ID | Step | Severity | Finding | Status |
|---|---|---|---|---|
| F-001 | 1.1 | P1 | Whitepaper file had double extension; CI hygiene check referenced the wrong name and would fail | **Fixed** in 1.1-FIX (rename, README, ci.yml) — confirm on `main` via V2/V3 |
| F-002 | 1.1 | P2 | `ci.yml` never validated as real YAML (PyYAML missing; text match only) | **Open** until V3 (GitHub Actions run) is green |
| F-003 | 1.1 | P2 (process) | Kiro's first report said "Deviations: none" while deviations existed | Closed; **standing rule**: audit every Kiro report |
| F-004 | 1.1 | P3 | Empty files possibly written with BOM by PowerShell `Out-File -Encoding utf8` | **Fixed** (all 0 bytes) |
| F-005 | 1.1 | P3 | Unrequested extra doc sections added by Kiro | Accepted |
| F-006 | 1.1 | P2 (process) | Scaffold committed directly to `main`, skipping branch + PR + CI gate; commit message differs from plan | Accepted for this scaffold-only step; rule reinforced for all later steps (no direct commits to `main`/`dev` except documented syncs) |
| F-007 | 1.1 | P3 | Mixed commit identities (`HanzalaMalik543` in the first commit, Eman Dilshad later) | **Closed (accepted)**: repo-local identity is Eman Dilshad; history not rewritten |
| F-008 | 1.1 | P2 (process) | Step declared "verified" by another AI without Evidence Pack | Closed; **standing rule**: only pasted command output counts |
| F-009 | 1.1 | P3 | `backend/.env.example` names differ from Whitepaper Appendix A: `LLM_MODEL_ID` (spec: `LLM_MODEL`), `FIREBASE_SERVICE_ACCOUNT_PATH` (spec: `GOOGLE_APPLICATION_CREDENTIALS`); missing `FIREBASE_PROJECT_ID`, `FX_PROVIDER`, `CHROMA_PERSIST_DIR`; `RAG_MIN_SIMILARITY` empty. Kiro's report said no deviations | **Open** — fixed in Step 1.2: `core/config.py` (Appendix A names) is the source of truth and `.env.example` must match it exactly (a test enforces this) |
| F-010 | 1.1 | P2 | Local Python is 3.13.14 while CI uses 3.11 and ML packages (torch, chromadb, sentence-transformers) are best supported on 3.11/3.12; "works on my machine" risk | **Open** — decision: Python 3.12 locally and in CI (ADR in Step 1.2) |
| F-011 | 1.1 | P1 (blocker for 1.2) | Docker Desktop not installed | **Open** — Operator installs it; fallback is native PostgreSQL 15/16 if Docker is too heavy for the machine |

---

## 8. DECISIONS LOG

**Locked by Plan Section 2 / Whitepaper §0:** sync SQLAlchemy; prices in PostgreSQL, Chroma for Shariah text only; gold as benchmark instrument with fixed constants (`TROY_OUNCE_GRAMS = 31.1034768`, `TOLA_GRAMS = 11.6638038`); `CacheInterface` (in-memory first, Redis in Release 3); LangChain only for text splitting; server-built citations; branch model `main ← dev ← feature/NN-name`; money as `Decimal`/strings; embeddings `paraphrase-multilingual-MiniLM-L12-v2`; chat language English.

**Operator decisions so far:** gold tracked like a stock (no physical gold); accept all recommended defaults; repository hosted on the GitHub account `emandilshad9-cyber`; Operator also runs a separate, independent project (separate folder and repo) in parallel.

**Pending decisions:** Docker Desktop vs native PostgreSQL (depends on how Docker runs on this machine); whether `main` gets branch protection (depends on GitHub plan); who on the team owns which step branches (Plan 5.8).

---

## 9. MANUAL TASKS TRACKER (Plan Section 3.1)

| # | Task | Status |
|---|---|---|
| M0 | OS stated | Done (Windows/PowerShell) |
| M1 | Install Git, Python, Node LTS, Docker Desktop, Kiro | Git ✔ · Kiro ✔ · Node v24.18.0 ✔ · Python 3.13.14 present (**also install 3.12**, F-010) · **Docker Desktop NOT installed** (F-011) |
| M2 | GitHub repo created, `dev` exists, `main` protected | Repo ✔ · `dev` ✔ · protection unset/unverified · visibility **pending V6** |
| M3 | Each member's Git identity configured and repo cloned | This machine only; teammates **not started** |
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

---

## 10. KNOWN ISSUES, RISKS AND CHANGE REQUESTS

**Known issues:** F-002, F-009, F-010, F-011 (Section 7). Step 1.1 items V3 and V6 (Section 6).

**Risks to watch:** Docker Desktop missing and the machine may be short on resources (fallback: native PostgreSQL 15/16, recorded as an ADR if used); Python 3.13 may lack wheels for some ML packages (use 3.12); free-plan gold API quota unknown; Kiro self-report accuracy; second-AI "verification" without evidence; secrets exposure (rotate immediately if ever leaked).

**Change requests:**
- **C-001** Align Plan Section 9.1 (PROGRESS template) and Whitepaper §3 text ("pin versions in Step 1.1" should read "pin versions when each app is scaffolded: Step 1.2 backend, Step 1.6 frontend") — queued for next `UPDATE PLAN` / `UPDATE WHITEPAPER`.
- **C-002** Pin Python 3.12 in Plan, Whitepaper and `ci.yml` (currently "3.11+" and CI 3.11). Queued; `ci.yml` is changed in Step 1.2.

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

---

## 12. EXACT NEXT STEP

1. Operator reports **V3** (GitHub → Actions → latest run on `main`: hygiene, backend, frontend results) and **V6** (repo shows Private).
2. Operator syncs branches: fast-forward `dev` to `main`, delete the empty local `feature/01-scaffold`.
3. Operator commits this `PROGRESS.md` (v1.1) through branch `feature/01b-docs-sync` and a pull request into `dev`; CI must be green; then merge.
4. Operator installs **Python 3.12** (alongside 3.13) and **Docker Desktop** (fallback: native PostgreSQL), and pastes `py -3.12 --version`, `docker --version`, `docker compose version`, `docker run hello-world`.
5. Architect marks Step 1.1 **DONE** (verified commit hash) and issues **Step 1.2 — Backend skeleton** (`feature/02-backend-core`), including the fixes for F-009 and F-010.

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
