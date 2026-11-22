---
inclusion: always
---

# Quality Standards and Engineering Rules

## Data and Money Handling

- All money values use Python `Decimal` and PostgreSQL `NUMERIC`
- Money in JSON is **always strings**, never numbers
- Rounding: `ROUND_HALF_UP`, 2 decimals, applied once at presentation layer
- Dates and timestamps: `DATE` or `TIMESTAMPTZ` stored in UTC, displayed in Asia/Karachi on frontend
- No `float` arithmetic on money paths

## Security Rules

- Parameterised queries only (via ORM)
- CORS origins from environment variable
- Request size limits enforced
- JWT verified on every protected endpoint
- Tenant isolation: users can only access their own data (explicit tests required)
- Chat input: length limits, control-char stripping, `[USER QUERY]` isolation in prompts
- Rate limits on chat and price refresh endpoints
- Never log tokens, API keys, passwords, or full profile values
- `pip-audit` and `npm audit` run at each phase end; unresolved high/critical findings block release

## Resilience and Fallback

- Timeouts: market APIs 10s, LLM 30s (both configurable)
- Retries: exponential backoff with jitter, bounded attempts
- Gold price fallback chain: fresh cache → live API → stale cache → latest DB history
- LLM failure → deterministic fallback message with flag, never HTTP 500
- Every external call has structured error logging

## Testing Requirements

Tests are written **with the code in the same step**, never deferred.

**Required test cases per endpoint:**
- Success path
- Validation errors (400/422)
- Unauthenticated (401)
- Forbidden / wrong user access (403/404)
- Pagination bounds (where applicable)
- Error body shape validation

**Required test cases per calculation module:**
- Zero, boundary values, very large, very small
- Rounding edge cases
- Null or absent inputs
- Hand-calculated golden values

**Coverage gates:**
- 100% branch coverage on: `gold_math`, profile math, portfolio math, prompt builder, guard rules
- ≥85% on `services/` modules
- All external adapters mocked in automated tests
- Backend tests run against **real PostgreSQL**, never SQLite

**Bug fix protocol:**
1. Write the failing regression test first
2. Fix the code
3. Run the entire test suite (not just the new test)

## Documentation (Living Docs)

Updated in the same step as the code change:

- `docs/PROGRESS.md` — phase checklist, current step, known issues, next step
- `docs/ARCHITECTURE_DECISIONS.md` — ADR log with context, decision, alternatives, consequences
- `docs/API_CONTRACTS.md` — every endpoint with request/response examples and error codes
- `docs/CORPUS_SOURCES.md` — Shariah sources with review status
- `docs/TEST_REPORT.md` — test counts, coverage, E2E results, audits
- `README.md` — setup instructions, env vars, run/test commands

## Git and Commit Rules

- One task = one branch `feature/NN-short-name` from `dev`
- Conventional commit prefixes: `feat:`, `fix:`, `test:`, `docs:`, `chore:`, `refactor:`
- Never commit: `.env*` (except `.env.example`), secrets, `node_modules`, `.venv`, `chroma_data`, build output
- CI must pass before merging
- Squash-merge with clear message into `dev`

## Definition of Done

A step is **DONE** only when all are true:

1. Code runs cleanly: backend starts, `ruff check` clean, `tsc --noEmit` clean, `npm run lint` clean, `npm run build` succeeds
2. All tests pass (entire suite, not just new tests)
3. CI is green on the PR
4. Living docs updated
5. Manual smoke test executed and reported
6. No unexplained deviations in STEP REPORT
7. No unresolved errors (warnings listed in Known Issues with owner are acceptable)

**Critical rules:**

- **If a requirement is ambiguous, stop and ask; never guess.**
- **Never mark a step done with a failing test, lint error, or type error.**
- **Never print, log, or commit secrets.**

## STEP REPORT Format

Every completed step must include:

```
STEP REPORT <ID>
1. Files created/modified: <list with one-line purpose each>
2. Commands run and results: <command → pass/fail, last 15 lines of output>
3. Tests: <total / passed / failed / skipped, coverage % for touched modules>
4. Deviations from the prompt: <none | list and why>
5. Open questions / risks: <none | list>
6. Docs updated: <list>
```
