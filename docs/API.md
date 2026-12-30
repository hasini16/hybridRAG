# API Reference

Base URL: `http://localhost:8000` (local) or your Render service URL.

All `/api/v1/*` endpoints except `/api/v1/auth/register` and `/api/v1/auth/login` require:

```http
Authorization: Bearer <JWT_ACCESS_TOKEN>
```

| Method | Path | Description |
| :--- | :--- | :--- |
| `GET` | `/health/live` | Liveness probe |
| `GET` | `/health/ready` | Checks PostgreSQL, `pgvector` extension, and Redis |
| `GET` | `/metrics` | Prometheus text exposition metrics |
| `POST` | `/api/v1/auth/register` | Create tenant account & return JWT |
| `POST` | `/api/v1/auth/login` | Authenticate & return JWT |
| `GET` | `/api/v1/auth/me` | Return decoded tenant identity & roles |
| `POST` | `/api/v1/documents/upload` | Multipart upload (`.pdf`, `.md`, `.txt`, `.html`) |
| `GET` | `/api/v1/documents` | List tenant documents |
| `DELETE` | `/api/v1/documents/{id}` | Delete document & invalidate tenant cache |
| `POST` | `/api/v1/query` | Structured JSON grounded response with citations & timings |
| `POST` | `/api/v1/query/stream` | SSE stream (`sources`, `token`, `done`) |
| `GET` | `/api/v1/evals/latest` | Latest A/B evaluation JSON report |

## Example `curl` Commands

```bash
# 1. Register
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"dev@example.com","password":"strongpassword123","default_role":"admin"}'

# 2. Upload Markdown document
curl -X POST http://localhost:8000/api/v1/documents/upload \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@evals/sample_corpus/error_codes.md" \
  -F "allowed_roles=user,admin"

# 3. Query (JSON)
curl -X POST http://localhost:8000/api/v1/query \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"query":"What does ERR-PGV-4012 mean?","mode":"hybrid_rrf_rerank","top_n":5}'
```

## SSE Streaming Schema (`POST /api/v1/query/stream`)

1. `event: sources` → `{"sources": [RetrievedSourcePreview...]}`
2. `event: token` → `{"text": "..."}` (emitted incrementally)
3. `event: done` → `{"grounded": true, "refused": false, "citations": [...], "timings_ms": {...}, "request_id": "..."}`
