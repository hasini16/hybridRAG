"""FastAPI application factory, lifespan hooks, middleware, and router registration."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import logging
import uuid

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from redis.asyncio import Redis

from app.api import routes_auth, routes_documents, routes_evals, routes_health, routes_query
from app.config import get_settings
from app.logging_config import configure_logging, request_id_var
from app.providers.embeddings import build_embedder
from app.providers.llm import build_llm
from app.providers.reranker import build_reranker

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Initialize shared Redis client and pluggable ML/LLM providers on startup."""
    settings = get_settings()
    configure_logging(settings.log_level)

    redis_client: Redis | None = None
    if settings.cache_enabled:
        try:
            redis_client = Redis.from_url(settings.redis_url, decode_responses=True)
            await redis_client.ping()
            logger.info("Connected to Redis cache")
        except Exception as exc:  # noqa: BLE001
            logger.warning("Redis unavailable at startup; continuing without cache: %s", exc)
            redis_client = None

    app.state.redis = redis_client
    app.state.embedder = build_embedder(settings)
    app.state.reranker = build_reranker(settings)
    app.state.llm = build_llm(settings)
    logger.info(
        "GroundTruth RAG started (llm=%s, embeddings=%s, reranker=%s)",
        settings.llm_provider,
        settings.embedding_provider,
        settings.reranker_provider,
    )

    yield

    if redis_client is not None:
        await redis_client.aclose()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description="Evaluation-First Hybrid Retrieval & Citation Engine",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    )

    @app.middleware("http")
    async def attach_request_id(request: Request, call_next) -> Response:  # type: ignore[no-untyped-def]
        req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = req_id
        token = request_id_var.set(req_id)
        try:
            response: Response = await call_next(request)
            response.headers["X-Request-ID"] = req_id
            return response
        finally:
            request_id_var.reset(token)

    app.include_router(routes_health.router)
    app.include_router(routes_auth.router)
    app.include_router(routes_documents.router)
    app.include_router(routes_query.router)
    app.include_router(routes_evals.router)
    return app


app = create_app()
