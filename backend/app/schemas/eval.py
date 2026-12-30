"""Evaluation benchmark report schemas."""

from pydantic import BaseModel


class EvalConfigResult(BaseModel):
    """Metrics produced for a single retrieval configuration."""

    mode: str
    recall_at_5: float
    mrr: float
    ndcg_at_5: float
    citation_validity_rate: float
    refusal_accuracy: float
    p50_latency_ms: float
    p95_latency_ms: float
    cost_per_1k_queries_usd: float
    sample_count: int


class EvalReportResponse(BaseModel):
    """A/B evaluation report comparing dense, hybrid RRF, and reranked configs."""

    generated_at: str
    dataset_path: str
    total_questions: int
    answerable_questions: int
    ood_questions: int
    results: list[EvalConfigResult]
    notes: str | None = None
