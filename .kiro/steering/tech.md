---
inclusion: always
---

# Technology Stack and Commands

## Locked Stack (Non-Negotiable)

| Component | Technology |
|---|---|
| Backend | Python 3.11+, FastAPI, Pydantic v2, pydantic-settings, SQLAlchemy 2.x (sync), psycopg 3, Alembic, httpx |
| Frontend | Next.js (App Router), React, TypeScript strict, Tailwind CSS, Zod, react-hook-form, TanStack Query, Recharts |
| Database | PostgreSQL 15+ |
| Vector DB | ChromaDB (persistent client) |
| Embeddings | Local sentence-transformers: paraphrase-multilingual-MiniLM-L12-v2 |
| LLM | Gemini (via LLMAdapter interface) |
| Auth | Firebase Authentication, firebase-admin for token verification |
| Testing | Pytest, pytest-cov, httpx test client; Jest, React Testing Library; Playwright (E2E) |
| CI | GitHub Actions (.github/workflows/ci.yml) |

## Environment Variables

All environment variables are documented in:
- `backend/.env.example` (backend configuration)
- `frontend/.env.example` (frontend configuration)

Never commit actual `.env` files. All secrets stay outside version control.

## Standard Commands (Windows PowerShell)

### Backend
```powershell
# From backend/ directory, with .venv activated
ruff check .                           # Lint
pytest -q --cov=app                    # Test with coverage
alembic upgrade head                   # Apply migrations
alembic downgrade base                 # Rollback all
uvicorn app.main:app --reload          # Run dev server
```

### Frontend
```powershell
# From frontend/ directory
npm run lint                           # Lint
npx tsc --noEmit                       # Type check
npm test                               # Run tests
npm run build                          # Production build
npm run dev                            # Development server
npm run gen:types                      # Generate API types from OpenAPI
```

### Database
```powershell
# From repository root
docker compose up -d                   # Start PostgreSQL
docker compose ps                      # Check status
docker compose down                    # Stop and remove containers
```

## Package Version Policy

**Package versions are pinned to exact versions when each app is scaffolded** (Step 1.2 for backend, Step 1.6 for frontend) and recorded in `docs/ARCHITECTURE_DECISIONS.md`. This ensures reproducible builds and explicit upgrade decisions.
