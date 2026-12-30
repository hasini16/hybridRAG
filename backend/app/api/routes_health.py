"""Health checks (/health/live, /health/ready) and Prometheus /metrics endpoint."""

from fastapi import APIRouter, Request, Response, status
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app.db.session import check_db_and_pgvector

router = APIRouter(tags=["observability"])


@router.get("/health/live")
async def health_live() -> dict[str, str]:
    """Liveness probe confirming the API event loop is responsive."""
    return {"status": "alive"}


@router.get("/health/ready")
async def health_ready(request: Request) -> JSONResponse:
    """Readiness probe verifying PostgreSQL + pgvector extension + Redis connectivity."""
    db_ok, db_detail = await check_db_and_pgvector()

    redis_ok = True
    redis_detail = "disabled"
    redis_client = getattr(request.app.state, "redis", None)
    if redis_client is not None:
        try:
            pong = await redis_client.ping()
            redis_ok = bool(pong)
            redis_detail = "ok" if redis_ok else "no pong"
        except Exception as exc:  # noqa: BLE001
            redis_ok = False
            redis_detail = str(exc)

    ready = db_ok and redis_ok
    payload = {
        "status": "ready" if ready else "degraded",
        "checks": {
            "postgres_pgvector": {"ok": db_ok, "detail": db_detail},
            "redis": {"ok": redis_ok, "detail": redis_detail},
        },
    }
    return JSONResponse(
        status_code=status.HTTP_200_OK if ready else status.HTTP_503_SERVICE_UNAVAILABLE,
        content=payload,
    )


@router.get("/metrics")
async def prometheus_metrics() -> Response:
    """Expose Prometheus metrics in text exposition format."""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
