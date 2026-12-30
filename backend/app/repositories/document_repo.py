"""Data access repository for documents and atomic parent/child chunk replacement."""

from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ChildChunk, Document, ParentChunk
from app.ingestion.chunker import ParentChunkDraft


class DocumentRepository:
    """Manages Document metadata, hash deduplication, and atomic chunk indexing."""

    async def find_by_hash(
        self, session: AsyncSession, tenant_id: UUID, content_hash: str
    ) -> Document | None:
        stmt = select(Document).where(
            Document.tenant_id == tenant_id,
            Document.content_hash == content_hash,
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def find_by_filename(
        self, session: AsyncSession, tenant_id: UUID, source_filename: str
    ) -> Document | None:
        stmt = select(Document).where(
            Document.tenant_id == tenant_id,
            Document.source_filename == source_filename,
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_for_tenant(self, session: AsyncSession, tenant_id: UUID) -> list[Document]:
        stmt = (
            select(Document)
            .where(Document.tenant_id == tenant_id)
            .order_by(Document.updated_at.desc())
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def get_for_tenant(
        self, session: AsyncSession, tenant_id: UUID, document_id: UUID
    ) -> Document | None:
        stmt = select(Document).where(
            Document.tenant_id == tenant_id,
            Document.id == document_id,
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def upsert_with_chunks(
        self,
        session: AsyncSession,
        tenant_id: UUID,
        title: str,
        source_filename: str,
        content_type: str,
        content_hash: str,
        allowed_roles: list[str],
        parents: list[ParentChunkDraft],
        child_embeddings: list[list[float]],
        existing_doc: Document | None = None,
    ) -> tuple[Document, int, int]:
        """Atomically create or replace a document and all of its parent/child chunks."""
        roles = sorted(set(allowed_roles)) or ["user", "admin"]

        if existing_doc is not None:
            await session.execute(
                delete(ParentChunk).where(ParentChunk.document_id == existing_doc.id)
            )
            doc = existing_doc
            doc.title = title
            doc.content_type = content_type
            doc.content_hash = content_hash
            doc.allowed_roles = roles
            doc.status = "INDEXING"
            doc.error_message = None
        else:
            doc = Document(
                tenant_id=tenant_id,
                title=title,
                source_filename=source_filename,
                content_type=content_type,
                content_hash=content_hash,
                allowed_roles=roles,
                status="INDEXING",
            )
            session.add(doc)
        await session.flush()

        emb_idx = 0
        child_count = 0
        for p_draft in parents:
            parent_row = ParentChunk(
                document_id=doc.id,
                tenant_id=tenant_id,
                section_title=p_draft.section_title,
                page_number=p_draft.page_number,
                content=p_draft.content,
                token_count=p_draft.token_count,
                chunk_index=p_draft.chunk_index,
            )
            session.add(parent_row)
            await session.flush()

            for c_draft in p_draft.children:
                child_row = ChildChunk(
                    parent_id=parent_row.id,
                    document_id=doc.id,
                    tenant_id=tenant_id,
                    allowed_roles=roles,
                    content=c_draft.content,
                    page_number=c_draft.page_number,
                    char_start=c_draft.char_start,
                    char_end=c_draft.char_end,
                    embedding=child_embeddings[emb_idx],
                )
                session.add(child_row)
                emb_idx += 1
                child_count += 1

        doc.chunk_count = child_count
        doc.status = "READY"
        await session.commit()
        await session.refresh(doc)
        return doc, len(parents), child_count

    async def delete_for_tenant(
        self, session: AsyncSession, tenant_id: UUID, document_id: UUID
    ) -> bool:
        doc = await self.get_for_tenant(session, tenant_id, document_id)
        if doc is None:
            return False
        await session.delete(doc)
        await session.commit()
        return True
