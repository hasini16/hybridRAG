# GroundTruth RAG Retrieval Architecture

## Dense Vector Search
GroundTruth RAG stores 384-dimensional normalized embeddings in PostgreSQL using pgvector. An HNSW index configured with `m=16` and `ef_construction=64` enables approximate nearest-neighbor search using cosine distance (`vector_cosine_ops`).

## Sparse Full-Text Search
Exact SKUs, error codes, and function identifiers are indexed using PostgreSQL `tsvector` generated columns with a GIN index. Queries run through `websearch_to_tsquery('english', query)` and are scored with `ts_rank_cd`.

## Reciprocal Rank Fusion (RRF)
Dense top-20 and sparse top-20 candidate lists are merged using `score(d) = sum(1 / (k + rank(d)))` with default constant `RRF_K = 60`. RRF is rank-based and requires no score normalization across heterogeneous retrieval channels.

## Parent-Child Chunking
Documents are split into 2,400-character parent sections for rich LLM context and overlapping 500-character child chunks (80-character overlap) for precise retrieval. At query time, matched child chunks expand to their parent window deduplicated by `parent_id`.

## Security and RBAC
Every SQL query enforces `tenant_id = :tenant_id AND allowed_roles && :user_roles` BEFORE candidates ever reach the reranker or LLM context window. Retrieved passages are wrapped inside `<source id="...">` XML tags to prevent indirect prompt injection.
