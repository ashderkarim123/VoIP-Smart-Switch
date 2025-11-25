"""Pydantic schemas for Admin API"""
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


# Carrier schemas
class CarrierBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    sip_uri: str = Field(..., min_length=1, max_length=255)
    priority: int = Field(100, ge=0, le=200)
    enabled: bool = True
    max_concurrent_calls: int = Field(0, ge=0)
    max_daily_calls: int = Field(0, ge=0)
    cost_per_minute: float = Field(0.0, ge=0.0)
    region: str = Field("US", max_length=50)


class CarrierCreate(CarrierBase):
    pass


class CarrierUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    sip_uri: Optional[str] = Field(None, min_length=1, max_length=255)
    priority: Optional[int] = Field(None, ge=0, le=200)
    enabled: Optional[bool] = None
    max_concurrent_calls: Optional[int] = Field(None, ge=0)
    max_daily_calls: Optional[int] = Field(None, ge=0)
    cost_per_minute: Optional[float] = Field(None, ge=0.0)
    region: Optional[str] = Field(None, max_length=50)


class CarrierResponse(CarrierBase):
    id: int
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class CarrierWithMetrics(CarrierResponse):
    score: Optional[float] = None
    asr: Optional[float] = None
    acd: Optional[float] = None
    fail_rate: Optional[float] = None
    calls_total: Optional[int] = None
    circuit_breaker_state: Optional[str] = None
    dispatcher_flags: Optional[int] = None


# Dispatcher schemas
class DispatcherUpdate(BaseModel):
    flags: Optional[int] = Field(None, ge=0, le=100)
    priority: Optional[int] = Field(None, ge=0)


# Routing override schemas
class RoutingOverrideBase(BaseModel):
    rule_name: str = Field(..., min_length=1, max_length=100)
    pattern: str = Field(..., min_length=1, max_length=100)
    carrier_id: int
    priority: int = Field(100, ge=0)
    enabled: bool = True
    valid_from: Optional[datetime] = None
    valid_until: Optional[datetime] = None


class RoutingOverrideCreate(RoutingOverrideBase):
    pass


class RoutingOverrideUpdate(BaseModel):
    rule_name: Optional[str] = Field(None, min_length=1, max_length=100)
    pattern: Optional[str] = Field(None, min_length=1, max_length=100)
    carrier_id: Optional[int] = None
    priority: Optional[int] = Field(None, ge=0)
    enabled: Optional[bool] = None
    valid_from: Optional[datetime] = None
    valid_until: Optional[datetime] = None


class RoutingOverrideResponse(RoutingOverrideBase):
    id: int
    created_by: str
    created_at: datetime
    
    class Config:
        from_attributes = True


# Statistics schemas
class CarrierStats(BaseModel):
    carrier_id: int
    carrier_name: str
    calls_total: int
    calls_answered: int
    calls_failed: int
    asr: float
    acd: float
    fail_rate: float
    score: float


class SystemStats(BaseModel):
    total_carriers: int
    enabled_carriers: int
    disabled_carriers: int
    total_calls: int
    total_answered: int
    average_asr: float
    timestamp: datetime


# Action schemas
class ActionResponse(BaseModel):
    status: str
    message: str
    timestamp: datetime
