# Rāhbar — Shariah-Aware Investment Advisory Platform

## Overview

Rāhbar is an AI-powered investment advisory and portfolio analytics platform for retail investors in Pakistan. It combines structured financial profiling, Retrieval-Augmented Generation grounded in Shariah standards, live market data integration, and real-time profit/loss tracking. The platform educates users on halal wealth-building options including gold, Shariah-compliant equities, property, and small business opportunities.

## Release 1 Scope

Release 1 delivers a complete vertical slice focused on gold as a benchmark asset: user authentication, financial onboarding profile with surplus/emergency-reserve calculations, gold price analytics with historical trends, Gold RAG chat advisor with AAOIFI-grounded responses, holdings logging, and dashboard P/L tracking. (Completed in Phase 2)

## Architecture Overview

Full technical specification: [docs/WHITEPAPER_v2.md](docs/WHITEPAPER_v2.md)

- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2.x (sync), PostgreSQL, Alembic, ChromaDB
- **Frontend:** Next.js App Router, React, TypeScript strict, Tailwind CSS, TanStack Query
- **Auth:** Firebase Authentication with backend token verification
- **LLM:** Gemini via adapter interface
- **Embeddings:** Local multilingual sentence-transformers model
- **Branching:** main ← dev ← feature/NN-name

## Prerequisites

- Git, Python 3.12, Node.js LTS
- **PostgreSQL 16** (see Local PostgreSQL section below)
- Firebase project with Authentication enabled
- API keys: Gemini (Google AI Studio), metals.dev or equivalent gold price provider
- 5+ GB free disk space

## Local PostgreSQL

Rāhbar uses native PostgreSQL 16 for local development. Docker is optional.

### Installation (Windows)

1. Download PostgreSQL 16.x from [https://www.postgresql.org/download/windows/](https://www.postgresql.org/download/windows/)
2. Run the installer; remember the postgres superuser password
3. Add the PostgreSQL bin directory of your installation to PATH for the session (for example C:\Program Files\PostgreSQL\16\bin or E:\PostgreSQL\16\bin)

### Database Setup

```powershell
# Create role and database (run from cmd or PowerShell)
psql -U postgres
```

```sql
CREATE ROLE rahbar WITH LOGIN PASSWORD 'rahbar';
CREATE DATABASE rahbar OWNER rahbar;
\q
```

Verify connection:
```powershell
psql -U rahbar -d rahbar -h localhost
# If it connects without error, setup is correct
```

### Docker Alternative

If you prefer Docker, `docker-compose.yml` is provided in the repository root:

```powershell
docker compose up -d
```

This starts PostgreSQL 16 on localhost:5432 with the same database/user/password as above.

## Local Setup

### Windows

(Completed in Step 1.2 and 1.6)

### macOS / Linux

(Completed in Step 1.2 and 1.6)

## Environment Variables

(Completed in Step 1.2 and 1.6)

Copy `backend/.env.example` to `backend/.env` and `frontend/.env.example` to `frontend/.env.local`. Fill in your actual secrets. **Never commit .env files.**

**Important:** `GOOGLE_APPLICATION_CREDENTIALS` must point to a Firebase service account JSON file stored **outside the repository** (e.g., in a `secrets/` folder that is git-ignored). Download this file from Firebase Console -> Project Settings -> Service Accounts.

## Running Backend

From the `backend/` directory (Windows PowerShell):

```powershell
# 1. Create and activate virtual environment (Python 3.12)
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements-dev.txt

# 3. Copy environment file and fill in secrets
cp .env.example .env
# Edit .env with your actual values

# 4. Run database migrations
alembic upgrade head

# 5. Start development server
uvicorn app.main:app --reload
# Server runs at http://127.0.0.1:8000
# API docs at http://127.0.0.1:8000/docs

# 6. Run tests
pytest -q

# 7. Lint and format check
ruff check .
ruff format --check .
```

## Running Frontend

(Completed in Step 1.6)

## Running Tests

(Completed in Step 1.2 backend, Step 1.6 frontend)

## Project Structure

```
rahbar-platform/
├── .github/workflows/       # CI pipeline
├── .kiro/steering/          # Kiro agent standing rules
├── docs/                    # Living documentation
├── backend/                 # FastAPI application
│   ├── app/                 # Source code
│   │   ├── api/v1/          # REST endpoints
│   │   ├── core/            # Config, logging, errors, security
│   │   ├── models/          # SQLAlchemy ORM models
│   │   ├── schemas/         # Pydantic DTOs
│   │   ├── repositories/    # Data access layer
│   │   └── services/        # Business logic and adapters
│   ├── tests/               # Pytest test suite
│   └── alembic/             # Database migrations
├── data-pipeline/           # Corpus and price history ingestion
└── frontend/                # Next.js application
    └── src/
        ├── app/             # App Router pages
        ├── components/      # React components
        ├── hooks/           # Custom hooks
        └── lib/             # API client, validators, Firebase
```

## Documentation Index

- [Implementation Plan & Engineering Rulebook](docs/IMPLEMENTATION_PLAN.md)
- [Technical Whitepaper v2.0](docs/WHITEPAPER_v2.md)
- [Progress Tracker](docs/PROGRESS.md)
- [Architecture Decisions](docs/ARCHITECTURE_DECISIONS.md)
- [API Contracts](docs/API_CONTRACTS.md)
- [Corpus Sources](docs/CORPUS_SOURCES.md)
- [Test Report](docs/TEST_REPORT.md)

## Troubleshooting

(Completed in Step 1.2 and later)

## Disclaimer

**Educational purposes only.** Rāhbar is a demonstration project and research prototype. It does not execute trades, provide licensed financial advice, issue fatwas, or guarantee investment outcomes. Gold prices shown are indicative benchmark values derived from international spot rates and may differ from local dealer (sarafa) prices. Users must consult qualified scholars for product-specific Shariah rulings and licensed advisors for financial decisions. Not tax advice. No warranties expressed or implied.
