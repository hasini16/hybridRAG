"""Query, citation, latency telemetry, and streaming schemas."""

from typing import Literal

from pydantic import BaseModel, Field

RetrievalMode = Literal["dense_only", "hybrid_rrf", "hybrid_rrf_rerank"]


class QueryRequest(BaseModel):
    """Incoming RAG query request."""

    query: str = Field(min_length=2, max_length=2000)
    mode: RetrievalMode = "hybrid_rrf_rerank"
    top_n: int = Field(default=5, ge=1, le=20)
    use_cache: bool = True


class CitationItem(BaseModel):
    """Verified citation referencing a retrieved chunk and exact quote."""

    chunk_id: str
    document_id: str
    title: str
    page: int | None = None
    quoted_span: str
    verified: bool = True
    overlap_score: float = 1.0


class RetrievedSourcePreview(BaseModel):
    """Context passage preview returned for interactive source inspection."""

    chunk_id: str
    parent_id: str
    document_id: str
    title: str
    page: int | None = None
    section_title: str | None = None
    score: float
    content: str
    char_start: int
    char_end: int


class StageTimingsMs(BaseModel):
    """Per-stage latency telemetry in milliseconds."""

    embed_ms: float = 0.0
    dense_ms: float = 0.0
    sparse_ms: float = 0.0
    fusion_ms: float = 0.0
    rerank_ms: float = 0.0
    llm_ms: float = 0.0
    verify_ms: float = 0.0
    total_ms: float = 0.0


class UsageTelemetry(BaseModel):
    """Token usage and estimated USD cost."""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    estimated_cost_usd: float = 0.0
    model: str = ""


class QueryResponse(BaseModel):
    """Grounded RAG response with verified citations and telemetry."""

    answer: str
    citations: list[CitationItem]
    sources: list[RetrievedSourcePreview]
    grounded: bool
    refused: bool
    refusal_reason: str | None = None
    retrieval_mode: RetrievalMode
    cache_hit: bool = False
    dropped_citation_count: int = 0
    timings_ms: StageTimingsMs
    usage: UsageTelemetry
    request_id: str
