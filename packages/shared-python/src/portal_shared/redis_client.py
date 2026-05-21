from typing import Optional

import redis.asyncio as redis

from portal_shared.config import Settings

_pool: Optional[redis.Redis] = None


async def get_redis(settings: Settings) -> redis.Redis:
    global _pool
    if _pool is None:
        _pool = redis.from_url(settings.redis_url, decode_responses=True)
    return _pool


async def cache_get(settings: Settings, key: str) -> Optional[str]:
    r = await get_redis(settings)
    return await r.get(key)


async def cache_set(settings: Settings, key: str, value: str, ttl: int = 300) -> None:
    r = await get_redis(settings)
    await r.setex(key, ttl, value)


async def idempotency_check(settings: Settings, key: str, ttl: int = 86400) -> bool:
    """Returns True if key is new (not seen), False if duplicate."""
    r = await get_redis(settings)
    result = await r.set(f"idempotency:{key}", "1", nx=True, ex=ttl)
    return result is not None


async def counter_incr(settings: Settings, key: str, ttl: int = 7200) -> int:
    """Increment a counter key; set TTL on first increment. Returns new count."""
    r = await get_redis(settings)
    pipe = r.pipeline()
    pipe.incr(key)
    pipe.expire(key, ttl, nx=True)
    results = await pipe.execute()
    return int(results[0])
