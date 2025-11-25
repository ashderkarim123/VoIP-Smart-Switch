import json
import os

from fastapi import Depends, FastAPI, Header, HTTPException, Path, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, update

from .database import get_session
from .models import AuditLog, Base, Carrier, CarrierMetric, Dispatcher, engine
from .schemas import CarrierCreate, CarrierUpdate, OverrideRequest

ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "changeme")

Base.metadata.create_all(bind=engine)

app = FastAPI(title="ICR Admin API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def require_token(x_admin_token: str = Header(default="")) -> str:
    if x_admin_token != ADMIN_TOKEN:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid admin token")
    return x_admin_token


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/carriers", dependencies=[Depends(require_token)])
def list_carriers():
    with get_session() as session:
        stmt = select(Carrier)
        rows = session.execute(stmt).scalars().all()
        return [
            {
                "carrier_id": row.id,
                "name": row.name,
                "sip_uri": row.sip_uri,
                "priority": row.priority,
                "enabled": row.enabled,
                "max_daily_calls": row.max_daily_calls,
            }
            for row in rows
        ]


@app.post("/carriers", dependencies=[Depends(require_token)], status_code=201)
def create_carrier(payload: CarrierCreate):
    with get_session() as session:
        carrier = Carrier(**payload.model_dump())
        session.add(carrier)
        session.flush()
        dispatcher = Dispatcher(
            setid=1,
            destination=carrier.sip_uri,
            flags=carrier.priority,
            attrs=f"carrier_id={carrier.id};priority={carrier.priority}",
            description=f"{carrier.name} auto",
        )
        session.add(dispatcher)
        _audit(session, actor="admin", action="create_carrier", target=str(carrier.id), payload=payload.model_dump())
        return {
            "carrier_id": carrier.id,
            "name": carrier.name,
            "sip_uri": carrier.sip_uri,
            "priority": carrier.priority,
            "enabled": carrier.enabled,
        }


@app.patch("/carriers/{carrier_id}", dependencies=[Depends(require_token)])
def update_carrier(payload: CarrierUpdate, carrier_id: int = Path(...)):
    with get_session() as session:
        stmt = (
            update(Carrier)
            .where(Carrier.id == carrier_id)
            .values({k: v for k, v in payload.model_dump(exclude_none=True).items()})
            .execution_options(synchronize_session="fetch")
        )
        result = session.execute(stmt)
        if result.rowcount == 0:
            raise HTTPException(status_code=404, detail="carrier not found")
        session.flush()
        if payload.priority is not None:
            session.execute(
                update(Dispatcher)
                .where(Dispatcher.attrs.like(f"%carrier_id={carrier_id}%"))
                .values(flags=payload.priority)
            )
        _audit(session, actor="admin", action="update_carrier", target=str(carrier_id), payload=payload.model_dump())
        return {"carrier_id": carrier_id, "updated": True}


@app.post("/overrides/route", dependencies=[Depends(require_token)])
def override_route(payload: OverrideRequest):
    with get_session() as session:
        result = (
            session.query(Dispatcher)
            .filter(Dispatcher.attrs.like(f"%carrier_id={payload.carrier_id}%"))
            .update({"flags": payload.force_score}, synchronize_session=False)
        )
        if result == 0:
            raise HTTPException(status_code=404, detail="dispatcher entry not found")
        _audit(
            session,
            actor="admin",
            action="override_route",
            target=str(payload.carrier_id),
            payload=payload.model_dump(),
        )
        return {"carrier_id": payload.carrier_id, "flags": payload.force_score}


@app.get("/metrics", dependencies=[Depends(require_token)])
def metrics():
    with get_session() as session:
        stmt = select(CarrierMetric)
        rows = session.execute(stmt).scalars().all()
        return [
            {
                "carrier_id": row.carrier_id,
                "asr": row.asr,
                "acd": row.acd,
                "fail_rate": row.fail_rate,
                "score": row.score,
                "updated_at": row.updated_at.isoformat() if row.updated_at else None,
            }
            for row in rows
        ]


def _audit(session, actor: str, action: str, target: str, payload: dict):
    log = AuditLog(actor=actor, action=action, target=target, payload=json.dumps(payload))
    session.add(log)
