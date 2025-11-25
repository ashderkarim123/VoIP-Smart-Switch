from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Dict, Tuple

import redis

from .config import get_settings
from .models import CallEvent


log = logging.getLogger(__name__)

_settings = get_settings()
_REDIS = redis.Redis.from_url(_settings.redis_url, decode_responses=True)
_BUCKET_KEYS = ("calls", "answered", "duration", "errors")


def minute_bucket(ts: datetime | None = None) -> int:
    ref = ts or datetime.now(timezone.utc)
    return int(ref.timestamp() // 60)


def bucket_key(metric: str, carrier_id: int, minute: int) -> str:
    return f"{metric}:{carrier_id}:{minute}"


def _is_error_event(event: CallEvent) -> bool:
    if event.sip_code >= 500:
        return True
    return event.sip_code in {403, 480, 486, 603}


def record_event(event: CallEvent, ttl_minutes: int = _settings.redis_ttl_minutes) -> None:
    minute = minute_bucket(event.end_ts)
    ttl_seconds = ttl_minutes * 60
    pipe = _REDIS.pipeline()
    pipe.incr(bucket_key("calls", event.carrier_id or 0, minute))
    if event.answered:
        pipe.incr(bucket_key("answered", event.carrier_id or 0, minute))
        pipe.incrby(bucket_key("duration", event.carrier_id or 0, minute), max(event.duration_seconds, 0))
    if _is_error_event(event):
        pipe.incr(bucket_key("errors", event.carrier_id or 0, minute))
    for metric in _BUCKET_KEYS:
        pipe.expire(bucket_key(metric, event.carrier_id or 0, minute), ttl_seconds)
    pipe.execute()


def window_totals(carrier_id: int, minutes: int) -> Dict[str, float]:
    now_minute = minute_bucket()
    totals = {"calls": 0, "answered": 0, "duration": 0, "errors": 0}
    pipe = _REDIS.pipeline()
    keys = [bucket_key(metric, carrier_id, m) for m in range(now_minute - minutes + 1, now_minute + 1) for metric in _BUCKET_KEYS]
    for metric in _BUCKET_KEYS:
        for minute in range(now_minute - minutes + 1, now_minute + 1):
            pipe.get(bucket_key(metric, carrier_id, minute))
    raw_values = pipe.execute()
    idx = 0
    for metric in _BUCKET_KEYS:
        for _ in range(minutes):
            value = raw_values[idx]
            idx += 1
            if value is None:
                continue
            totals[metric] += int(value)
    return totals


def redis_client() -> redis.Redis:
    return _REDIS
