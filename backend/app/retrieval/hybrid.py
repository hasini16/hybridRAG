"""Hybrid retrieval orchestration: Dense + Sparse + RRF + Reranking + Parent expansion."""

import time
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.providers.embeddings import BaseEmbedder
from app.providers.reranker import BaseReranker
from app.repositories.search_repo import SearchRepository
from app.retrieval.fusion import reciprocal_rank_fusion
from app.schemas.query import RetrievalMode, StageTimingsMs


def expand_and_deduplicate_parents(
    candidates: list[dict[str, Any]],
    top_n: int,
) -> list[dict[str, Any]]:
    """Deduplicate retrieved child chunks by parent_id while keeping highest-scoring hit."""
    seen_parents: set[str] = set()
    expanded: list[dict[str, Any]] = []
    for cand in candidates:
        parent_id = str(cand.get("parent_id", cand.get("chunk_id")))
        if parent_id in seen_parents:
            continue
        seen_parents.add(parent_id)
        expanded.append(cand)
        if len(expanded) >= top_n:
            break
    return expanded


class HybridRetriever:
    """Coordinates dense pgvector search, sparse tsvector search, RRF, and reranking."""

    def __init__(
        self,
        search_repo: SearchRepository,
        embedder: BaseEmbedder,
        reranker: BaseReranker,
        settings: Settings,
    ) -> None:
        self._repo = search_repo
        self._embedder = embedder
        self._reranker = reranker
        self._settings = settings

    async def retrieve(
        self,
        session: AsyncSession,
        tenant_id: UUID,
        user_roles: list[str],
        query: str,
        mode: RetrievalMode,
        top_n: int,
    ) -> tuple[list[dict[str, Any]], StageTimingsMs, float]:
        """Run retrieval pipeline returning expanded passages, stage timings, and top score."""
        timings = StageTimingsMs()

        # 1. Embed query
        t0 = time.perf_counter()
        query_vector = await self._embedder.embed_query(query)
        timings.embed_ms = round((time.perf_counter() - t0) * 1000, 2)

        # 2. Dense vector search (always SQL-scoped by tenant + ACL)
        t_dense = time.perf_counter()
        dense_hits = await self._repo.dense_search(
            session=session,
            tenant_id=tenant_id,
            user_roles=user_roles,
            query_embedding=query_vector,
            limit=self._settings.dense_top_k,
        )
        timings.dense_ms = round((time.perf_counter() - t_dense) * 1000, 2)

        if mode == "dense_only":
            expanded = expand_and_deduplicate_parents(dense_hits, top_n=top_n)
            top_score = float(expanded[0]["score"]) if expanded else 0.0
            return expanded, timings, top_score

        # 3. Sparse keyword search (identical SQL tenant + ACL filter)
        t_sparse = time.perf_counter()
        sparse_hits = await self._repo.sparse_search(
            session=session,
            tenant_id=tenant_id,
            user_roles=user_roles,
            query_text=query,
            limit=self._settings.sparse_top_k,
        )
        timings.sparse_ms = round((time.perf_counter() - t_sparse) * 1000, 2)

        # 4. Reciprocal Rank Fusion
        t_fusion = time.perf_counter()
        fused = reciprocal_rank_fusion(
            ranked_lists=[dense_hits, sparse_hits],
            k=self._settings.rrf_k,
            top_n=self._settings.rerank_top_k,
        )
        timings.fusion_ms = round((time.perf_counter() - t_fusion) * 1000, 2)

        if mode == "hybrid_rrf":
            expanded = expand_and_deduplicate_parents(fused, top_n=top_n)
            best_dense = float(dense_hits[0]["score"]) if dense_hits else 0.0
            best_signal = max(best_dense, float(expanded[0]["score"]) if expanded else 0.0)
            return expanded, timings, best_signal

        # 5. Cross-encoder reranking
        t_rerank = time.perf_counter()
        reranked = await self._reranker.rerank(query=query, candidates=fused, top_n=top_n * 2)
        timings.rerank_ms = round((time.perf_counter() - t_rerank) * 1000, 2)

        expanded = expand_and_deduplicate_parents(reranked, top_n=top_n)
        best_dense = float(dense_hits[0]["score"]) if dense_hits else 0.0
        best_signal = max(best_dense, float(expanded[0]["score"]) if expanded else 0.0)
        return expanded, timings, best_signal
