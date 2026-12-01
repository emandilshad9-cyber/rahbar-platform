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

### Backend Hardening Suite (`backend/tests/unit/test_backend_hardening.py`)

Added on branch `feat/backend-hardening-and-pipeline` to close Audit Defects #3 and #7.

| Group | Test | What it proves |
|-------|------|----------------|
| `TestGeneratorDeterminism` | `test_same_seed_same_days_is_byte_identical` | `generate_seed_data.py` produces byte-identical CSV output for the same `(--days, --seed)` pair, on any platform. |
| | `test_different_seeds_produce_different_output` | Different seeds diverge, so the seed is actually driving the walk. |
| | `test_output_header_matches_seed_loader_schema` | The first line is exactly `price_date,usd_per_oz,usd_pkr,pkr_per_gram`, matching `seed_gold_history.EXPECTED_HEADER`. |
| | `test_dates_are_strictly_ascending_and_consecutive` | Every row is one calendar day after the previous one. |
| | `test_every_price_is_a_positive_decimal` | Every numeric cell parses as a positive, finite `Decimal`. |
| | `test_generated_file_is_loadable_by_seed_pipeline` | `seed_gold_history.load_rows` accepts the generated file with no warnings or errors. |
| | `test_file_uses_lf_endings_without_bom` | Output is LF-terminated and has no UTF-8 BOM, so SHA-256 digests are reproducible cross-platform. |
| | `test_generator_does_not_touch_committed_csv` | Running the generator never overwrites `gold_history_seed.csv` or its manifest. |
| `TestGoldMathEdgeCases` | `test_zero_base_price_in_compute_change_is_reported_as_unavailable` | `compute_change` returns `available=False` with reason `ZERO_BASE_PRICE` when the start-window price is zero, instead of raising. |
| | `test_zero_cost_basis_holding_raises_on_naive_percentage_return` | A zero cost basis still produces a Decimal P&L value, and the naive percentage return raises an `ArithmeticError` so callers must guard it. |
| | `test_multi_holding_weighted_average_preserves_decimal_precision` | A mixed-unit (gram, tola, 10g) weighted average stays Decimal end-to-end and round-trips to paisa precision. |
| | `test_sub_tola_gram_conversion_is_precise` | Fractional tola quantities convert exactly (0.25 tola, 0.001 tola, 1 masha) with no silent rounding to zero. |
| | `test_negative_unrealised_pl_uses_decimal_arithmetic` | A losing position returns a strictly Decimal P&L and percentage, with exact values. |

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
- Python version: 3.12 (pinned, ADR-008)
- PostgreSQL version: 15+
- ChromaDB: `chromadb==1.5.9` (pinned, ADR-014)
- Embedding model: `paraphrase-multilingual-MiniLM-L12-v2` via `sentence-transformers==6.3.0` (pinned, ADR-014)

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
