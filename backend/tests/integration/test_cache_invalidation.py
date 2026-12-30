"""Integration test verifying Redis query cache hit and tenant-level invalidation."""

import pytest
from redis.asyncio import Redis

from app.config import get_settings
from app.core.cache import QueryCache, build_cache_key


@pytest.mark.asyncio
async def test_cache_set_get_and_tenant_invalidation() -> None:
    settings = get_settings()
    redis_client = Redis.from_url(settings.redis_url, decode_responses=True)
    cache = QueryCache(redis_client, enabled=True, ttl_seconds=60)
    try:
        key = build_cache_key("tenant-abc", ["user"], "What is RRF?", {"mode": "hybrid_rrf"})
        await cache.set(key, {"answer": "Reciprocal Rank Fusion"})
        cached = await cache.get(key)
        assert cached == {"answer": "Reciprocal Rank Fusion"}

        deleted = await cache.invalidate_tenant("tenant-abc")
        assert deleted >= 1
        assert await cache.get(key) is None
    finally:
        await redis_client.aclose()
