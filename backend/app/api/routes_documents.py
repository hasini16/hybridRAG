"""Document upload, listing, and deletion endpoints with tenant scoping and ACL roles."""

from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_tenant, get_db, get_ingestion_service
from app.schemas.auth import TenantContext
from app.schemas.document import (
    DocumentDeleteResponse,
    DocumentSummary,
    DocumentUploadResponse,
)
from app.services.ingestion_service import IngestionService

router = APIRouter(prefix="/api/v1/documents", tags=["documents"])


@router.post("/upload", response_model=DocumentUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    allowed_roles: str = Form(default="user,admin"),
    tenant: TenantContext = Depends(get_current_tenant),
    session: AsyncSession = Depends(get_db),
    service: IngestionService = Depends(get_ingestion_service),
) -> DocumentUploadResponse:
    """Upload and index a PDF, Markdown, HTML, or TXT file with SHA-256 deduplication."""
    content = await file.read()
    roles = [r.strip() for r in allowed_roles.split(",") if r.strip()]
    try:
        return await service.ingest_upload(
            session=session,
            tenant_id=tenant.tenant_id,
            filename=file.filename or "document.txt",
            content_type=file.content_type,
            content=content,
            allowed_roles=roles,
            title=title,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("", response_model=list[DocumentSummary])
async def list_documents(
    tenant: TenantContext = Depends(get_current_tenant),
    session: AsyncSession = Depends(get_db),
    service: IngestionService = Depends(get_ingestion_service),
) -> list[DocumentSummary]:
    """List all documents belonging to the authenticated tenant."""
    return await service.list_documents(session, tenant.tenant_id)


@router.delete("/{document_id}", response_model=DocumentDeleteResponse)
async def delete_document(
    document_id: UUID,
    tenant: TenantContext = Depends(get_current_tenant),
    session: AsyncSession = Depends(get_db),
    service: IngestionService = Depends(get_ingestion_service),
) -> DocumentDeleteResponse:
    """Delete a document and its indexed chunks, invalidating tenant query cache."""
    try:
        return await service.delete_document(session, tenant.tenant_id, document_id)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
