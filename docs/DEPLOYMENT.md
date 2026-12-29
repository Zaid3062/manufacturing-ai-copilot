# Deployment and operations checklist

The Docker Compose stack is a local demo. Do **not** expose its demo role switching or database password to a public network. Only bind local ports; a production deployment requires real infrastructure and authorization.

## Cloud architecture (GCP)
- Build an immutable image from backend/Dockerfile and push to Artifact Registry using CI workload identity.
- Deploy FastAPI to Cloud Run behind appropriate authenticated access; configure container port 8000.
- Provision Cloud SQL PostgreSQL with supported pgvector, private connectivity or connector, and a restricted DB service user.
- Install vector extension with a controlled migration principal. Run `python -m alembic upgrade head` as a dedicated deployment job, not in every replica.
- Build frontend static assets and serve via authenticated ingress/CDN; route /api to backend or configure explicitly allowed origins.
- Inject Gemini key and DB URL through Secret Manager. Set APP_ENV=staging/production, DEMO_AUTH=false, AUTO_INIT_DB=false, SEED_DEMO=false. Configure API_TOKENS via secret manager only for a controlled private smoke test; replace with enterprise OIDC for release.
- Expose /health and /ready to platform probes. Collect JSON logs and request IDs (never log credentials), publish metrics centrally, configure alerting/trace propagation.
- Stage → smoke test → approval → rollout; pin image digest and retain prior revision for rollback.
- For Azure equivalents use Container Apps, Azure Database for PostgreSQL, Key Vault and Application Insights. Provider interface permits an Azure model adapter, not included here.

## Local test with PostgreSQL
Run Docker Compose. To exercise PostgreSQL integration from host, use a dedicated test database and set TEST_POSTGRES_URL (the test does writes). PostgreSQL uses native cosine distance with role/machine metadata filters. The sample corpus is very small; examine EXPLAIN and benchmark before selecting HNSW/IVFFlat. Add query and provider timeouts, pool tuning, backpressure, quotas, backups, and appropriate retention policy before a real rollout.

## Cost/quality checklist
Bound max tool calls to three, cap uploaded bytes/chunks, cap context and history, store embeddings rather than call providers on every chunk at query time, record model usage metadata where available. Configure external model budgets and request rate limits. Gold-set retrieval performance does not guarantee generation correctness; require evidence review with real authorized domain experts.

CI workflow checks source and builds containers. Cloud deploy credentials, project ID and service configuration depend on your own infrastructure and are intentionally not supplied; no real cloud service was deployed by this package.

The optional manually triggered `.github/workflows/deploy-staging.yml` illustrates backend CI/CD using workload identity. It assumes the Artifact Registry repository, Cloud Run service and migration job already exist, including environment variables, secrets, network connection and IAM. The migration job must use the explicit command `python -m alembic upgrade head` and production-safe settings, and the deployment service account needs appropriate registry/job/deploy and service invocation permissions. Set the repository variables named in the workflow; require a staging environment reviewer and successful CI before manually running. Verify the identity-token smoke test with your actual service IAM configuration. Configure the frontend separately; this workflow does not deploy the frontend. The workflow has not been executed against a real GCP project.
