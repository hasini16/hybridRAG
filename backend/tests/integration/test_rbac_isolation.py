"""Integration test proving unauthorized roles receive ZERO chunks in dense and sparse search."""

import uuid

import pytest

from app.config import get_settings
from app.db.session import AsyncSessionLocal
from app.providers.embeddings import DeterministicHashEmbedder
from app.repositories.document_repo import DocumentRepository
from app.repositories.search_repo import SearchRepository
from app.repositories.tenant_repo import TenantRepository
from app.ingestion.pipeline import prepare_document_ingestion


@pytest.mark.asyncio
async def test_rbac_blocks_admin_chunks_from_viewer() -> None:
    settings = get_settings()
    embedder = DeterministicHashEmbedder(dim=settings.embedding_dim)
    tenant_repo = TenantRepository()
    doc_repo = DocumentRepository()
    search_repo = SearchRepository()

    async with AsyncSessionLocal() as session:
        tenant = await tenant_repo.create(
            session, f"rbac-{uuid.uuid4().hex[:8]}@example.com", "hashed", default_role="admin"
        )
        secret_bytes = b"Top secret executive bonus pool ERR-EXEC-9999 is 420000."
        prepared = await prepare_document_ingestion(secret_bytes, "secret.txt", embedder, settings)
        await doc_repo.upsert_with_chunks(
            session=session,
            tenant_id=tenant.id,
            title="Executive Secret",
            source_filename="secret.txt",
            content_type="text/plain",
            content_hash=prepared.content_hash,
            allowed_roles=["admin"],
            parents=prepared.parents,
            child_embeddings=prepared.child_embeddings,
        )

        q_vec = await embedder.embed_query("ERR-EXEC-9999 executive bonus pool")
        viewer_dense = await search_repo.dense_search(session, tenant.id, ["viewer"], q_vec, limit=5)
        viewer_sparse = await search_repo.sparse_search(
            session, tenant.id, ["viewer"], "ERR-EXEC-9999", limit=5
        )
        assert viewer_dense == []
        assert viewer_sparse == []

        admin_sparse = await search_repo.sparse_search(
            session, tenant.id, ["admin"], "ERR-EXEC-9999", limit=5
        )
        assert len(admin_sparse) == 1
