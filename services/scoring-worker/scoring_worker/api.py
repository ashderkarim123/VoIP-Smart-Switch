from __future__ import annotations

import logging
from datetime import datetime

from fastapi import Depends, FastAPI, Header, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import text

from .config import get_settings
from .db import get_db_session
from .events import KamailioEvent
from .mq_consumer import RabbitConsumer, RabbitPublisher
from .processor import scoring_cycle_with_metrics
from .scheduler import RepeatingTimer

log = logging.getLogger(__name__)
settings = get_settings()

app = FastAPI(title="ICRS Scoring Worker", version="1.0.0")
publisher = RabbitPublisher()
consumer = RabbitConsumer(handler=lambda evt: None)  # placeholder, replaced on startup
scheduler = RepeatingTimer(settings.scheduler_interval_seconds, scoring_cycle_with_metrics, name="scoring-scheduler")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def require_admin(x_admin_key: str = Header(...)) -> None:
    if x_admin_key != settings.admin_api_key:
        raise HTTPException(status_code=401, detail="invalid admin key")


def require_kamailio_token(x_kamailio_token: str = Header(...)) -> None:
    if x_kamailio_token != settings.kamailio_event_token:
        raise HTTPException(status_code=401, detail="invalid kamailio token")


@app.on_event("startup")
def startup_event() -> None:
    global consumer
    from .processor import handle_event  # imported here to avoid circular import

    consumer = RabbitConsumer(handler=handle_event)
    consumer.start()
    if not scheduler.is_alive():
        scheduler.start()
    log.info("Scoring worker started")


@app.on_event("shutdown")
def shutdown_event() -> None:
    consumer.stop()
    scheduler.stop()
    publisher.close()


@app.post("/events/kamailio", status_code=202)
def ingest_event(event: KamailioEvent, _: None = Depends(require_kamailio_token)) -> dict:
    publisher.publish(event.redis_safe())
    return {"status": "queued"}


@app.get("/metrics/carriers")
def list_carrier_metrics(_: None = Depends(require_admin)) -> list[dict]:
    with get_db_session() as session:
        rows = session.execute(
            text(
                """
                SELECT c.id, c.name, c.priority, c.enabled, cm.asr, cm.acd, cm.fail_rate, cm.score,
                       cm.calls_total, cm.calls_answered, cm.calls_failed, cm.updated_at
                FROM carriers c
                LEFT JOIN carrier_metrics cm ON cm.carrier_id = c.id
                ORDER BY cm.score DESC
                """
            )
        ).mappings()
        return [dict(row) for row in rows]


@app.post("/admin/force_disable")
def force_disable(body: dict, _: None = Depends(require_admin)) -> dict:
    carrier_id = int(body["carrier_id"])
    reason = body.get("reason", "manual override")
    with get_db_session() as session:
        session.execute(text("UPDATE carriers SET enabled = 0 WHERE id = :id"), {"id": carrier_id})
        session.execute(
            text("UPDATE dispatcher SET flags = 0 WHERE attrs LIKE :attr"),
            {"attr": f"%carrier_id={carrier_id}%"},
        )
        session.execute(
            text("INSERT INTO carrier_overrides (carrier_id, reason, active, created_by) VALUES (:cid, :reason, 1, 'admin-api')"),
            {"cid": carrier_id, "reason": reason},
        )
    return {"status": "disabled", "carrier_id": carrier_id}


@app.post("/admin/force_enable")
def force_enable(body: dict, _: None = Depends(require_admin)) -> dict:
    carrier_id = int(body["carrier_id"])
    priority = int(body.get("priority", 100))
    with get_db_session() as session:
        session.execute(text("UPDATE carriers SET enabled = 1, priority = :priority WHERE id = :id"), {"id": carrier_id, "priority": priority})
        session.execute(
            text("DELETE FROM carrier_overrides WHERE carrier_id = :cid"),
            {"cid": carrier_id},
        )
    return {"status": "enabled", "carrier_id": carrier_id, "priority": priority}


@app.get("/health/liveness")
def liveness() -> dict:
    return {"status": "ok", "time": datetime.utcnow().isoformat()}


@app.get("/health/readiness")
def readiness() -> dict:
    with get_db_session() as session:
        session.execute(text("SELECT 1"))
    return {"status": "ready"}


@app.get("/metrics")
def prometheus_metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
