from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Any, Dict

from fastapi import Depends, FastAPI, HTTPException, Path
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import text

from .config import get_settings
from .db import get_session
from .models import CarrierIn, CarrierUpdate, OverrideRequest, User
from .security import (
    create_access_token,
    get_user_with_hash,
    require_role,
    verify_password,
)

settings = get_settings()
app = FastAPI(title="ICRS Admin API", version="1.0.0")


def _log_action(username: str, action: str, target: str | None, payload: Dict[str, Any] | None = None) -> None:
    payload_json = json.dumps(payload) if payload else None
    with get_session() as session:
        session.execute(
            text("INSERT INTO audit_logs (username, action, target, payload) VALUES (:u, :a, :t, :p)"),
            {"u": username, "a": action, "t": target, "p": payload_json},
        )


@app.post("/auth/token")
def login(form_data: OAuth2PasswordRequestForm = Depends()):
    user_row = get_user_with_hash(form_data.username)
    if not user_row or not verify_password(form_data.password, user_row["password_hash"]):
        raise HTTPException(status_code=401, detail="invalid credentials")
    token = create_access_token(user_row["username"], user_row["role"])
    _log_action(user_row["username"], "login", target=None, payload=None)
    return {"access_token": token, "token_type": "bearer", "role": user_row["role"]}


@app.get("/carriers")
def list_carriers(user: User = Depends(require_role("viewer"))):
    with get_session() as session:
        rows = session.execute(text("SELECT * FROM carriers ORDER BY priority DESC")).mappings()
        return [dict(row) for row in rows]


@app.post("/carriers")
def create_carrier(payload: CarrierIn, user: User = Depends(require_role("admin"))):
    with get_session() as session:
        session.execute(
            text(
                """
                INSERT INTO carriers (name, sip_uri, priority, enabled, max_daily_calls, region, cost_per_min, notes)
                VALUES (:name, :sip_uri, :priority, :enabled, :max_daily_calls, :region, :cost_per_min, :notes)
                """
            ),
            payload.model_dump(),
        )
    _log_action(user.username, "create_carrier", payload.name, payload.model_dump())
    return {"status": "created", "carrier": payload.name}


@app.patch("/carriers/{carrier_id}")
def update_carrier(
    carrier_id: int = Path(...),
    payload: CarrierUpdate | None = None,
    user: User = Depends(require_role("analyst")),
):
    if payload is None:
        raise HTTPException(status_code=400, detail="no fields to update")
    fields = {k: v for k, v in payload.model_dump().items() if v is not None}
    if not fields:
        raise HTTPException(status_code=400, detail="no updates supplied")
    assignments = ", ".join(f"{col} = :{col}" for col in fields.keys())
    params = fields | {"id": carrier_id}
    with get_session() as session:
        session.execute(text(f"UPDATE carriers SET {assignments} WHERE id = :id"), params)
    _log_action(user.username, "update_carrier", str(carrier_id), fields)
    return {"status": "updated", "carrier_id": carrier_id}


@app.post("/carriers/{carrier_id}/enable")
def enable_carrier(carrier_id: int, user: User = Depends(require_role("analyst"))):
    with get_session() as session:
        session.execute(text("UPDATE carriers SET enabled = 1 WHERE id = :id"), {"id": carrier_id})
    _log_action(user.username, "enable_carrier", str(carrier_id), None)
    return {"status": "enabled", "carrier_id": carrier_id}


@app.post("/carriers/{carrier_id}/disable")
def disable_carrier(carrier_id: int, user: User = Depends(require_role("analyst"))):
    with get_session() as session:
        session.execute(text("UPDATE carriers SET enabled = 0 WHERE id = :id"), {"id": carrier_id})
    _log_action(user.username, "disable_carrier", str(carrier_id), None)
    return {"status": "disabled", "carrier_id": carrier_id}


@app.get("/metrics/carriers")
def carrier_metrics(user: User = Depends(require_role("viewer"))):
    with get_session() as session:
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


@app.post("/overrides")
def create_override(payload: OverrideRequest, user: User = Depends(require_role("analyst"))):
    expires = datetime.utcnow() + timedelta(minutes=payload.minutes)
    with get_session() as session:
        session.execute(
            text(
                """
                INSERT INTO carrier_overrides (carrier_id, campaign, forced_destination, reason, expires_at, created_by)
                VALUES (:carrier_id, :campaign, :forced_destination, :reason, :expires_at, :created_by)
                """
            ),
            {
                "carrier_id": payload.carrier_id,
                "campaign": payload.campaign,
                "forced_destination": payload.forced_destination,
                "reason": payload.reason,
                "expires_at": expires,
                "created_by": user.username,
            },
        )
    _log_action(user.username, "create_override", str(payload.carrier_id), payload.model_dump())
    return {"status": "override_created", "expires_at": expires.isoformat()}


@app.get("/audit/logs")
def audit_logs(limit: int = 50, user: User = Depends(require_role("admin"))):
    with get_session() as session:
        rows = session.execute(text("SELECT * FROM audit_logs ORDER BY created_at DESC LIMIT :limit"), {"limit": limit}).mappings()
        return [dict(row) for row in rows]
