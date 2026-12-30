# Architecture & Design Trade-Offs

## Ingestion Flow

```mermaid
flowchart TD
    F[PDF / MD / HTML / TXT] --> V[Validate MIME, Extension, Size]
    V --> H[SHA-256 Hash Check]
    H -- Duplicate --> S[Skip Re-embedding]
    H -- New/Updated --> P[Parse Sections + Page Numbers]
    P --> C[Parent-Child Chunking with Char Offsets]
    C --> G[Prompt-Injection Pattern Scan]
    G --> E[Embed Child Chunks]
    E --> DB[(Atomic Replace in Postgres + pgvector)]
    DB --> INV[Invalidate Tenant Redis Cache]
```

## Retrieval & Grounded Generation Flow

```mermaid
flowchart LR
    Q[User Query] --> R[SQL RBAC Filter: tenant_id + allowed_roles]
    R --> D[pgvector HNSW Top-20]
    R --> S[GIN tsvector Top-20]
    D --> F[RRF k=60]
    S --> F
    F --> RR[Rerank Top-20 -> Top-N]
    RR --> PE[Expand & Deduplicate by parent_id]
    PE --> X[Wrap inside <source> XML tags]
    X --> G[Gemini Structured JSON Generation]
    G --> CV[Deterministic Quote & Number Verifier]
```

## Why Hybrid (Dense + Sparse + RRF)?

- **Dense (`pgvector` HNSW cosine)** captures semantic paraphrases and conceptual similarity.
- **Sparse (`tsvector` GIN + `ts_rank_cd`)** guarantees exact matches on error codes (`ERR-PGV-4012`), SKUs, API flags, and function identifiers that embedding models frequently blur.
- **Reciprocal Rank Fusion** computes `score(d) = sum(1 / (k + rank(d)))` with `k=60`, combining heterogeneous ranking scales without fragile min-max score calibration.

## Parent-Child Chunking

Child chunks (`500` chars, `80`-char overlap) keep retrieval precision tight and embeddings focused. Once matched, GroundTruth RAG expands each child to its `2,400`-character parent section (deduplicated by `parent_id`) so Gemini receives complete surrounding context while preserving exact `char_start`/`char_end` offsets for clickable UI citations.

## Security Model

1. **SQL-Layer RBAC:** Every vector and full-text query filters `tenant_id = :tenant_id AND allowed_roles && :user_roles` in PostgreSQL. Unauthorized chunks never enter Python memory, the reranker, or the LLM prompt.
2. **Indirect Prompt-Injection Defense:** Chunks are scanned for override instructions and embedded `<source>`/`<system>` tags are HTML-escaped before wrapping inside explicit XML delimiters.
3. **Deterministic Citation Verification:** Every cited `chunk_id` must exist in the retrieved set, its `quoted_span` must meet token-overlap criteria, and every number in the quote must appear in the source passage.
4. **Low-Confidence Refusal:** Queries below `MIN_RETRIEVAL_SCORE` return an explicit refusal response without fabricating an answer.
