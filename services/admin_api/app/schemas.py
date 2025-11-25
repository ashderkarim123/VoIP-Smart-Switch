from __future__ import annotations

from pydantic import BaseModel, Field


class CarrierCreate(BaseModel):
    name: str
    sip_uri: str
    priority: int = Field(ge=1, le=1000, default=100)
    enabled: bool = True
    max_daily_calls: int = 0


class CarrierUpdate(BaseModel):
    name: str | None = None
    sip_uri: str | None = None
    priority: int | None = Field(default=None, ge=1, le=1000)
    enabled: bool | None = None
    max_daily_calls: int | None = None


class OverrideRequest(BaseModel):
    carrier_id: int
    force_score: int = Field(ge=0, le=1000)


class AuditPayload(BaseModel):
    actor: str
    action: str
    target: str | None = None
    payload: dict | None = None
