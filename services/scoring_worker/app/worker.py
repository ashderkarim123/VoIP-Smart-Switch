from __future__ import annotations

import json
import logging
import time
from datetime import datetime
from typing import Any, Dict

import aio_pika
from prometheus_client import Counter, Gauge, Histogram
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine

from .config import Settings
from .models import Base, Carrier, CarrierMetric, CallEvent
from .redis_buckets import aggregate_window, increment_buckets
from .scoring import MetricWindow, blend_scores, compute_score

logger = logging.getLogger(__name__)

event_counter = Counter("carrier_events_total", "Total call events processed", ["carrier_id"])
failover_counter = Counter("carrier_failovers_total", "Failover events", ["carrier_id"])
score_histogram = Histogram("score_compute_seconds", "Time to compute carrier score")
dispatcher_flags = Gauge("dispatcher_flags", "Latest dispatcher flag value", ["carrier_id"])
carrier_asr_gauge = Gauge("carrier_asr", "Answer seize ratio per carrier", ["carrier_id"])
carrier_acd_gauge = Gauge("carrier_acd", "Average call duration per carrier", ["carrier_id"])
carrier_fail_rate_gauge = Gauge("carrier_fail_rate", "Fail rate per carrier", ["carrier_id"])
routing_time_hist = Histogram(
    "routing_time_ms",
    "Routing selection latency reported by Kamailio (ms)",
    buckets=(10, 20, 50, 75, 100, 150, 200, 300, 400, 600, 800, 1000),
)


class ScoringService:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.redis: Redis | None = None
        self.engine: AsyncEngine | None = None
        self.session_factory: async_sessionmaker | None = None
        self.rabbit_conn: aio_pika.RobustConnection | None = None
        self.channel: aio_pika.abc.AbstractChannel | None = None
        self.queue: aio_pika.abc.AbstractRobustQueue | None = None

    async def start(self) -> None:
        logger.info("Starting scoring service")
        self.redis = Redis.from_url(self.settings.redis.url, encoding="utf-8", decode_responses=True)
        self.engine = create_async_engine(self.settings.mysql.dsn, echo=False, pool_pre_ping=True)
        self.session_factory = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        self.rabbit_conn = await aio_pika.connect_robust(self.settings.rabbitmq.url)
        self.channel = await self.rabbit_conn.channel()
        await self.channel.set_qos(prefetch_count=self.settings.rabbitmq.prefetch)
        self.queue = await self.channel.declare_queue(self.settings.rabbitmq.queue, durable=True)
        await self.queue.consume(self._handle_message, no_ack=False)

    async def stop(self) -> None:
        logger.info("Stopping scoring service")
        if self.channel:
            await self.channel.close()
        if self.rabbit_conn:
            await self.rabbit_conn.close()
        if self.redis:
            await self.redis.close()
        if self.engine:
            await self.engine.dispose()

    async def _handle_message(self, message: aio_pika.abc.AbstractIncomingMessage) -> None:
        async with message.process(requeue=True):
            payload = json.loads(message.body.decode("utf-8"))
            await self.process_event(payload)

    async def process_event(self, payload: Dict[str, Any]) -> None:
        if not self.session_factory or not self.redis:
            raise RuntimeError("Service not initialized")

        carrier_id = payload.get("carrier_id")
        if not carrier_id:
            logger.warning("Ignoring event without carrier_id: %s", payload)
            return

        answered = bool(payload.get("answered"))
        duration = int(payload.get("duration_seconds") or 0)
        sip_code = int(payload.get("sip_code") or 0)

        start = time.perf_counter()

        await increment_buckets(
            self.redis,
            carrier_id,
            answered=answered,
            duration=duration,
            sip_code=sip_code,
            ttl=self.settings.redis.bucket_ttl_seconds,
        )

        async with self.session_factory() as session:
            event = CallEvent(
                carrier_id=carrier_id,
                call_id=payload.get("call_id"),
                dst=payload.get("dst"),
                sip_code=sip_code,
                sip_reason=payload.get("sip_reason"),
                start_ts=datetime.fromtimestamp(payload.get("start_ts") or time.time()),
                end_ts=datetime.fromtimestamp(payload.get("end_ts") or time.time()),
                duration_seconds=duration,
                answered=answered,
            )
            session.add(event)

            carrier = await session.get(Carrier, carrier_id)
            if not carrier:
                logger.warning("Carrier %s not found in DB", carrier_id)
                await session.commit()
                return

            windows = self.settings.windows
            short_stats = await aggregate_window(self.redis, carrier_id, minutes=windows.short_minutes)
            long_stats = await aggregate_window(self.redis, carrier_id, minutes=windows.long_minutes)

            short_score = compute_score(
                MetricWindow(**short_stats),
                priority=carrier.priority,
                weights=self.settings.weights,
            )
            long_score = compute_score(
                MetricWindow(**long_stats),
                priority=carrier.priority,
                weights=self.settings.weights,
            )

            breaker_active = await self._handle_circuit_breaker(
                carrier_id, short_stats["calls"], short_stats["errors"]
            )

            final_score = 0.0 if breaker_active else blend_scores(short_score, long_score, windows)

            await self._upsert_metrics(
                session,
                carrier_id=carrier_id,
                stats=short_stats,
                score=final_score,
            )
            await self._update_dispatcher(session, carrier_id, final_score if carrier.enabled else 0)
            await session.commit()

        duration = time.perf_counter() - start
        score_histogram.observe(duration)
        event_counter.labels(carrier_id=str(carrier_id)).inc()
        if payload.get("failover"):
            failover_counter.labels(carrier_id=str(carrier_id)).inc()
        if payload.get("routing_time_ms") is not None:
            routing_time_hist.observe(float(payload["routing_time_ms"]))

    async def _handle_circuit_breaker(self, carrier_id: int, attempts: int, errors: int) -> bool:
        if not self.redis:
            return False

        key = f"cb:{carrier_id}"
        existing = await self.redis.get(key)
        if existing:
            return True

        if attempts == 0:
            return False

        fail_rate = errors / attempts
        cfg = self.settings.circuit_breaker
        if attempts >= cfg.min_attempts and fail_rate >= cfg.fail_rate_threshold:
            await self.redis.setex(key, cfg.cooldown_minutes * 60, 1)
            logger.warning(
                "Circuit breaker tripped for carrier %s (fail_rate=%s attempts=%s)",
                carrier_id,
                fail_rate,
                attempts,
            )
            return True
        return False

    async def _upsert_metrics(self, session, carrier_id: int, stats: Dict[str, int], score: float) -> None:
        asr = (stats["answered"] / stats["calls"]) if stats["calls"] else 0
        acd = (stats["duration"] / stats["answered"]) if stats["answered"] else 0
        fail_rate = (stats["errors"] / stats["calls"]) if stats["calls"] else 0

        stmt = mysql_insert(CarrierMetric).values(
            carrier_id=carrier_id,
            window_start=datetime.utcnow(),
            calls_total=stats["calls"],
            calls_answered=stats["answered"],
            calls_failed=stats["errors"],
            asr=asr,
            acd=acd,
            fail_rate=fail_rate,
            score=score,
        )
        update_stmt = stmt.on_duplicate_key_update(
            window_start=stmt.inserted.window_start,
            calls_total=stmt.inserted.calls_total,
            calls_answered=stmt.inserted.calls_answered,
            calls_failed=stmt.inserted.calls_failed,
            asr=stmt.inserted.asr,
            acd=stmt.inserted.acd,
            fail_rate=stmt.inserted.fail_rate,
            score=stmt.inserted.score,
        )
        await session.execute(update_stmt)
        carrier_asr_gauge.labels(carrier_id=str(carrier_id)).set(asr)
        carrier_acd_gauge.labels(carrier_id=str(carrier_id)).set(acd)
        carrier_fail_rate_gauge.labels(carrier_id=str(carrier_id)).set(fail_rate)

    async def _update_dispatcher(self, session, carrier_id: int, score: float) -> None:
        flags = max(int(score), 0)
        pattern = f"%carrier_id={carrier_id}%"
        await session.execute(
            text("UPDATE dispatcher SET flags = :flags WHERE attrs LIKE :pattern"),
            {"flags": flags, "pattern": pattern},
        )
        dispatcher_flags.labels(carrier_id=str(carrier_id)).set(flags)
        logger.info("Updated dispatcher for carrier %s -> flags %s", carrier_id, flags)
