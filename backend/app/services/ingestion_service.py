"""Document ingestion service orchestrating validation, dedup, indexing, and cache invalidation."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.core.cache import QueryCache
from app.core.guardrails import validate_upload
from app.core.metrics import INGESTION_DOCUMENTS
from app.ingestion.pipeline import compute_sha256, prepare_document_ingestion
from app.providers.embeddings import BaseEmbedder
from app.repositories.document_repo import DocumentRepository
from app.schemas.document import DocumentDeleteResponse, DocumentSummary, DocumentUploadResponse


class IngestionService:
    """High-level orchestration for document uploads, deduplication, and deletion."""

    def __init__(
        self,
        doc_repo: DocumentRepository,
        embedder: BaseEmbedder,
        cache: QueryCache,
        settings: Settings,
    ) -> None:
        self._repo = doc_repo
        self._embedder = embedder
        self._cache = cache
        self._settings = settings

    async def ingest_upload(
        self,
        session: AsyncSession,
        tenant_id: UUID,
        filename: str,
        content_type: str | None,
        content: bytes,
        allowed_roles: list[str],
        title: str | None = None,
    ) -> DocumentUploadResponse:
        safe_name = validate_upload(
            filename=filename,
            content_type=content_type,
            size_bytes=len(content),
            max_mb=self._settings.max_upload_size_mb,
        )
        content_hash = compute_sha256(content)

        # Deduplicate unchanged documents per tenant.
        duplicate = await self._repo.find_by_hash(session, tenant_id, content_hash)
        if duplicate is not None:
            INGESTION_DOCUMENTS.labels(status="deduplicated").inc()
            return DocumentUploadResponse(
                document=DocumentSummary.model_validate(duplicate),
                deduplicated=True,
                message="Skipped unchanged document (SHA-256 match).",
            )

        existing_by_name = await self._repo.find_by_filename(session, tenant_id, safe_name)
        prepared = await prepare_document_ingestion(
            content=content,
            filename=safe_name,
            embedder=self._embedder,
            settings=self._settings,
        )

        doc_title = (title or safe_name).strip()
        doc, parent_count, child_count = await self._repo.upsert_with_chunks(
            session=session,
            tenant_id=tenant_id,
            title=doc_title,
            source_filename=safe_name,
            content_type=content_type or "application/octet-stream",
            content_hash=prepared.content_hash,
            allowed_roles=allowed_roles,
            parents=prepared.parents,
            child_embeddings=prepared.child_embeddings,
            existing_doc=existing_by_name,
        )
        await self._cache.invalidate_tenant(str(tenant_id))
        INGESTION_DOCUMENTS.labels(status="indexed").inc()

        return DocumentUploadResponse(
            document=DocumentSummary.model_validate(doc),
            deduplicated=False,
            replaced_previous=existing_by_name is not None,
            parent_chunk_count=parent_count,
            child_chunk_count=child_count,
            message=(
                f"Indexed {parent_count} parent sections and {child_count} child chunks"
                + (
                    f" ({prepared.flagged_injection_chunks} flagged for injection patterns)."
                    if prepared.flagged_injection_chunks
                    else "."
                )
            ),
        )

    async def list_documents(
        self, session: AsyncSession, tenant_id: UUID
    ) -> list[DocumentSummary]:
        docs = await self._repo.list_for_tenant(session, tenant_id)
        return [DocumentSummary.model_validate(d) for d in docs]

    async def delete_document(
        self, session: AsyncSession, tenant_id: UUID, document_id: UUID
    ) -> DocumentDeleteResponse:
        deleted = await self._repo.delete_for_tenant(session, tenant_id, document_id)
        if not deleted:
            raise LookupError("Document not found.")
        invalidated = await self._cache.invalidate_tenant(str(tenant_id))
        return DocumentDeleteResponse(
            deleted_id=document_id,
            cache_entries_invalidated=invalidated,
        )
