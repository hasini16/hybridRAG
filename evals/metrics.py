"""Pure retrieval and grounding evaluation metrics: Recall@K, MRR, NDCG@K, percentiles."""

import math


def recall_at_k(retrieved_ids: list[str], expected_ids: set[str], k: int = 5) -> float:
    """Fraction of expected relevant documents appearing in the top-K retrieved results."""
    if not expected_ids:
        return 1.0
    top_k = set(retrieved_ids[:k])
    return len(top_k & expected_ids) / len(expected_ids)


def reciprocal_rank(retrieved_ids: list[str], expected_ids: set[str]) -> float:
    """1 / rank of the first relevant document (1-indexed), or 0.0 if absent."""
    if not expected_ids:
        return 1.0
    for rank, doc_id in enumerate(retrieved_ids, start=1):
        if doc_id in expected_ids:
            return 1.0 / rank
    return 0.0


def ndcg_at_k(retrieved_ids: list[str], expected_ids: set[str], k: int = 5) -> float:
    """Binary-relevance Normalized Discounted Cumulative Gain at cutoff K."""
    if not expected_ids:
        return 1.0
    dcg = 0.0
    for idx, doc_id in enumerate(retrieved_ids[:k], start=1):
        if doc_id in expected_ids:
            dcg += 1.0 / math.log2(idx + 1)
    ideal_hits = min(len(expected_ids), k)
    idcg = sum(1.0 / math.log2(idx + 1) for idx in range(1, ideal_hits + 1))
    return (dcg / idcg) if idcg > 0 else 0.0


def percentile(values: list[float], pct: float) -> float:
    """Linear-interpolated percentile (0-100) over a list of floats."""
    if not values:
        return 0.0
    ordered = sorted(values)
    k = (len(ordered) - 1) * (pct / 100.0)
    low = math.floor(k)
    high = math.ceil(k)
    if low == high:
        return round(ordered[int(k)], 2)
    return round(ordered[low] + (ordered[high] - ordered[low]) * (k - low), 2)
