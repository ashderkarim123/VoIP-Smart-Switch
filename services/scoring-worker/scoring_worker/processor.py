from __future__ import annotations
import logging
from datetime import datetime
from typing import Dict

from sqlalchemy import text

from .config import get_settings, get_weight_config
from .db import get_db_session
from .events import KamailioEvent
from .metrics import CARRIER_SCORE_GAUGE, EVENTS_PROCESSED, SCORING_RUN_DURATION
from .models import CallEvent
from .redis_metrics import record_event, window_totals
from .scoring import ScoreResult, blend_scores


log = logging.getLogger(__name__)
settings = get_settings()
weights = get_weight_config()


_INSERT_CALL_SQL = text(
    """
    INSERT INTO call_events (
        carrier_id, call_id, dst, sip_code, sip_reason,
        start_ts, end_ts, duration_seconds, answered, routing_time_ms, kamailio_node
    ) VALUES (
        :carrier_id, :call_id, :dst, :sip_code, :sip_reason,
        :start_ts, :end_ts, :duration_seconds, :answered, :routing_time_ms, :kamailio_node
    )
    """
)

_SELECT_CARRIERS_SQL = text(
    "SELECT id, name, priority, enabled, sip_uri FROM carriers"
)

_UPDATE_METRICS_SQL = text(
    """
    INSERT INTO carrier_metrics (carrier_id, window_start, calls_total, calls_answered, calls_failed, asr, acd, fail_rate, score)
    VALUES (:carrier_id, :window_start, :calls_total, :calls_answered, :calls_failed, :asr, :acd, :fail_rate, :score)
    ON DUPLICATE KEY UPDATE
      window_start = VALUES(window_start),
      calls_total = VALUES(calls_total),
      calls_answered = VALUES(calls_answered),
      calls_failed = VALUES(calls_failed),
      asr = VALUES(asr),
      acd = VALUES(acd),
      fail_rate = VALUES(fail_rate),
      score = VALUES(score)
    """
)

_UPDATE_DISPATCHER_SQL = text(
    """
    UPDATE dispatcher SET flags = :flags WHERE attrs LIKE :carrier_attr
    """
)


def _to_call_event(evt: KamailioEvent) -> CallEvent:
    start_dt = datetime.utcfromtimestamp(evt.start_ts)
    end_dt = datetime.utcfromtimestamp(evt.end_ts)
    return CallEvent(
        call_id=evt.call_id,
        carrier_id=evt.carrier_id,
        dst=evt.dst,
        sip_code=evt.sip_code,
        sip_reason=evt.sip_reason,
        start_ts=start_dt,
        end_ts=end_dt,
        duration_seconds=max(evt.duration_seconds, 0),
        answered=evt.answered,
        routing_time_ms=max(evt.routing_time_ms, 0),
        kamailio_node=evt.kamailio_node,
    )


def handle_event(evt: KamailioEvent) -> None:
    record = _to_call_event(evt)
    with get_db_session() as session:
        session.execute(
            _INSERT_CALL_SQL,
            {
                "carrier_id": record.carrier_id,
                "call_id": record.call_id,
                "dst": record.dst,
                "sip_code": record.sip_code,
                "sip_reason": record.sip_reason,
                "start_ts": record.start_ts,
                "end_ts": record.end_ts,
                "duration_seconds": record.duration_seconds,
                "answered": 1 if record.answered else 0,
                "routing_time_ms": record.routing_time_ms,
                "kamailio_node": record.kamailio_node,
            },
        )
    record_event(record)
    EVENTS_PROCESSED.labels(status="ok").inc()


def _flags_from_score(score: float) -> int:
    return int(max(score * 10, 0))


def run_scoring_cycle(now: datetime | None = None) -> Dict[int, ScoreResult]:
    stats: Dict[int, ScoreResult] = {}
    with get_db_session() as session:
        carriers = session.execute(_SELECT_CARRIERS_SQL).all()
        now_ts = now or datetime.utcnow()
        for carrier in carriers:
            carrier_id = carrier.id
            priority = carrier.priority
            short_totals = window_totals(carrier_id, weights.short_minutes)
            long_totals = window_totals(carrier_id, weights.long_minutes)
            result = blend_scores(short_totals, long_totals, priority, weights)
            stats[carrier_id] = result
            session.execute(
                _UPDATE_METRICS_SQL,
                {
                    "carrier_id": carrier_id,
                    "window_start": now_ts,
                    "calls_total": result.calls_total,
                    "calls_answered": result.calls_answered,
                    "calls_failed": result.calls_failed,
                    "asr": result.asr,
                    "acd": result.acd,
                    "fail_rate": result.fail_rate,
                    "score": result.score,
                },
            )
            session.execute(
                _UPDATE_DISPATCHER_SQL,
                {
                    "flags": _flags_from_score(result.score),
                    "carrier_attr": f"%carrier_id={carrier_id}%",
                },
            )
            CARRIER_SCORE_GAUGE.labels(str(carrier_id), carrier.name).set(result.score)
    return stats


def scoring_cycle_with_metrics(now: datetime | None = None) -> Dict[int, ScoreResult]:
    with SCORING_RUN_DURATION.time():
        return run_scoring_cycle(now)
