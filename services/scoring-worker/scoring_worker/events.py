from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class KamailioEvent(BaseModel):
    call_id: str
    carrier_id: Optional[int] = Field(default=None)
    dst: str
    sip_code: int
    sip_reason: str
    start_ts: int
    end_ts: int
    duration_seconds: int = 0
    answered: bool = False
    kamailio_node: str
    routing_time_ms: int = 0

    def redis_safe(self) -> dict:
        data = self.model_dump()
        data["duration_seconds"] = max(data["duration_seconds"], 0)
        data["routing_time_ms"] = max(data["routing_time_ms"], 0)
        return data
