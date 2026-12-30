"""SQL repositories for pgvector dense search, tsvector BM25 search, and QueryLog writes."""

from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ChildChunk, Document, ParentChunk, QueryLog
from app.retrieval.filters import build_acl_conditions


class SearchRepository:
    """Executes tenant- and ACL-scoped dense and sparse SQL retrieval queries."""

    async def dense_search(
        self,
        session: AsyncSession,
        tenant_id: UUID,
        user_roles: list[str],
        query_embedding: list[float],
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        """Cosine similarity search via pgvector HNSW index with mandatory SQL RBAC filter."""
        distance = ChildChunk.embedding.cosine_distance(query_embedding)
        score = (1.0 - distance).label("score")
        stmt = (
            select(
                ChildChunk.id.label("chunk_id"),
                ChildChunk.parent_id,
                ChildChunk.document_id,
                Document.title,
                ChildChunk.page_number,
                ChildChunk.content,
                ChildChunk.char_start,
                ChildChunk.char_end,
                ParentChunk.content.label("parent_content"),
                ParentChunk.section_title,
                score,
            )
            .join(ParentChunk, ChildChunk.parent_id == ParentChunk.id)
            .join(Document, ChildChunk.document_id == Document.id)
            .where(*build_acl_conditions(tenant_id, user_roles))
            .order_by(distance.asc())
            .limit(limit)
        )
        rows = (await session.execute(stmt)).mappings().all()
        return [
            {
                "chunk_id": str(r["chunk_id"]),
                "parent_id": str(r["parent_id"]),
                "document_id": str(r["document_id"]),
                "title": r["title"],
                "page_number": r["page_number"],
                "section_title": r["section_title"],
                "content": r["content"],
                "parent_content": r["parent_content"],
                "char_start": int(r["char_start"]),
                "char_end": int(r["char_end"]),
                "score": round(float(r["score"]), 6),
                "source_channel": "dense",
            }
            for r in rows
        ]

    async def sparse_search(
        self,
        session: AsyncSession,
        tenant_id: UUID,
        user_roles: list[str],
        query_text: str,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        """BM25-style Postgres full-text search via GIN tsvector with mandatory SQL RBAC filter."""
        ts_query = func.websearch_to_tsquery("english", query_text)
        rank = func.ts_rank_cd(ChildChunk.search_vector, ts_query).label("score")
        stmt = (
            select(
                ChildChunk.id.label("chunk_id"),
                ChildChunk.parent_id,
                ChildChunk.document_id,
                Document.title,
                ChildChunk.page_number,
                ChildChunk.content,
                ChildChunk.char_start,
                ChildChunk.char_end,
                ParentChunk.content.label("parent_content"),
                ParentChunk.section_title,
                rank,
            )
            .join(ParentChunk, ChildChunk.parent_id == ParentChunk.id)
            .join(Document, ChildChunk.document_id == Document.id)
            .where(
                *build_acl_conditions(tenant_id, user_roles),
                ChildChunk.search_vector.op("@@")(ts_query),
            )
            .order_by(rank.desc())
            .limit(limit)
        )
        rows = (await session.execute(stmt)).mappings().all()
        return [
            {
                "chunk_id": str(r["chunk_id"]),
                "parent_id": str(r["parent_id"]),
                "document_id": str(r["document_id"]),
                "title": r["title"],
                "page_number": r["page_number"],
                "section_title": r["section_title"],
                "content": r["content"],
                "parent_content": r["parent_content"],
                "char_start": int(r["char_start"]),
                "char_end": int(r["char_end"]),
                "score": round(float(r["score"]), 6),
                "source_channel": "sparse",
            }
            for r in rows
        ]

    async def log_query(self, session: AsyncSession, record: QueryLog) -> None:
        """Persist query telemetry record without failing the main response path."""
        session.add(record)
        await session.commit()
