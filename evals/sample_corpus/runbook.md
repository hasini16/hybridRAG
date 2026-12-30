# Deployment and Operations Runbook

## Render Blueprint Deployment
The API deploys via `render.yaml` as a Docker web service (`./backend/Dockerfile`) with health checks against `/health/ready`. Pre-deploy commands run `alembic upgrade head` automatically. On Render's 512MB RAM free tier, set `EMBEDDING_PROVIDER=gemini` and `RERANKER_PROVIDER=none` to avoid PyTorch out-of-memory crashes.

## Vercel Frontend Deployment
The React + Vite + TypeScript frontend deploys to Vercel from `frontend/`. Set `VITE_API_BASE_URL` to the public Render API URL and configure `CORS_ALLOWED_ORIGINS` on Render to include the Vercel domain. SPA fallback rewrites in `vercel.json` keep `/query`, `/documents`, and `/evals` working on browser refresh.

## Redis Caching
Query responses are cached in Redis under `gt:qcache:{tenant_id}:{role_hash}:{config_hash}:{query_hash}` with a default TTL of 3600 seconds. Uploading or deleting any document triggers tenant-scoped cache invalidation.

## Observability
Structured JSON logs emit `request_id` and `tenant_id` on every line. Prometheus scrapes `GET /metrics` for query counts, cache hit ratio, citation drop rate, and per-stage latency histograms.
