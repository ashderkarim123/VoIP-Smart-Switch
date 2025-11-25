from __future__ import annotations

import time
from typing import Dict, Iterable, Tuple

from redis.asyncio import Redis


def epoch_minute(ts: float | None = None) -> int:
    return int((ts or time.time()) // 60)


def bucket_key(prefix: str, carrier_id: int, minute: int) -> str:
    return f"{prefix}:{carrier_id}:{minute}"


async def increment_buckets(
    redis: Redis,
    carrier_id: int,
    *,
    answered: bool,
    duration: int,
    sip_code: int,
    ttl: int,
) -> None:
    minute = epoch_minute()
    pipe = redis.pipeline()
    pipe.incr(bucket_key("calls", carrier_id, minute), 1)
    if answered:
        pipe.incr(bucket_key("answered", carrier_id, minute), 1)
        pipe.incrby(bucket_key("duration", carrier_id, minute), max(duration, 0))
    if sip_code >= 400:
        pipe.incr(bucket_key("errors", carrier_id, minute), 1)
    for prefix in ("calls", "answered", "duration", "errors"):
        pipe.expire(bucket_key(prefix, carrier_id, minute), ttl)
    await pipe.execute()


async def aggregate_window(
    redis: Redis,
    carrier_id: int,
    minutes: int,
) -> Dict[str, float]:
    now = epoch_minute()
    stats = {"calls": 0, "answered": 0, "duration": 0, "errors": 0}
    keys = []
    for offset in range(minutes):
        minute = now - offset
        keys.extend(
            [
                bucket_key("calls", carrier_id, minute),
                bucket_key("answered", carrier_id, minute),
                bucket_key("duration", carrier_id, minute),
                bucket_key("errors", carrier_id, minute),
            ]
        )
    values = await redis.mget(keys)
    for idx in range(0, len(keys), 4):
        stats["calls"] += int(values[idx] or 0)
        stats["answered"] += int(values[idx + 1] or 0)
        stats["duration"] += int(values[idx + 2] or 0)
        stats["errors"] += int(values[idx + 3] or 0)
    return stats
