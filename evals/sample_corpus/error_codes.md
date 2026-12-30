# Error Codes and Troubleshooting Reference

## ERR-PGV-4012: HNSW Index Build Memory Overflow
Occurs when `maintenance_work_mem` is below 256MB during concurrent pgvector HNSW index creation on tables exceeding 250k vectors. Set `maintenance_work_mem = '512MB'` before running `CREATE INDEX`.

## ERR-AUTH-1044: JWT Signature Verification Failure
Returned with HTTP 401 when `JWT_SECRET_KEY` differs across API replicas or when a bearer token exceeds its 120-minute TTL window.

## ERR-ING-2089: SHA-256 Deduplication Conflict
Indicates an identical document payload already exists under the same `tenant_id`. The ingestion pipeline safely skips re-embedding and returns HTTP 201 with `deduplicated: true`.

## ERR-RED-3015: Cache Invalidation Timeout
Triggered when Redis keyspace scans exceed 2,000ms during bulk document deletion. Increase `REDIS_SOCKET_TIMEOUT` or partition tenants across Redis logical databases.

## ERR-LLM-5008: Gemini API Rate Limit (HTTP 429)
Google AI Studio free-tier quotas enforce requests-per-minute limits. Enable exponential backoff with jitter up to 3 retries before returning HTTP 503.
