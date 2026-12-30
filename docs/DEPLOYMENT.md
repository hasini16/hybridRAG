# Deployment Guide (Docker Compose + Render + Vercel)

## 1. Local Docker Compose

```bash
cp .env.example .env
# Set GEMINI_API_KEY in .env (from https://aistudio.google.com/apikey)
docker compose up --build
```

Run the frontend locally in a second terminal:

```bash
cd frontend
cp .env.example .env
npm install && npm run dev
```

## 2. Backend on Render (`render.yaml`)

1. Push this repository to GitHub.
2. In Render Dashboard → **New +** → **Blueprint**, select your repo. Render reads `render.yaml` and creates:
   - `groundtruth-db` (PostgreSQL 16)
   - `groundtruth-redis` (Managed Redis)
   - `groundtruth-api` (Docker web service from `./backend/Dockerfile`)
3. **Verify `pgvector` extension** in Render Postgres shell:
   ```sql
   CREATE EXTENSION IF NOT EXISTS vector;
   ```
4. Set the two `sync: false` secrets in Render:
   - `GEMINI_API_KEY` — your Google AI Studio API key
   - `CORS_ALLOWED_ORIGINS` — your Vercel URL (e.g. `https://groundtruth-rag.vercel.app`)
5. **Low-RAM tip (512MB Free Tier):** `render.yaml` already defaults to `EMBEDDING_PROVIDER=gemini` and `RERANKER_PROVIDER=none` so PyTorch is never loaded into memory.

## 3. Frontend on Vercel (`frontend/vercel.json`)

1. In Vercel → **Add New Project**, import this repo.
2. Set **Root Directory** to `frontend`.
3. Add environment variable:
   - `VITE_API_BASE_URL` = `https://<your-render-service>.onrender.com`
4. Deploy. `frontend/vercel.json` automatically configures SPA rewrites so `/query`, `/documents`, and `/evals` never 404 on refresh.

## 4. Post-Deploy Verification Checklist

- `GET https://<api>/health/ready` returns `200` with `postgres_pgvector.ok: true` and `redis.ok: true`.
- `POST /api/v1/auth/register` creates a tenant and returns a JWT.
- Uploading a file twice returns `deduplicated: true` on the second upload.
- Frontend Query Studio streams answers from Gemini and opens the Source Drawer when clicking citation pills.
