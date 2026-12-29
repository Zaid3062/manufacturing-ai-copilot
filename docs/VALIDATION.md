# Local validation

- Backend: 21 tests passed, one PostgreSQL integration test skipped because no test PostgreSQL instance was configured.
- Lint: Ruff check passed.
- Frontend: TypeScript and Vite production build passed.
- Frontend dependency audit: zero reported vulnerabilities at time of local check.
- Browser smoke test: React → FastAPI chat, opening source citation, proposing and approving a ticket as a distinct user, and running evaluation all passed in Chromium.
- Alembic: initial upgrade and explicit seed succeeded on a fresh SQLite DB.
- Gold retrieval benchmark: 30 synthetic queries, Top 4, 100% hit rate, MRR 1.0 (see evaluation-results.json). This measures source retrieval on purpose-built synthetic data, not generation correctness or industrial reliability.
- PostgreSQL/pgvector SQL expression compilation verified; live PostgreSQL integration requires running supplied Docker/CI stack.
- Live Gemini, Docker builds, remote CI/CD and production infrastructure deployment were not executed. A mocked failure test verifies controlled fallback.
