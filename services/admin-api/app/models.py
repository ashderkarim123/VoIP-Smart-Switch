from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class User(BaseModel):
    id: int
    username: str
    role: str


class CarrierIn(BaseModel):
    name: str
    sip_uri: str
    priority: int = 100
    enabled: bool = True
    max_daily_calls: int = 0
    region: Optional[str] = "global"
    cost_per_min: float = 0.0
    notes: Optional[str] = None


class CarrierUpdate(BaseModel):
    priority: Optional[int] = None
    enabled: Optional[bool] = None
    max_daily_calls: Optional[int] = None
    notes: Optional[str] = None


class OverrideRequest(BaseModel):
    carrier_id: int
    campaign: Optional[str] = None
    forced_destination: Optional[str] = None
    minutes: int = 30
    reason: str = "manual override"


class AuditRecord(BaseModel):
    id: int
    username: str
    action: str
    target: Optional[str]
    payload: Optional[dict]
    created_at: datetime
