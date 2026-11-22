# Test Report

**Project:** Rāhbar Investment Advisory Platform  
**Last updated:** 2024-11-22  
**Release:** 1 (Gold Vertical Slice)

---

## Release 1 Summary

**Status:** Not yet started  
**Phase:** 1.1 — Scaffolding  
**Overall test status:** N/A (no application code yet)

---

## Backend Tests

**Framework:** Pytest, pytest-cov, httpx test client  
**Database:** PostgreSQL (real, not SQLite)  
**External mocks:** All adapters mocked with fixtures from real captured responses

### Test Counts

| Module | Total | Passed | Failed | Skipped | Coverage |
|--------|-------|--------|--------|---------|----------|
| N/A | — | — | — | — | — |

### Coverage Gates

- **100% branch coverage required:** gold_math, profile math, portfolio math, prompt_builder, guard_service
- **≥85% coverage required:** services/ modules
- **Current status:** Not yet implemented

### Known Test Issues

None

---

## Frontend Tests

**Framework:** Jest, React Testing Library  
**Type checking:** TypeScript strict mode, tsc --noEmit

### Test Counts

| Area | Total | Passed | Failed | Skipped |
|------|-------|--------|--------|---------|
| N/A | — | — | — | — |

### Type Safety

- **any types:** 0 allowed (except with documented reason)
- **Build status:** Not yet implemented

### Known Test Issues

None

---

## End-to-End Tests

**Framework:** Playwright  
**Scope:** Full user journeys (register → onboard → chat → portfolio → dashboard)

### E2E Scenarios

| Scenario | Status | Last Run | Result |
|----------|--------|----------|--------|
| Complete onboarding flow | Not implemented | — | — |
| Gold RAG chat with citation | Not implemented | — | — |
| Log holding and view P/L | Not implemented | — | — |
| Tenant isolation (user A/B) | Not implemented | — | — |

---

## RAG Evaluation

**Evaluation set:** `docs/eval/gold_rag_eval.json`  
**Metrics:** Retrieval hit rate, relevance, refusal accuracy, citation correctness

### Results

| Metric | Target | Actual | Status |
|--------|--------|--------|--------|
| Retrieval hit rate on eval set | ≥90% | — | Not measured |
| Out-of-scope refusal (no LLM call) | 100% | — | Not measured |
| Citation accuracy (manual spot check) | 100% | — | Not measured |

**Notes:** Evaluation will be conducted in Step 2.5 (corpus ingestion) and Step 2.6 (chat service).

---

## Security Audits

### Dependency Audits

**Python (pip-audit):**  
Status: Not yet run  
High/Critical findings: —

**Node.js (npm audit):**  
Status: Not yet run  
High/Critical findings: —

**Policy:** Unresolved high/critical vulnerabilities block release.

### Manual Security Checks

- [ ] No secrets in git history
- [ ] `.env` files ignored correctly
- [ ] JWT verification on protected routes
- [ ] Tenant isolation tests pass
- [ ] SQL injection protection (parameterised queries only)
- [ ] Rate limits enforced
- [ ] CORS configured from environment
- [ ] User input sanitised in chat prompts

**Status:** Checklist will be completed in Step 2.8 (Hardening & Release 1 sign-off)

---

## Performance Baselines

*(To be measured in Step 2.8)*

| Operation | Target | Actual | Notes |
|-----------|--------|--------|-------|
| Gold price fetch (cached) | <100ms | — | — |
| Profile calculation | <50ms | — | — |
| RAG retrieval (5 chunks) | <200ms | — | — |
| Complete chat response | <5s | — | Includes LLM call |
| Portfolio summary (10 holdings) | <200ms | — | — |

---

## Test Environment

**Backend:**  
- Python version: 3.11+
- PostgreSQL version: 15+
- ChromaDB: Latest persistent client
- Embedding model: paraphrase-multilingual-MiniLM-L12-v2

**Frontend:**  
- Node.js: LTS
- Browsers (Playwright): Chromium, Firefox, WebKit

**CI:**  
- Platform: GitHub Actions (ubuntu-latest)
- PostgreSQL: Service container
- Secrets: Mocked in CI (no real keys)

---

## Notes

This document is updated at each step when tests are added or results change. Final comprehensive report will be compiled in Step 2.8 before Release 1 sign-off.
