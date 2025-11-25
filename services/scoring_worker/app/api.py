from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, Depends, Header, HTTPException, Response, status
from sqlalchemy import select, update
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from .config import Settings
from .models import Carrier, CarrierMetric
from .worker import ScoringService


def build_router(service: ScoringService, settings: Settings) -> APIRouter:
    router = APIRouter()

    async def require_token(x_admin_token: str = Header(default="")) -> None:
        if x_admin_token != settings.api.auth_token:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid token")

    @router.get("/healthz")
    async def healthz() -> Dict[str, str]:
        return {"status": "ok"}

    @router.get("/metrics/carriers")
    async def list_carrier_metrics():
        if not service.session_factory:
            raise HTTPException(status_code=500, detail="service not ready")

        async with service.session_factory() as session:
            stmt = (
                select(
                    Carrier.id,
                    Carrier.name,
                    Carrier.priority,
                    Carrier.enabled,
                    CarrierMetric.score,
                    CarrierMetric.asr,
                    CarrierMetric.acd,
                    CarrierMetric.fail_rate,
                    CarrierMetric.calls_total,
                )
                .join(CarrierMetric, CarrierMetric.carrier_id == Carrier.id, isouter=True)
                .order_by(Carrier.priority.desc())
            )
            rows = (await session.execute(stmt)).all()
            payload = []
            for row in rows:
                payload.append(
                    {
                        "carrier_id": row.id,
                        "name": row.name,
                        "enabled": row.enabled,
                        "priority": row.priority,
                        "score": row.score or 0,
                        "asr": row.asr or 0,
                        "acd": row.acd or 0,
                        "fail_rate": row.fail_rate or 0,
                        "calls_total": row.calls_total or 0,
                    }
                )
            return payload

    @router.post("/admin/force_disable", dependencies=[Depends(require_token)])
    async def force_disable(payload: Dict[str, int]):
        return await _toggle_carrier(service, payload, enabled=False)

    @router.post("/admin/force_enable", dependencies=[Depends(require_token)])
    async def force_enable(payload: Dict[str, int]):
        return await _toggle_carrier(service, payload, enabled=True)

    @router.get("/metrics")
    async def metrics_endpoint() -> Response:
        data = generate_latest()
        return Response(content=data, media_type=CONTENT_TYPE_LATEST)

    return router


async def _toggle_carrier(service: ScoringService, payload: Dict[str, int], *, enabled: bool):
    carrier_id = payload.get("carrier_id")
    if not carrier_id:
        raise HTTPException(status_code=400, detail="carrier_id missing")
    if not service.session_factory:
        raise HTTPException(status_code=500, detail="service not ready")

    async with service.session_factory() as session:
        stmt = (
            update(Carrier)
            .where(Carrier.id == carrier_id)
            .values(enabled=enabled)
            .execution_options(synchronize_session="fetch")
        )
        result = await session.execute(stmt)
        if result.rowcount == 0:
            raise HTTPException(status_code=404, detail="carrier not found")
        await session.commit()
    return {"carrier_id": carrier_id, "enabled": enabled}
