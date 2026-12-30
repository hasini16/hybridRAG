"""Document ingestion and management schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class DocumentSummary(BaseModel):
    """Public metadata returned for uploaded documents."""

    id: UUID
    title: str
    source_filename: str
    content_type: str
    content_hash: str
    allowed_roles: list[str]
    status: str
    chunk_count: int
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DocumentUploadResponse(BaseModel):
    """Response returned after document upload or deduplication check."""

    document: DocumentSummary
    deduplicated: bool = False
    replaced_previous: bool = False
    parent_chunk_count: int = 0
    child_chunk_count: int = 0
    message: str = Field(default="Document indexed successfully")


class DocumentDeleteResponse(BaseModel):
    """Response returned after document deletion."""

    deleted_id: UUID
    cache_entries_invalidated: int
