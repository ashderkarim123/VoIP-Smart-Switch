from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class Carrier:
    id: int
    name: str
    priority: int
    enabled: bool
    sip_uri: str


@dataclass
class CarrierMetric:
    carrier_id: int
    calls_total: int
    calls_answered: int
    calls_failed: int
    asr: float
    acd: float
    fail_rate: float
    score: float
    window_start: Optional[datetime] = None


@dataclass
class CallEvent:
    call_id: str
    carrier_id: Optional[int]
    dst: str
    sip_code: int
    sip_reason: str
    start_ts: datetime
    end_ts: datetime
    duration_seconds: int
    answered: bool
    routing_time_ms: int
    kamailio_node: str
