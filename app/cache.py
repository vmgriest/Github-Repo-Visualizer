import json
import logging
from typing import Any

try:
    from redis.asyncio import Redis
except ModuleNotFoundError:  # pragma: no cover - supports lightweight local runs
    Redis = None

from app.config import Settings

logger = logging.getLogger(__name__)


class Cache:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._redis: Any | None = None

    async def connect(self) -> None:
        if Redis is None:
            logger.info("redis package is not installed, continuing without cache")
            return
        try:
            self._redis = Redis.from_url(self.settings.redis_url, decode_responses=True)
            await self._redis.ping()
        except Exception as exc:  # pragma: no cover - depends on local service availability
            logger.info("Redis unavailable, continuing without cache: %s", exc)
            self._redis = None

    async def get(self, key: str) -> dict[str, Any] | None:
        if self._redis is None:
            return None
        raw = await self._redis.get(key)
        if not raw:
            return None
        return json.loads(raw)

    async def set(self, key: str, value: dict[str, Any]) -> None:
        if self._redis is None:
            return
        await self._redis.setex(key, self.settings.cache_ttl_seconds, json.dumps(value))

    async def close(self) -> None:
        if self._redis is not None:
            await self._redis.aclose()
