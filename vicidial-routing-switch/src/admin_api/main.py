#!/usr/bin/env python3
"""
Admin API for Intelligent Call Routing Switch
Provides REST API for carrier management, metrics, and system control
"""

from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from contextlib import asynccontextmanager
import structlog
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
import os

from database import Database
from models import (
    Carrier, CarrierCreate, CarrierUpdate,
    User, UserCreate, Token,
    RoutingRule, RoutingRuleCreate,
    AlertRule, AlertRuleCreate,
    DashboardStats, MetricsQuery
)
from auth import (
    authenticate_user, create_access_token,
    get_current_user, get_current_admin_user,
    get_password_hash, ACCESS_TOKEN_EXPIRE_MINUTES
)
from metrics_service import MetricsService
from audit_logger import AuditLogger

# Configure structured logging
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.JSONRenderer()
    ],
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifecycle"""
    # Startup
    logger.info("Starting Admin API")
    app.state.db = Database()
    await app.state.db.connect()
    app.state.metrics = MetricsService(app.state.db)
    app.state.audit = AuditLogger(app.state.db)
    yield
    # Shutdown
    logger.info("Shutting down Admin API")
    await app.state.db.disconnect()


# Create FastAPI application
app = FastAPI(
    title="Intelligent Call Routing Admin API",
    description="API for managing carriers, routing rules, and monitoring",
    version="1.0.0",
    lifespan=lifespan
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:3000").split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# OAuth2 scheme
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")


# ===================== Authentication Endpoints =====================

@app.post("/api/auth/token", response_model=Token)
async def login(form_data: OAuth2PasswordRequestForm = Depends()):
    """Login and receive access token"""
    user = await authenticate_user(app.state.db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user["username"], "role": user["role"]},
        expires_delta=access_token_expires
    )
    
    # Log login
    await app.state.audit.log_action(
        user_id=user["id"],
        username=user["username"],
        action="user.login",
        ip_address=None  # TODO: Get from request
    )
    
    return {"access_token": access_token, "token_type": "bearer"}


@app.post("/api/auth/register", response_model=User)
async def register(
    user_data: UserCreate,
    current_user: Dict = Depends(get_current_admin_user)
):
    """Register a new user (admin only)"""
    # Check if user exists
    existing = await app.state.db.get_user_by_username(user_data.username)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already registered"
        )
    
    # Create user
    hashed_password = get_password_hash(user_data.password)
    user_id = await app.state.db.create_user(
        username=user_data.username,
        email=user_data.email,
        password_hash=hashed_password,
        full_name=user_data.full_name,
        role=user_data.role
    )
    
    # Audit log
    await app.state.audit.log_action(
        user_id=current_user["id"],
        username=current_user["username"],
        action="user.create",
        entity_type="user",
        entity_id=user_id,
        new_value={"username": user_data.username, "role": user_data.role}
    )
    
    return await app.state.db.get_user_by_id(user_id)


# ===================== Carrier Management =====================

@app.get("/api/carriers", response_model=List[Carrier])
async def get_carriers(
    current_user: Dict = Depends(get_current_user),
    include_disabled: bool = False
):
    """Get all carriers"""
    carriers = await app.state.db.get_carriers(include_disabled=include_disabled)
    return carriers


@app.get("/api/carriers/{carrier_id}", response_model=Carrier)
async def get_carrier(
    carrier_id: int,
    current_user: Dict = Depends(get_current_user)
):
    """Get specific carrier"""
    carrier = await app.state.db.get_carrier(carrier_id)
    if not carrier:
        raise HTTPException(status_code=404, detail="Carrier not found")
    return carrier


@app.post("/api/carriers", response_model=Carrier)
async def create_carrier(
    carrier_data: CarrierCreate,
    current_user: Dict = Depends(get_current_admin_user)
):
    """Create new carrier"""
    carrier_id = await app.state.db.create_carrier(carrier_data.dict())
    
    # Audit log
    await app.state.audit.log_action(
        user_id=current_user["id"],
        username=current_user["username"],
        action="carrier.create",
        entity_type="carrier",
        entity_id=carrier_id,
        new_value=carrier_data.dict()
    )
    
    return await app.state.db.get_carrier(carrier_id)


@app.put("/api/carriers/{carrier_id}", response_model=Carrier)
async def update_carrier(
    carrier_id: int,
    carrier_data: CarrierUpdate,
    current_user: Dict = Depends(get_current_admin_user)
):
    """Update carrier"""
    old_carrier = await app.state.db.get_carrier(carrier_id)
    if not old_carrier:
        raise HTTPException(status_code=404, detail="Carrier not found")
    
    await app.state.db.update_carrier(carrier_id, carrier_data.dict(exclude_unset=True))
    
    # Audit log
    await app.state.audit.log_action(
        user_id=current_user["id"],
        username=current_user["username"],
        action="carrier.update",
        entity_type="carrier",
        entity_id=carrier_id,
        old_value=old_carrier,
        new_value=carrier_data.dict(exclude_unset=True)
    )
    
    return await app.state.db.get_carrier(carrier_id)


@app.delete("/api/carriers/{carrier_id}")
async def delete_carrier(
    carrier_id: int,
    current_user: Dict = Depends(get_current_admin_user)
):
    """Delete carrier"""
    carrier = await app.state.db.get_carrier(carrier_id)
    if not carrier:
        raise HTTPException(status_code=404, detail="Carrier not found")
    
    await app.state.db.delete_carrier(carrier_id)
    
    # Audit log
    await app.state.audit.log_action(
        user_id=current_user["id"],
        username=current_user["username"],
        action="carrier.delete",
        entity_type="carrier",
        entity_id=carrier_id,
        old_value=carrier
    )
    
    return {"status": "deleted"}


@app.post("/api/carriers/{carrier_id}/enable")
async def enable_carrier(
    carrier_id: int,
    current_user: Dict = Depends(get_current_admin_user)
):
    """Enable carrier"""
    await app.state.db.update_carrier(carrier_id, {"enabled": True})
    
    # Also update dispatcher
    await app.state.db.update_dispatcher_for_carrier(carrier_id, enabled=True)
    
    # Audit log
    await app.state.audit.log_action(
        user_id=current_user["id"],
        username=current_user["username"],
        action="carrier.enable",
        entity_type="carrier",
        entity_id=carrier_id
    )
    
    return {"status": "enabled"}


@app.post("/api/carriers/{carrier_id}/disable")
async def disable_carrier(
    carrier_id: int,
    reason: Optional[str] = None,
    current_user: Dict = Depends(get_current_admin_user)
):
    """Disable carrier"""
    await app.state.db.update_carrier(carrier_id, {"enabled": False})
    
    # Also update dispatcher
    await app.state.db.update_dispatcher_for_carrier(carrier_id, enabled=False)
    
    # Audit log
    await app.state.audit.log_action(
        user_id=current_user["id"],
        username=current_user["username"],
        action="carrier.disable",
        entity_type="carrier",
        entity_id=carrier_id,
        new_value={"reason": reason}
    )
    
    return {"status": "disabled"}


# ===================== Metrics & Analytics =====================

@app.get("/api/metrics/dashboard")
async def get_dashboard_stats(
    current_user: Dict = Depends(get_current_user)
) -> DashboardStats:
    """Get dashboard statistics"""
    stats = await app.state.metrics.get_dashboard_stats()
    return stats


@app.get("/api/metrics/carriers")
async def get_carrier_metrics(
    window: str = "5min",
    limit: int = 100,
    current_user: Dict = Depends(get_current_user)
):
    """Get carrier metrics"""
    metrics = await app.state.metrics.get_carrier_metrics(window=window, limit=limit)
    return metrics


@app.get("/api/metrics/carriers/{carrier_id}")
async def get_carrier_metrics_detail(
    carrier_id: int,
    window: str = "5min",
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    current_user: Dict = Depends(get_current_user)
):
    """Get detailed metrics for specific carrier"""
    metrics = await app.state.metrics.get_carrier_metrics_detail(
        carrier_id=carrier_id,
        window=window,
        start_date=start_date,
        end_date=end_date
    )
    return metrics


@app.get("/api/metrics/realtime")
async def get_realtime_metrics(
    current_user: Dict = Depends(get_current_user)
):
    """Get real-time metrics"""
    metrics = await app.state.metrics.get_realtime_metrics()
    return metrics


@app.post("/api/metrics/query")
async def query_metrics(
    query: MetricsQuery,
    current_user: Dict = Depends(get_current_user)
):
    """Query historical metrics"""
    results = await app.state.metrics.query_metrics(query)
    return results


# ===================== Routing Rules =====================

@app.get("/api/routing-rules", response_model=List[RoutingRule])
async def get_routing_rules(
    current_user: Dict = Depends(get_current_user)
):
    """Get all routing rules"""
    rules = await app.state.db.get_routing_rules()
    return rules


@app.post("/api/routing-rules", response_model=RoutingRule)
async def create_routing_rule(
    rule_data: RoutingRuleCreate,
    current_user: Dict = Depends(get_current_admin_user)
):
    """Create routing rule"""
    rule_id = await app.state.db.create_routing_rule(rule_data.dict())
    
    # Audit log
    await app.state.audit.log_action(
        user_id=current_user["id"],
        username=current_user["username"],
        action="routing_rule.create",
        entity_type="routing_rule",
        entity_id=rule_id,
        new_value=rule_data.dict()
    )
    
    return await app.state.db.get_routing_rule(rule_id)


@app.put("/api/routing-rules/{rule_id}")
async def update_routing_rule(
    rule_id: int,
    rule_data: RoutingRuleCreate,
    current_user: Dict = Depends(get_current_admin_user)
):
    """Update routing rule"""
    old_rule = await app.state.db.get_routing_rule(rule_id)
    if not old_rule:
        raise HTTPException(status_code=404, detail="Routing rule not found")
    
    await app.state.db.update_routing_rule(rule_id, rule_data.dict())
    
    # Audit log
    await app.state.audit.log_action(
        user_id=current_user["id"],
        username=current_user["username"],
        action="routing_rule.update",
        entity_type="routing_rule",
        entity_id=rule_id,
        old_value=old_rule,
        new_value=rule_data.dict()
    )
    
    return await app.state.db.get_routing_rule(rule_id)


@app.delete("/api/routing-rules/{rule_id}")
async def delete_routing_rule(
    rule_id: int,
    current_user: Dict = Depends(get_current_admin_user)
):
    """Delete routing rule"""
    await app.state.db.delete_routing_rule(rule_id)
    
    # Audit log
    await app.state.audit.log_action(
        user_id=current_user["id"],
        username=current_user["username"],
        action="routing_rule.delete",
        entity_type="routing_rule",
        entity_id=rule_id
    )
    
    return {"status": "deleted"}


# ===================== Alert Rules =====================

@app.get("/api/alerts/rules", response_model=List[AlertRule])
async def get_alert_rules(
    current_user: Dict = Depends(get_current_user)
):
    """Get all alert rules"""
    rules = await app.state.db.get_alert_rules()
    return rules


@app.post("/api/alerts/rules", response_model=AlertRule)
async def create_alert_rule(
    rule_data: AlertRuleCreate,
    current_user: Dict = Depends(get_current_admin_user)
):
    """Create alert rule"""
    rule_id = await app.state.db.create_alert_rule(rule_data.dict())
    
    # Audit log
    await app.state.audit.log_action(
        user_id=current_user["id"],
        username=current_user["username"],
        action="alert_rule.create",
        entity_type="alert_rule",
        entity_id=rule_id,
        new_value=rule_data.dict()
    )
    
    return await app.state.db.get_alert_rule(rule_id)


@app.get("/api/alerts/active")
async def get_active_alerts(
    current_user: Dict = Depends(get_current_user)
):
    """Get currently active alerts"""
    alerts = await app.state.metrics.get_active_alerts()
    return alerts


# ===================== System Operations =====================

@app.post("/api/system/recalculate-scores")
async def trigger_score_recalculation(
    current_user: Dict = Depends(get_current_admin_user)
):
    """Manually trigger score recalculation"""
    # Call scoring worker API
    import httpx
    async with httpx.AsyncClient() as client:
        response = await client.post("http://scoring_worker:8001/api/carriers/recalculate")
        
    if response.status_code == 200:
        # Audit log
        await app.state.audit.log_action(
            user_id=current_user["id"],
            username=current_user["username"],
            action="system.recalculate_scores"
        )
        return {"status": "success", "message": "Score recalculation triggered"}
    else:
        raise HTTPException(status_code=500, detail="Failed to trigger recalculation")


@app.get("/api/system/health")
async def health_check():
    """System health check"""
    health = {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "components": {}
    }
    
    # Check database
    try:
        await app.state.db.execute("SELECT 1")
        health["components"]["database"] = "healthy"
    except Exception as e:
        health["components"]["database"] = f"unhealthy: {str(e)}"
        health["status"] = "degraded"
    
    # Check Redis
    try:
        import aioredis
        redis = await aioredis.create_redis(f"redis://{os.getenv('REDIS_HOST', 'redis')}:6379")
        await redis.ping()
        redis.close()
        await redis.wait_closed()
        health["components"]["redis"] = "healthy"
    except Exception as e:
        health["components"]["redis"] = f"unhealthy: {str(e)}"
        health["status"] = "degraded"
    
    return health


@app.get("/api/audit-log")
async def get_audit_log(
    limit: int = 100,
    offset: int = 0,
    current_user: Dict = Depends(get_current_admin_user)
):
    """Get audit log entries"""
    entries = await app.state.db.get_audit_log(limit=limit, offset=offset)
    return entries


# ===================== Main Entry Point =====================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)