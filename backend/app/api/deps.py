"""FastAPI dependency injection providers for DB, Redis, Auth, and Services."""

from collections.abc import AsyncGenerator
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.core.cache import QueryCache
from app.core.security import decode_access_token
from app.db.session import get_db_session
from app.logging_config import tenant_id_var
from app.repositories.document_repo import DocumentRepository
from app.repositories.search_repo import SearchRepository
from app.repositories.tenant_repo import TenantRepository
from app.retrieval.hybrid import HybridRetriever
from app.schemas.auth import TenantContext
from app.services.auth_service import AuthService
from app.services.ingestion_service import IngestionService
from app.services.query_service import QueryService

bearer_scheme = HTTPBearer(auto_error=False)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async for session in get_db_session():
        yield session


def get_redis(request: Request) -> Redis | None:
    return getattr(request.app.state, "redis", None)


def get_cache(
    request: Request, settings: Settings = Depends(get_settings)
) -> QueryCache:
    return QueryCache(
        redis_client=get_redis(request),
        enabled=settings.cache_enabled,
        ttl_seconds=settings.cache_ttl_seconds,
    )


async def get_current_tenant(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> TenantContext:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer token.",
        )
    try:
        claims = decode_access_token(credentials.credentials)
        tenant_id = UUID(str(claims["sub"]))
        tenant_id_var.set(str(tenant_id))
        return TenantContext(
            tenant_id=tenant_id,
            email=str(claims.get("email", "")),
            roles=[str(r) for r in claims.get("roles", ["user"])],
        )
    except (ValueError, KeyError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc


def get_auth_service() -> AuthService:
    return AuthService(TenantRepository())


def get_ingestion_service(
    request: Request,
    cache: QueryCache = Depends(get_cache),
    settings: Settings = Depends(get_settings),
) -> IngestionService:
    return IngestionService(
        doc_repo=DocumentRepository(),
        embedder=request.app.state.embedder,
        cache=cache,
        settings=settings,
    )


def get_query_service(
    request: Request,
    cache: QueryCache = Depends(get_cache),
    settings: Settings = Depends(get_settings),
) -> QueryService:
    search_repo = SearchRepository()
    retriever = HybridRetriever(
        search_repo=search_repo,
        embedder=request.app.state.embedder,
        reranker=request.app.state.reranker,
        settings=settings,
    )
    return QueryService(
        retriever=retriever,
        llm=request.app.state.llm,
        search_repo=search_repo,
        cache=cache,
        settings=settings,
    )
