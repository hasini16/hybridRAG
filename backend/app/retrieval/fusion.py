"""Reciprocal Rank Fusion (RRF) combining dense vector and sparse BM25-style rankings."""

from typing import Any


def reciprocal_rank_fusion(
    ranked_lists: list[list[dict[str, Any]]],
    k: int = 60,
    top_n: int = 20,
    id_key: str = "chunk_id",
) -> list[dict[str, Any]]:
    """Combine multiple ranked result lists using score(d) = sum(1 / (k + rank(d))).

    Ranks are 1-indexed per standard RRF formulation. Duplicate items across lists
    accumulate scores and retain the richest metadata dictionary.
    """
    if k <= 0:
        raise ValueError("RRF constant k must be positive")

    scores: dict[str, float] = {}
    items: dict[str, dict[str, Any]] = {}

    for ranked in ranked_lists:
        seen_in_list: set[str] = set()
        for rank, item in enumerate(ranked, start=1):
            doc_id = str(item[id_key])
            if doc_id in seen_in_list:
                continue
            seen_in_list.add(doc_id)
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank)
            if doc_id not in items:
                items[doc_id] = dict(item)

    fused: list[dict[str, Any]] = []
    for doc_id, rrf_score in sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:top_n]:
        entry = dict(items[doc_id])
        entry["rrf_score"] = round(rrf_score, 6)
        entry["score"] = round(rrf_score, 6)
        fused.append(entry)
    return fused
