# RĀHBAR — PROJECT PROGRESS & HANDOFF RECORD

| Item | Value |
|---|---|
| Record version | **1.4** |
| Last updated | 24 November 2026 |
| Governing documents | `IMPLEMENTATION_PLAN.md` v1.2 · Whitepaper v2.1 (`WHITEPAPER_v2.md`; the v2.0 PDF is superseded until regenerated) · `ARCHITECTURAL_ALIGNMENT_RECORD.md` v1.1 |
| Project | Rāhbar, AI-powered Shariah-compliant investment advisory (RHBR-FYP-01, COMSATS University Islamabad, Abbottabad Campus) |
| Current release target | **Release 1 = Gold Vertical Slice (~30% of the full system)** |
| Current phase / step | Phase 1 / Step 1.2 (Backend skeleton) — **NOT STARTED, ready to issue after the docs-sync PR**. Step 1.1 is DONE |
| Last **verified** commit | `b0acb87` (head of `dev`; Step 1.1 and docs sync DONE) |
| Latest commit on `main` | `b61c695` "chore: initial project scaffolding and documentation" (release branch; unchanged) |
| Latest commit on `dev` | `b0acb87` merge of PR #1 (`feature/01b-docs-sync`, docs only) |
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
| Branches | `main` = `origin/main` = `b61c695` (release branch; unchanged). `dev` = `origin/dev` = `b0acb87`. `feature/01b-docs-sync` was merged by PR #1 (merge commit); its local and remote copies may still exist and can be deleted. Deletion of the old local `feature/01-scaffold` was reported done (output not shown) | Verified by pasted `git log` (22 Nov) |
| Branch protection on `main` | **UNVERIFIED / probably not set** | — |
| Git identity | This repo's local config: `Eman Dilshad <emandilshad9@gmail.com>` (author of `b61c695`). The first commit `791b6ce` was authored as `HanzalaMalik543 <hanzalamalik543@gmail.com>` (older global config). History is **not** rewritten (F-007 accepted) | Verified (V5) |
| Docs folder (in repo) | `IMPLEMENTATION_PLAN.md`, `WHITEPAPER_v2.md`, `PROGRESS.md`, `ARCHITECTURE_DECISIONS.md`, `API_CONTRACTS.md`, `CORPUS_SOURCES.md`, `TEST_REPORT.md`, `eval/` | Reported by Kiro |
| Whitepaper PDF in repo | Optional; Operator keeps a copy | — |
| Kiro terminal quirk | The PowerShell terminal inside Kiro crashed once (PSReadLine error) after a very large multi-line paste. Harmless: type `clear` and re-run. Run commands a few lines at a time | Observed |
| PowerShell display quirk | `Get-Content` shows accented characters garbled (for example `RÄ€HBAR`) because Windows PowerShell 5 reads UTF-8 with the wrong code page. Display only; the file bytes are correct. Use `Get-Content -Encoding UTF8` to display correctly | Observed |

**Scaffolded structure (reported by Kiro, matches Whitepaper §4):** `.github/workflows/ci.yml`, `.kiro/steering/{product,tech,structure,quality}.md`, `docs/`, `backend/app/{api/v1/routers,core,models,schemas,repositories,services/adapters}`, `backend/tests/{unit,integration,fixtures}`, `data-pipeline/{raw,processed}`, `frontend/` (only `.env.example` and `.gitkeep`), `README.md`, `.gitignore`, `.gitattributes`, `backend/.env.example`, `frontend/.env.example`. All `__init__.py` and `.gitkeep` files are 0 bytes.

---

## 4. DOCUMENT REGISTER

| File | Version | Purpose | Owner of changes |
|---|---|---|---|
| `IMPLEMENTATION_PLAN.md` | 1.2 | Rules, roles, steps, DoD, templates | Architect (`UPDATE PLAN`) |
| `ARCHITECTURAL_ALIGNMENT_RECORD.md` | 1.1 | Corrections, locked env spec, layering, Git/CI governance | Architect |
| `Rahbar_Technical_Whitepaper_v2.pdf` | 2.0 (stale) | Human edition; **superseded by v2.1 markdown until regenerated** | Architect (`UPDATE WHITEPAPER`) |
| `WHITEPAPER_v2.md` (original name `Rahbar_Whitepaper_v2_for_Kiro.md`) | 2.1 | Specification (authoritative) | Architect |
| `PROGRESS.md` (this file) | 1.2 | Current state and full history | Kiro updates per step; Architect regenerates on request |
| `ARCHITECTURE_DECISIONS.md` | ADR-001…007 | Decision log | Kiro per step |
| `API_CONTRACTS.md` | index only | Endpoint contracts | Kiro per step |
| `CORPUS_SOURCES.md` | skeleton | Shariah source register | Architect + Kiro (Step 2.5) |
| `TEST_REPORT.md` | skeleton | Test/audit results per release | Kiro (Step 2.8) |

**Known doc debt:** the whitepaper PDF is still v2.0 and must be regenerated from the v2.1 markdown (owner: Operator with Architect). Plan §9.1 template debt closed in Plan v1.1.

---

## 5. MASTER STEP TRACKER

| Step | Name | Branch | Status | Verified commit | Date | Notes |
|---|---|---|---|---|---|---|
| — | Planning: whitepaper v2 + plan v1 | n/a | DONE (documents delivered) | n/a | 22 Nov 2026 | Operator accepted all recommended defaults |
| 1.1 | Monorepo scaffolding & governance | (committed on `main`, see Entry 1.1-GH) | **DONE** | `b0acb87` | 22 Nov 2026 | Scaffold on `main` (`b61c695`); F-009 and F-010 carried into Step 1.2 |
| 1.1b | Docs sync (PROGRESS.md v1.1) | `feature/01b-docs-sync` | **DONE** | `b0acb87` | 22 Nov 2026 | PR #1 merged into `dev`; 6 checks reported green |
| 1.2 | Backend skeleton | `feature/02-backend-core` | NOT STARTED (ready to issue) | | | Prerequisites met (Python 3.12.10, Docker). Must also resolve F-009 and F-010. First action on the branch: place PROGRESS.md v1.2 |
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
| F-009 | 1.1 | P3 | `backend/.env.example` names differ from Whitepaper Appendix A: `LLM_MODEL_ID` (spec: `LLM_MODEL`), `FIREBASE_SERVICE_ACCOUNT_PATH` (spec: `GOOGLE_APPLICATION_CREDENTIALS`); missing `FIREBASE_PROJECT_ID`, `FX_PROVIDER`, `CHROMA_PERSIST_DIR`; `RAG_MIN_SIMILARITY` empty. Kiro's report said no deviations | **Open** — fixed in Step 1.2: `core/config.py` (Appendix A names) is the source of truth and `.env.example` must match it exactly (a test enforces this) |
| F-010 | 1.1 | P2 | Local Python is 3.13.14 while CI uses 3.11 and ML packages (torch, chromadb, sentence-transformers) are best supported on 3.11/3.12; "works on my machine" risk | **Open** — Python 3.12.10 is installed; remaining in Step 1.2: create the venv with `py -3.12`, set `ci.yml` python-version to 3.12, add the ADR |
| F-011 | 1.1 | P1 (blocker for 1.2) | Docker Desktop not installed | **Closed**: Docker 29.9.3 / Compose v5.7.0 installed; `hello-world` succeeded |
| F-012 | 1.1 | P3 (process) | Operator's evidence message contained an unfilled template placeholder ("[Yahan likho ...]") for the GitHub Actions result | Closed (accepted on Operator confirmation + 6 passing PR checks). **Standing rule**: paste real text or a screenshot of each result |
| F-013 | 1.1b | P3 | PR #1 was merged with a merge commit instead of "Squash and merge" (Plan 5.8) | Accepted; use **Squash and merge** from now on |
| F-014 | 1.2-pre | P3 (process) | Alignment Record worded planned Step 1.2 work as already applied ("now implements", "upgraded") although no backend code exists | **Fixed** in Record v1.1 (status column: specified vs implemented) |
| F-015 | 1.2-pre | P2 | Record proposed a "unified response envelope" and `core/responses.py`; this would contradict Whitepaper §7 contracts and complicate generated types/Zod | **Resolved**: no success envelope; only error body uniform (ADR-009, Whitepaper C22) |
| F-016 | 1.2-pre | P2 | 100 % branch-coverage gate had no enforcement mechanism | **Resolved in docs** (Plan 5.6, Whitepaper 13.5); implemented from Step 1.5 |
| F-017 | 1.2-pre | P2 | `purchase_date <= today` ambiguous between UTC and Pakistan time (UTC+5) | **Resolved in docs**: Asia/Karachi date, injectable clock (Whitepaper C25); implemented Step 2.3 |
| F-018 | 1.2-pre | P2 | Holdings schema lost precision (4 dp canonical, entered values not stored) | **Resolved in docs**: `entered_quantity`, `entered_price_pkr`, NUMERIC(18,8) (Whitepaper C24); implemented Step 1.3 |
| F-019 | 1.2-pre | P3 | Record claimed Ruff enforces "no narrating comments"; `ERA` only detects commented-out code | **Resolved**: narration is a review rule (Plan 5.9) |
| F-020 | 1.2-pre | P3 | Settings pitfalls unmentioned: `CORS_ORIGINS` comma list is not parsed by pydantic-settings by default; `GOOGLE_APPLICATION_CREDENTIALS` file must not be required in test/CI; secrets must be `SecretStr` | **Open** — checked by Architect in the Step 1.2 audit |
| F-021 | 1.2-pre | P3 | Error codes missing for 405/413; `/health/ready` required a vector store that does not exist yet | **Resolved in docs** (Whitepaper C23, C28); implemented Step 1.2 |

---

## 8. DECISIONS LOG

**Locked by Plan Section 2 / Whitepaper §0:** sync SQLAlchemy; prices in PostgreSQL, Chroma for Shariah text only; gold as benchmark instrument with fixed constants (`TROY_OUNCE_GRAMS = 31.1034768`, `TOLA_GRAMS = 11.6638038`); `CacheInterface` (in-memory first, Redis in Release 3); LangChain only for text splitting; server-built citations; branch model `main ← dev ← feature/NN-name`; money as `Decimal`/strings; embeddings `paraphrase-multilingual-MiniLM-L12-v2`; chat language English.

**Operator decisions so far:** gold tracked like a stock (no physical gold); accept all recommended defaults; repository hosted on the GitHub account `emandilshad9-cyber`; Operator also runs a separate, independent project (separate folder and repo) in parallel. Project Python is **3.12.10** (venv via `py -3.12`); PostgreSQL runs through Docker Compose; pull requests go into `dev` with **Squash and merge**; `main` receives only release merges.

**Pending decisions:** `main` branch protection: try to enable it in GitHub settings, and if the plan does not allow it rely on discipline and log a Known Issue (decided 24 Nov); `mypy`: **not added** for now, Ruff `ANN` is enough (decided 24 Nov); FX provider for `FX_PROVIDER`: **deferred to Step 2.2** (first check whether the gold provider also returns USD/PKR; the mock provider is used until then); step owners: Plan §1.1 table (decided 24 Nov); exact Gemini `LLM_MODEL` id (verify current names at M5 — the example value in `.env.example` is only a placeholder); final `RAG_MIN_SIMILARITY` (0.35 is provisional until tuned on the evaluation set).

**New decisions (24 Nov, ADR numbers reserved for Step 1.2):** ADR-008 Python 3.12; ADR-009 five-layer import rules and no success envelope; ADR-010 hygiene lint rules; ADR-011 holdings storage precision; ADR-012 purchase-date timezone; ADR-013 extra error codes. Backend remains **FastAPI** (a Node backend was considered by the collaborator and rejected because FastAPI already exists and the whole spec is built on it); Node.js is used only for the Next.js frontend.

---

## 9. MANUAL TASKS TRACKER (Plan Section 3.1)

| # | Task | Status |
|---|---|---|
| M0 | OS stated | Done (Windows/PowerShell) |
| M1 | Install Git, Python, Node LTS, Docker Desktop, Kiro | **Done**: Git ✔ · Kiro ✔ · Node v24.18.0 ✔ · Python 3.12.10 ✔ (via `py -3.12`) · Docker 29.9.3 ✔ |
| M2 | GitHub repo created, `dev` exists, `main` protected | Repo ✔ (Private) · `dev` ✔ · `main` protection unset (optional; may be unavailable on GitHub Free private repos) |
| M3 | Each member's Git identity configured and repo cloned | One clone on this machine; three accounts used per step (Plan §1.1). Pending: each account added as collaborator and commit emails verified |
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

**Known issues:** F-009 and F-010, both scheduled for Step 1.2 (Section 7). All Step 1.1 verification items are closed.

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

---

## 12. EXACT NEXT STEP

1. **Operator cleanup (optional, tidy):** delete the merged `feature/01b-docs-sync` branch locally and on GitHub; confirm with `git branch -vv` that only `main` and `dev` remain.
2. **Operator first** copies the updated docs into `docs/` on a docs branch (`feature/01c-docs-v2-1`: `WHITEPAPER_v2.md`, `IMPLEMENTATION_PLAN.md`, `PROGRESS.md`, `ARCHITECTURAL_ALIGNMENT_RECORD.md`), opens a PR into `dev`, **Squash and merge** after CI is green. Then **Architect issues Step 1.2 — Backend skeleton** (`feature/02-backend-core`, created from the updated `dev`). Its prompt will: (a) read the updated docs, (b) create the FastAPI skeleton with `core/config.py` as the source of truth for variable names, (c) align `backend/.env.example` with it (F-009), (d) set `ci.yml` Python to 3.12 and add the ADR (F-010), (e) add `docker-compose.yml` for PostgreSQL, Alembic init, health endpoints, error body, request-id middleware and the pytest harness with a real PostgreSQL fixture.
3. **Operator** makes sure Docker Desktop is running (whale icon, "Engine running") before the Step 1.2 verification commands.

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
