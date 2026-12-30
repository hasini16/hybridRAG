"""Grounded query and Server-Sent Events (SSE) streaming endpoints."""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_tenant, get_db, get_query_service
from app.schemas.auth import TenantContext
from app.schemas.query import QueryRequest, QueryResponse
from app.services.query_service import QueryService

router = APIRouter(prefix="/api/v1/query", tags=["query"])


@router.post("", response_model=QueryResponse)
async def run_query(
    payload: QueryRequest,
    request: Request,
    tenant: TenantContext = Depends(get_current_tenant),
    session: AsyncSession = Depends(get_db),
    service: QueryService = Depends(get_query_service),
) -> QueryResponse:
    """Execute hybrid retrieval, reranking, grounded generation, and citation verification."""
    request_id = getattr(request.state, "request_id", "unknown")
    return await service.execute_query(session, tenant, payload, request_id)


@router.post("/stream")
async def stream_query(
    payload: QueryRequest,
    request: Request,
    tenant: TenantContext = Depends(get_current_tenant),
    session: AsyncSession = Depends(get_db),
    service: QueryService = Depends(get_query_service),
) -> StreamingResponse:
    """Stream retrieved sources, incremental answer tokens, and verified citation metadata."""
    request_id = getattr(request.state, "request_id", "unknown")
    return StreamingResponse(
        service.stream_query(session, tenant, payload, request_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
