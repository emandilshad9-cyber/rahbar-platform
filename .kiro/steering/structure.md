---
inclusion: always
---

# Project Structure and Architecture Rules

## Folder Blueprint

```
rahbar-platform/
├── .github/workflows/ci.yml
├── .kiro/steering/
├── docs/
├── backend/
│   ├── alembic/
│   ├── app/
│   │   ├── api/v1/
│   │   │   ├── dependencies.py
│   │   │   └── routers/
│   │   ├── core/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── repositories/
│   │   ├── services/
│   │   │   └── adapters/
│   │   └── main.py
│   └── tests/
├── data-pipeline/
│   ├── raw/
│   ├── processed/
│   └── [ingestion scripts]
└── frontend/
    └── src/
        ├── app/
        ├── components/
        ├── hooks/
        ├── lib/
        └── types/
```

## Backend Layering Rules (Strict)

**Three-layer architecture:**

1. **Routers** (`app/api/v1/routers/`)
   - Handle HTTP concerns only: request/response parsing, dependency injection, status codes
   - Import services, never repositories
   - No business logic, no calculations, no external calls

2. **Services** (`app/services/`)
   - Business logic, orchestration, calculations, fallback handling
   - Import repositories and adapters
   - Never import routers
   - Never touch SQLAlchemy models or ChromaDB clients directly

3. **Repositories** (`app/repositories/`)
   - Data access only: SQLAlchemy queries, ChromaDB operations, cache access
   - Return domain data (dicts, lists, ORM instances)
   - Never import services

**Supporting layers:**
- `app/models/` — SQLAlchemy ORM models
- `app/schemas/` — Pydantic v2 DTOs for request/response validation
- `app/core/` — Configuration, logging, errors, security, middleware
- `app/services/adapters/` — External provider interfaces (LLM, embeddings, market data)

**Rule: A router never calls a repository. A service never builds an HTTP response.**

## Frontend Rules

- **Type safety:** `strict: true`, zero `any` types, no `@ts-ignore` without documented reason
- **Route structure:** `src/app/` uses Next.js App Router conventions
- **Components:** Reusable UI in `src/components/`, page-specific components colocated with routes
- **API layer:** All backend calls through `src/lib/api-client.ts` with Zod response validation
- **Form handling:** react-hook-form + Zod validators (mirroring backend schemas)
- **State:** Server state via TanStack Query, client state via React hooks
- **Types:** API types generated from OpenAPI spec, checked for freshness in CI

## Naming Conventions

- **Python:** `snake_case` for modules, functions, variables; `PascalCase` for classes
- **TypeScript/React:** `PascalCase` for components and types, `camelCase` for functions and variables
- **Routes:** `kebab-case` for URL segments and folder names (`/api/v1/gold-price`, `app/(auth)/login/`)
- **Database:** `snake_case` for table and column names
- **Environment variables:** `UPPER_SNAKE_CASE`

## File Organization Principles

- Feature slices in backend routers (one router per domain: auth, profile, chat, portfolio, market)
- Shared utilities in `core/` (backend) or `lib/` (frontend)
- Tests mirror source structure: `tests/unit/services/test_gold_math.py` tests `app/services/gold_math.py`
- All test fixtures in `tests/fixtures/` with secrets removed
