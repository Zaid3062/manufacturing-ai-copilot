# Manufacturing AI Copilot

![CI](https://github.com/Zaid3062/manufacturing-ai-copilot/actions/workflows/ci.yml/badge.svg)

A full-stack, independent portfolio project for the Mercedes-Benz AI Engineer interview. It is **not an official Mercedes-Benz system** and contains entirely synthetic data. It demonstrates an engineer's workflow: machine status → engineering retrieval → historical incidents → structured, cited recommendation → human-reviewed simulated maintenance ticket.

![Copilot workspace](docs/screenshots/copilot-home.png)

## Start here (Windows 10/11, PowerShell)

### Option A — full PostgreSQL stack with Docker Desktop (recommended)
1. Extract this ZIP. Open the `manufacturing-ai-copilot` folder in VS Code.
2. Start Docker Desktop with Linux containers. Open the VS Code PowerShell terminal in the project root.
3. Run:

```powershell
Copy-Item .env.example .env
docker compose up --build -d
docker compose ps
```

4. Open **http://localhost:5173**. Backend Swagger is **http://localhost:8001/docs**; liveness is **http://localhost:8001/health** and database readiness is **http://localhost:8001/ready**.

The database runs PostgreSQL 16 + pgvector, the backend runs FastAPI, and Nginx serves the built React frontend. Demo data is seeded automatically at first launch. No AI API key is needed. If a port is already occupied, stop the conflicting process (or change the host port mapping in Compose). Follow startup logs with `docker compose logs -f backend`. Stop using `docker compose down`; this preserves persisted data. **Do not run `down -v` unless you intentionally want to delete all local database data.**

### Option B — no Docker, local development
Requires Python 3.12+ and Node.js 22 LTS (or compatible). In terminal 1:

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m uvicorn app.main:app --reload --port 8000
```

If PowerShell blocks activation, use `.venv\Scripts\python.exe -m pip install -e ".[dev]"` and `.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000` instead. In terminal 2 (project root):

```powershell
cd frontend
npm ci
npm run dev
```

Open http://localhost:5173. The local default uses a persistent SQLite file `backend/copilot.db`, allowing a presentation without Docker. Vite proxies API calls to port 8000, avoiding local CORS issues. For macOS/Linux use `python3 -m venv .venv` and `source .venv/bin/activate`.

### Enable actual Gemini generation, optionally neural embeddings
In the root `.env`, set:

```dotenv
LLM_PROVIDER=gemini
GEMINI_API_KEY=YOUR_OWN_KEY
GEMINI_MODEL=gemini-3.5-flash-lite
EMBEDDING_PROVIDER=local
```

For local development restart Uvicorn; for Docker use `docker compose up -d --build --force-recreate backend`. Set the model to one available to your Gemini account. Never place the key in React, screenshots, Git, or a shared ZIP. The provider requests JSON-constrained output via Gemini's REST API. Invalid output and provider failures are handled with a labeled deterministic fallback. Gemini calls can incur usage charges depending on your account. The demo mode makes **zero live AI requests**.

Optional: `EMBEDDING_PROVIDER=gemini` enables 768-dimensional neural embeddings via the configured Gemini embedding model. **Embedding spaces are not interchangeable.** Use a fresh database/volume for a clean demo when switching (or implement a versioned reindex migration for an existing database); do not delete a database containing valuable work. Subsequent ingestion and retrieval must use the same embedding model. In demo mode, the deterministic hash vector is a lexical baseline, not a neural embedding. Local retrieval combines cosine similarity with keyword overlap and role/machine filtering; PostgreSQL ranks vector candidates natively.

### Interview walkthrough (7 minutes)

1. Leave the role as Engineer; select M-102. Ask **"Why is M-102 overheating and what should I inspect first?"**
2. Show 86 °C against the simulated 70 °C threshold and the CL-07 historical incident. Open the maintenance citation to show exact retrieved text. Expand **Tool execution trace**.
3. Click the useful feedback button and **Propose ticket**. Note that no physical machine action is permitted.
4. Switch the demo role to **Supervisor** → Approvals → approve ticket. A distinct reviewer is required; there is no direct equipment control.
5. Go to **Knowledge base**. Switch to **Admin**, upload a text/Markdown/PDF guide, choose machine/access/version, inspect chunk(s); duplicate file/version returns an error.
6. Switch to Supervisor → Operations. Run retrieval evaluation at Top 1, then Top 4. Discuss hit rate and MRR. Show request IDs, latencies, and audit records.
7. Show Swagger, tests, Docker Compose, CI workflow, architecture, and known limits.

## Features

- React + TypeScript + Vite UI, typed API client, responsive layout, machine fleet, context, chats, citations, feedback, document inspection, approval and evaluation pages.
- FastAPI versioned REST endpoints, Pydantic validation, correlation IDs and safe HTTP errors.
- SQLAlchemy + PostgreSQL/pgvector, local SQLite mode, Alembic initial migration, seeded machines and synthetic manuals/incidents.
- PDF/TXT/Markdown ingestion, section/page-aware configurable word chunks, duplicate checks, metadata/role filters, configurable top-k, citation excerpts and scores.
- Model provider abstraction with deterministic mode + optional Gemini generation and embeddings, bounded routing and provider retries.
- Read-only tools for machine status, incident history, similar-incident search and engineering document search; request-level trace, persistent chat and feedback.
- Role-based demo authorization, bearer-token interface, human-reviewed simulated ticket flow, audit trail and process-local latency metrics.
- 30-case gold retrieval dataset, tests, GitHub Actions pipeline, Docker backend/frontend and pgvector Compose.

## Commands for engineers

From `backend` (after installing dependencies):

```powershell
python -m pytest -q
python -m ruff check .
python -m alembic upgrade head
python -m app.database.cli seed
python -m app.database.cli evaluate --top-k 4
```

For migrations run against a fresh database **before** starting production; local auto-init is enabled for convenience. Use `AUTO_INIT_DB=false` and explicit migrations in deployment. For PostgreSQL integration tests, set `TEST_POSTGRES_URL` to a dedicated disposable pgvector database; the test seeds and reads fixtures. Never point tests at production.

From `frontend`:
```powershell
npm ci
npm run build
```

Optional browser smoke test from repo root after servers start: install Playwright Python package and Chromium, then `python scripts/browser_smoke.py`. The script creates a simulated ticket as part of testing.

## API overview
| Method | Path | Role |
|---|---|---|
| GET | /health, /ready | public |
| GET | /api/v1/me | authenticated |
| GET | /api/v1/machines, /machines/{code} | engineer+ |
| POST | /api/v1/chat | engineer+ |
| GET | /api/v1/conversations, /conversations/{id} | conversation owner |
| GET | /api/v1/documents, /documents/{id}/chunks | role-filtered |
| POST | /api/v1/documents | admin |
| POST | /api/v1/feedback | answer owner |
| GET/POST | /api/v1/tickets | engineer+; access scoped |
| POST | /api/v1/tickets/{id}/decision | supervisor/admin, different user |
| GET | /api/v1/metrics, /audit, /evaluation | supervisor/admin |

In the table, abbreviated routes after the first entry share the `/api/v1` prefix. See interactive Swagger for exact schemas.

## Repository
```text
manufacturing-ai-copilot/
  backend/app/api              REST routers
  backend/app/core             configuration, auth, structured logs
  backend/app/database         ORM, repository, session, seed, CLI
  backend/app/ai               ingestion, retrieval, Gemini, agent, evaluation
  backend/app/services         conversation / chat orchestration
  backend/migrations           Alembic migration
  backend/tests                unit and integration tests
  frontend/src                 React UI and typed API
  docs/                        demo and operational documentation
  scripts/                     browser smoke check
  .github/workflows/ci.yml     lint/test/build/security checks
  docker-compose.yml           PostgreSQL + backend + frontend
  PROJECT_SPEC.md              original project specification
```

## Honest limitations / production readiness
This is a production-style local **portfolio** implementation, not certified manufacturing software. Local deterministic mode is not an LLM. Gemini adapter is implemented but not live-tested without credentials. Production PostgreSQL/pgvector and Docker configs are provided; run the integration tests on your machine or CI to verify your environment. Demo access roles are for local testing only; production requires enterprise OIDC/SSO, secure per-user scope, secret injection, rate limiting, quotas, managed observability, backups, load tests and deployment approval. The bearer-token example is not full SSO. The demo has process-local HTTP metrics and no distributed tracing, background jobs, external CMMS connection, live telemetry, or equipment control. Native SQL vector filtering is implemented; no approximate index is needed for this dataset. Versioned documents remain queryable unless explicitly retired: implement an active-version policy and reindex workflow before enterprise rollout. Retrieval score is a ranking heuristic, not probability of correctness. Gold questions are intentionally synthetic and not independent validation of industrial correctness; evaluate real data and human-reviewed answer quality before use. Uploaded PDFs require extractable text (no OCR).

See [architecture.md](architecture.md), [docs/INTERVIEW_GUIDE.md](docs/INTERVIEW_GUIDE.md) and [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).
