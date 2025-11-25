"""Pydantic models for Admin API"""

from pydantic import BaseModel, Field, EmailStr, validator
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


class UserRole(str, Enum):
    admin = "admin"
    operator = "operator"
    viewer = "viewer"


class SeverityLevel(str, Enum):
    info = "info"
    warning = "warning"
    critical = "critical"


class CircuitBreakerStatus(str, Enum):
    closed = "closed"
    open = "open"
    half_open = "half_open"


# ===================== User Models =====================

class UserBase(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr
    full_name: Optional[str] = None
    role: UserRole = UserRole.viewer
    active: bool = True


class UserCreate(UserBase):
    password: str = Field(..., min_length=8)


class UserUpdate(BaseModel):
    email: Optional[EmailStr] = None
    full_name: Optional[str] = None
    role: Optional[UserRole] = None
    active: Optional[bool] = None
    password: Optional[str] = Field(None, min_length=8)


class User(UserBase):
    id: int
    created_at: datetime
    updated_at: datetime
    last_login: Optional[datetime]

    class Config:
        orm_mode = True


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    username: Optional[str] = None
    role: Optional[str] = None


# ===================== Carrier Models =====================

class CarrierBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    sip_uri: str = Field(..., max_length=255)
    priority: int = Field(default=100, ge=0, le=1000)
    enabled: bool = True
    max_daily_calls: int = Field(default=0, ge=0)
    max_concurrent_calls: int = Field(default=100, ge=0)
    auth_username: Optional[str] = None
    auth_password: Optional[str] = None
    description: Optional[str] = None


class CarrierCreate(CarrierBase):
    pass


class CarrierUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    sip_uri: Optional[str] = Field(None, max_length=255)
    priority: Optional[int] = Field(None, ge=0, le=1000)
    enabled: Optional[bool] = None
    max_daily_calls: Optional[int] = Field(None, ge=0)
    max_concurrent_calls: Optional[int] = Field(None, ge=0)
    auth_username: Optional[str] = None
    auth_password: Optional[str] = None
    description: Optional[str] = None


class Carrier(CarrierBase):
    id: int
    created_at: datetime
    updated_at: datetime
    
    # Additional computed fields
    current_score: Optional[float] = None
    current_asr: Optional[float] = None
    current_acd: Optional[float] = None
    current_fail_rate: Optional[float] = None
    circuit_breaker_status: Optional[CircuitBreakerStatus] = None
    active_calls: Optional[int] = None
    today_calls: Optional[int] = None

    class Config:
        orm_mode = True


# ===================== Routing Rule Models =====================

class RoutingRuleType(str, Enum):
    prefix = "prefix"
    time_based = "time_based"
    geo = "geo"
    custom = "custom"


class RoutingRuleBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    rule_type: RoutingRuleType
    priority: int = Field(default=100, ge=0, le=1000)
    enabled: bool = True
    conditions: Dict[str, Any]
    carrier_preferences: Dict[str, List[int]]


class RoutingRuleCreate(RoutingRuleBase):
    pass


class RoutingRule(RoutingRuleBase):
    id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        orm_mode = True


# ===================== Alert Rule Models =====================

class ComparisonOperator(str, Enum):
    greater_than = ">"
    less_than = "<"
    greater_equal = ">="
    less_equal = "<="
    equal = "="
    not_equal = "!="


class AlertRuleBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    metric_type: str = Field(..., max_length=50)
    threshold_value: float
    comparison_operator: ComparisonOperator
    duration_seconds: int = Field(default=60, ge=0)
    severity: SeverityLevel = SeverityLevel.warning
    enabled: bool = True
    notification_channels: Dict[str, List[str]]


class AlertRuleCreate(AlertRuleBase):
    pass


class AlertRule(AlertRuleBase):
    id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        orm_mode = True


# ===================== Metrics Models =====================

class MetricsWindow(str, Enum):
    one_min = "1min"
    five_min = "5min"
    fifteen_min = "15min"
    sixty_min = "60min"
    six_hour = "6hour"
    twenty_four_hour = "24hour"


class CarrierMetrics(BaseModel):
    carrier_id: int
    carrier_name: str
    window_type: MetricsWindow
    window_start: datetime
    window_end: datetime
    calls_total: int
    calls_answered: int
    calls_failed: int
    asr: float
    acd: float
    fail_rate: float
    score: float
    updated_at: datetime


class DashboardStats(BaseModel):
    total_carriers: int
    active_carriers: int
    total_calls_today: int
    active_calls: int
    overall_asr: float
    overall_acd: float
    alerts_active: int
    system_health: str
    top_carriers: List[Dict[str, Any]]
    recent_issues: List[Dict[str, Any]]


class MetricsQuery(BaseModel):
    carrier_ids: Optional[List[int]] = None
    window: MetricsWindow = MetricsWindow.five_min
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    metric_types: Optional[List[str]] = None
    limit: int = Field(default=100, le=1000)
    offset: int = Field(default=0, ge=0)


class RealtimeMetrics(BaseModel):
    timestamp: datetime
    active_calls: int
    calls_per_second: float
    carriers_active: int
    carriers_degraded: int
    carriers_failed: int
    overall_asr: float
    overall_acd: float
    system_load: Dict[str, float]


# ===================== Call Event Models =====================

class CallEvent(BaseModel):
    id: int
    carrier_id: Optional[int]
    carrier_name: Optional[str]
    call_id: str
    from_number: Optional[str]
    to_number: str
    sip_code: Optional[int]
    sip_reason: Optional[str]
    start_ts: datetime
    ring_ts: Optional[datetime]
    answer_ts: Optional[datetime]
    end_ts: Optional[datetime]
    duration_seconds: int
    billing_seconds: int
    answered: bool
    failed: bool
    retry_count: int
    routing_time_ms: Optional[int]
    packet_loss: Optional[float]
    jitter_ms: Optional[float]
    created_at: datetime


# ===================== Audit Log Models =====================

class AuditLogEntry(BaseModel):
    id: int
    user_id: Optional[int]
    username: Optional[str]
    action: str
    entity_type: Optional[str]
    entity_id: Optional[int]
    old_value: Optional[Dict[str, Any]]
    new_value: Optional[Dict[str, Any]]
    ip_address: Optional[str]
    user_agent: Optional[str]
    created_at: datetime


# ===================== System Models =====================

class SystemHealth(BaseModel):
    status: str
    timestamp: datetime
    components: Dict[str, str]
    metrics: Dict[str, Any]


class FailoverEvent(BaseModel):
    id: int
    call_id: str
    original_carrier_id: int
    original_carrier_name: str
    failover_carrier_id: int
    failover_carrier_name: str
    failover_reason: str
    sip_code: Optional[int]
    retry_number: int
    success: bool
    created_at: datetime