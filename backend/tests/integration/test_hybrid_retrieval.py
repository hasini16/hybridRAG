"""Integration test confirming sparse BM25 + RRF surfaces exact error codes reliably."""

import uuid

import pytest

from app.config import get_settings
from app.db.session import AsyncSessionLocal
from app.ingestion.pipeline import prepare_document_ingestion
from app.providers.embeddings import DeterministicHashEmbedder
from app.providers.reranker import LexicalOverlapReranker
from app.repositories.document_repo import DocumentRepository
from app.repositories.search_repo import SearchRepository
from app.repositories.tenant_repo import TenantRepository
from app.retrieval.hybrid import HybridRetriever


@pytest.mark.asyncio
async def test_hybrid_retrieves_exact_identifier() -> None:
    settings = get_settings()
    embedder = DeterministicHashEmbedder(dim=settings.embedding_dim)
    reranker = LexicalOverlapReranker()
    tenant_repo = TenantRepository()
    doc_repo = DocumentRepository()
    search_repo = SearchRepository()
    retriever = HybridRetriever(search_repo, embedder, reranker, settings)

    async with AsyncSessionLocal() as session:
        tenant = await tenant_repo.create(
            session, f"hyb-{uuid.uuid4().hex[:8]}@example.com", "hashed", default_role="user"
        )
        doc_bytes = (
            b"Error ERR-PGV-4012 indicates HNSW index build memory overflow. "
            b"Set maintenance_work_mem to 512MB."
        )
        prepared = await prepare_document_ingestion(doc_bytes, "errors.txt", embedder, settings)
        await doc_repo.upsert_with_chunks(
            session=session,
            tenant_id=tenant.id,
            title="Error Codes",
            source_filename="errors.txt",
            content_type="text/plain",
            content_hash=prepared.content_hash,
            allowed_roles=["user"],
            parents=prepared.parents,
            child_embeddings=prepared.child_embeddings,
        )

        hits, timings, _ = await retriever.retrieve(
            session=session,
            tenant_id=tenant.id,
            user_roles=["user"],
            query="ERR-PGV-4012",
            mode="hybrid_rrf",
            top_n=3,
        )
        assert len(hits) >= 1
        assert "ERR-PGV-4012" in hits[0]["content"]
        assert timings.sparse_ms >= 0.0
