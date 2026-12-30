"""Redis query cache keyed by tenant, role hash, normalized query, and config hash."""

import hashlib
import json
import logging
from typing import Any

from redis.asyncio import Redis

logger = logging.getLogger(__name__)


def build_cache_key(
    tenant_id: str,
    roles: list[str],
    query: str,
    config_payload: dict[str, Any],
) -> str:
    """Build deterministic Redis cache key scoped to tenant and RBAC roles."""
    normalized_query = " ".join(query.lower().strip().split())
    role_hash = hashlib.sha256(",".join(sorted(set(roles))).encode("utf-8")).hexdigest()[:12]
    config_hash = hashlib.sha256(
        json.dumps(config_payload, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()[:12]
    query_hash = hashlib.sha256(normalized_query.encode("utf-8")).hexdigest()[:16]
    return f"gt:qcache:{tenant_id}:{role_hash}:{config_hash}:{query_hash}"


class QueryCache:
    """Async Redis cache with tenant-level invalidation on document mutation."""

    def __init__(self, redis_client: Redis | None, enabled: bool = True, ttl_seconds: int = 3600):
        self._redis = redis_client
        self._enabled = enabled and redis_client is not None
        self._ttl = ttl_seconds

    async def get(self, key: str) -> dict[str, Any] | None:
        """Fetch cached query payload if present."""
        if not self._enabled or self._redis is None:
            return None
        try:
            raw = await self._redis.get(key)
            if raw is None:
                return None
            return dict(json.loads(raw))
        except Exception as exc:  # noqa: BLE001
            logger.warning("Redis cache GET failed: %s", exc)
            return None

    async def set(self, key: str, value: dict[str, Any], ttl_seconds: int | None = None) -> None:
        """Store serialized query payload in Redis with TTL."""
        if not self._enabled or self._redis is None:
            return
        try:
            await self._redis.set(
                key,
                json.dumps(value, default=str),
                ex=ttl_seconds or self._ttl,
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Redis cache SET failed: %s", exc)

    async def invalidate_tenant(self, tenant_id: str) -> int:
        """Delete all cached queries belonging to a tenant."""
        if not self._enabled or self._redis is None:
            return 0
        pattern = f"gt:qcache:{tenant_id}:*"
        deleted = 0
        try:
            keys: list[str] = []
            async for key in self._redis.scan_iter(match=pattern, count=200):
                keys.append(key)
            if keys:
                deleted = int(await self._redis.delete(*keys))
        except Exception as exc:  # noqa: BLE001
            logger.warning("Redis cache invalidation failed for %s: %s", tenant_id, exc)
        return deleted
