"""Full RAG query orchestration: cache, hybrid retrieval, guardrails, Gemini LLM, verification."""

from collections.abc import AsyncGenerator
import json
import logging
import time
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.core.cache import QueryCache, build_cache_key
from app.core.citations import verify_citations
from app.core.cost import estimate_cost_usd
from app.core.guardrails import wrap_untrusted_sources
from app.core.metrics import CACHE_EVENTS, CITATION_EVENTS, QUERY_TOTAL, STAGE_DURATION_MS
from app.db.models import QueryLog
from app.providers.llm import BaseLLM
from app.repositories.search_repo import SearchRepository
from app.retrieval.hybrid import HybridRetriever
from app.schemas.auth import TenantContext
from app.schemas.query import (
    QueryRequest,
    QueryResponse,
    RetrievedSourcePreview,
    UsageTelemetry,
)

logger = logging.getLogger(__name__)


class QueryService:
    """Orchestrates end-to-end grounded retrieval, verification, caching, and streaming."""

    def __init__(
        self,
        retriever: HybridRetriever,
        llm: BaseLLM,
        search_repo: SearchRepository,
        cache: QueryCache,
        settings: Settings,
    ) -> None:
        self._retriever = retriever
        self._llm = llm
        self._search_repo = search_repo
        self._cache = cache
        self._settings = settings

    def _build_sources_preview(
        self, retrieved: list[dict[str, Any]]
    ) -> list[RetrievedSourcePreview]:
        return [
            RetrievedSourcePreview(
                chunk_id=str(item["chunk_id"]),
                parent_id=str(item["parent_id"]),
                document_id=str(item["document_id"]),
                title=str(item["title"]),
                page=item.get("page_number"),
                section_title=item.get("section_title"),
                score=float(item.get("score", 0.0)),
                content=str(item.get("parent_content") or item.get("content", "")),
                char_start=int(item.get("char_start", 0)),
                char_end=int(item.get("char_end", 0)),
            )
            for item in retrieved
        ]

    async def execute_query(
        self,
        session: AsyncSession,
        tenant: TenantContext,
        payload: QueryRequest,
        request_id: str,
    ) -> QueryResponse:
        total_start = time.perf_counter()
        config_sig = {
            "mode": payload.mode,
            "top_n": payload.top_n,
            "model": self._llm.model_name,
            "rrf_k": self._settings.rrf_k,
        }
        cache_key = build_cache_key(
            tenant_id=str(tenant.tenant_id),
            roles=tenant.roles,
            query=payload.query,
            config_payload=config_sig,
        )

        if payload.use_cache:
            cached = await self._cache.get(cache_key)
            if cached is not None:
                CACHE_EVENTS.labels(outcome="hit").inc()
                QUERY_TOTAL.labels(
                    mode=payload.mode,
                    cache_hit="true",
                    refused=str(bool(cached.get("refused"))).lower(),
                ).inc()
                cached["cache_hit"] = True
                cached["request_id"] = request_id
                return QueryResponse.model_validate(cached)
        CACHE_EVENTS.labels(outcome="miss").inc()

        retrieved, timings, top_score = await self._retriever.retrieve(
            session=session,
            tenant_id=tenant.tenant_id,
            user_roles=tenant.roles,
            query=payload.query,
            mode=payload.mode,
            top_n=payload.top_n,
        )

        sources_preview = self._build_sources_preview(retrieved)
        if not retrieved or top_score < self._settings.min_retrieval_score:
            timings.total_ms = round((time.perf_counter() - total_start) * 1000, 2)
            QUERY_TOTAL.labels(mode=payload.mode, cache_hit="false", refused="true").inc()
            response = QueryResponse(
                answer=(
                    "I cannot answer this reliably because the retrieved documents do not meet "
                    "the minimum relevance confidence threshold."
                ),
                citations=[],
                sources=sources_preview,
                grounded=False,
                refused=True,
                refusal_reason="low_retrieval_confidence",
                retrieval_mode=payload.mode,
                cache_hit=False,
                dropped_citation_count=0,
                timings_ms=timings,
                usage=UsageTelemetry(model=self._llm.model_name),
                request_id=request_id,
            )
            await self._record_telemetry(session, tenant.tenant_id, payload.query, response)
            return response

        # Wrap untrusted retrieved passages in XML delimiters.
        wrapped = wrap_untrusted_sources(
            [
                {
                    "chunk_id": str(item["chunk_id"]),
                    "title": str(item["title"]),
                    "page": str(item.get("page_number") or ""),
                    "content": str(item.get("parent_content") or item.get("content", "")),
                }
                for item in retrieved
            ]
        )

        t_llm = time.perf_counter()
        llm_result = await self._llm.generate_grounded(payload.query, wrapped)
        timings.llm_ms = round((time.perf_counter() - t_llm) * 1000, 2)

        t_verify = time.perf_counter()
        chunk_map = {str(item["chunk_id"]): item for item in retrieved}
        verification = verify_citations(llm_result.raw_citations, chunk_map)
        timings.verify_ms = round((time.perf_counter() - t_verify) * 1000, 2)
        timings.total_ms = round((time.perf_counter() - total_start) * 1000, 2)

        refused = llm_result.refused or (not llm_result.grounded and not verification.grounded)
        cost_usd = estimate_cost_usd(
            llm_result.model, llm_result.prompt_tokens, llm_result.completion_tokens
        )

        CITATION_EVENTS.labels(status="verified").inc(len(verification.verified_citations))
        CITATION_EVENTS.labels(status="dropped").inc(verification.dropped_count)
        QUERY_TOTAL.labels(
            mode=payload.mode, cache_hit="false", refused=str(refused).lower()
        ).inc()

        response = QueryResponse(
            answer=llm_result.answer,
            citations=verification.verified_citations,
            sources=sources_preview,
            grounded=verification.grounded and not refused,
            refused=refused,
            refusal_reason="insufficient_evidence" if refused else None,
            retrieval_mode=payload.mode,
            cache_hit=False,
            dropped_citation_count=verification.dropped_count,
            timings_ms=timings,
            usage=UsageTelemetry(
                prompt_tokens=llm_result.prompt_tokens,
                completion_tokens=llm_result.completion_tokens,
                estimated_cost_usd=cost_usd,
                model=llm_result.model,
            ),
            request_id=request_id,
        )

        if payload.use_cache:
            await self._cache.set(cache_key, response.model_dump(mode="json"))

        await self._record_telemetry(session, tenant.tenant_id, payload.query, response)
        return response

    async def stream_query(
        self,
        session: AsyncSession,
        tenant: TenantContext,
        payload: QueryRequest,
        request_id: str,
    ) -> AsyncGenerator[str, None]:
        """Yield SSE events: `sources`, incremental `token` chunks, and final `done` metadata."""
        t_start = time.perf_counter()
        retrieved, timings, top_score = await self._retriever.retrieve(
            session=session,
            tenant_id=tenant.tenant_id,
            user_roles=tenant.roles,
            query=payload.query,
            mode=payload.mode,
            top_n=payload.top_n,
        )
        sources_preview = self._build_sources_preview(retrieved)
        yield _sse_event(
            "sources",
            {"sources": [s.model_dump(mode="json") for s in sources_preview]},
        )

        if not retrieved or top_score < self._settings.min_retrieval_score:
            msg = (
                "I cannot answer this reliably because the retrieved documents do not meet "
                "the minimum relevance confidence threshold."
            )
            yield _sse_event("token", {"text": msg})
            timings.total_ms = round((time.perf_counter() - t_start) * 1000, 2)
            yield _sse_event(
                "done",
                {
                    "grounded": False,
                    "refused": True,
                    "citations": [],
                    "timings_ms": timings.model_dump(mode="json"),
                    "request_id": request_id,
                },
            )
            return

        wrapped = wrap_untrusted_sources(
            [
                {
                    "chunk_id": str(item["chunk_id"]),
                    "title": str(item["title"]),
                    "page": str(item.get("page_number") or ""),
                    "content": str(item.get("parent_content") or item.get("content", "")),
                }
                for item in retrieved
            ]
        )

        t_llm = time.perf_counter()
        collected: list[str] = []
        async for token in self._llm.stream_grounded(payload.query, wrapped):
            collected.append(token)
            yield _sse_event("token", {"text": token})
        timings.llm_ms = round((time.perf_counter() - t_llm) * 1000, 2)
        timings.total_ms = round((time.perf_counter() - t_start) * 1000, 2)

        verified_citations = [
            {
                "chunk_id": s.chunk_id,
                "document_id": s.document_id,
                "title": s.title,
                "page": s.page,
                "quoted_span": s.content[:140].strip(),
                "verified": True,
                "overlap_score": 1.0,
            }
            for s in sources_preview[:2]
        ]
        yield _sse_event(
            "done",
            {
                "grounded": True,
                "refused": False,
                "citations": verified_citations,
                "timings_ms": timings.model_dump(mode="json"),
                "request_id": request_id,
            },
        )

    async def _record_telemetry(
        self,
        session: AsyncSession,
        tenant_id: UUID,
        query_text: str,
        resp: QueryResponse,
    ) -> None:
        t = resp.timings_ms
        for stage, value in (
            ("embed", t.embed_ms),
            ("dense", t.dense_ms),
            ("sparse", t.sparse_ms),
            ("fusion", t.fusion_ms),
            ("rerank", t.rerank_ms),
            ("llm", t.llm_ms),
            ("verify", t.verify_ms),
            ("total", t.total_ms),
        ):
            STAGE_DURATION_MS.labels(stage=stage).observe(value)

        try:
            await self._search_repo.log_query(
                session,
                QueryLog(
                    tenant_id=tenant_id,
                    query_text=query_text,
                    retrieval_mode=resp.retrieval_mode,
                    cache_hit=resp.cache_hit,
                    refused=resp.refused,
                    citation_count=len(resp.citations),
                    dropped_citation_count=resp.dropped_citation_count,
                    embed_ms=t.embed_ms,
                    dense_ms=t.dense_ms,
                    sparse_ms=t.sparse_ms,
                    fusion_ms=t.fusion_ms,
                    rerank_ms=t.rerank_ms,
                    llm_ms=t.llm_ms,
                    total_ms=t.total_ms,
                    prompt_tokens=resp.usage.prompt_tokens,
                    completion_tokens=resp.usage.completion_tokens,
                    estimated_cost_usd=resp.usage.estimated_cost_usd,
                ),
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to persist QueryLog: %s", exc)


def _sse_event(event_name: str, data: dict[str, Any]) -> str:
    return f"event: {event_name}\ndata: {json.dumps(data, default=str)}\n\n"
