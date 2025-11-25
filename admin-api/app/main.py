"""Admin API main application"""
from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List
import logging
import sys
from datetime import datetime

from app.config import settings
from app.database import get_db, Carrier, Dispatcher, CarrierMetric, RoutingOverride, AuditLog
from app import schemas

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)

logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="Intelligent Call Routing - Admin API",
    description="Admin API for managing carriers, routing rules, and monitoring metrics",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Audit logging helper
def log_audit(
    db: Session,
    entity_type: str,
    entity_id: int,
    action: str,
    request: Request,
    old_value: str = None,
    new_value: str = None
):
    """Log audit trail"""
    try:
        audit = AuditLog(
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            old_value=old_value,
            new_value=new_value,
            user_id="admin",  # TODO: Get from JWT token
            ip_address=request.client.host,
            user_agent=request.headers.get("user-agent")
        )
        db.add(audit)
        db.commit()
    except Exception as e:
        logger.error(f"Failed to log audit: {e}")


# Health check
@app.get("/health")
def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "version": "1.0.0"
    }


# Carrier management endpoints
@app.get("/api/v1/carriers", response_model=List[schemas.CarrierWithMetrics])
def list_carriers(
    enabled: bool = None,
    db: Session = Depends(get_db)
):
    """List all carriers with their current metrics"""
    query = db.query(Carrier)
    
    if enabled is not None:
        query = query.filter(Carrier.enabled == enabled)
    
    carriers = query.all()
    
    # Join with metrics
    result = []
    for carrier in carriers:
        metric = db.query(CarrierMetric).filter(
            CarrierMetric.carrier_id == carrier.id
        ).first()
        
        dispatcher = db.query(Dispatcher).filter(
            Dispatcher.destination == carrier.sip_uri,
            Dispatcher.setid == 1
        ).first()
        
        carrier_dict = {
            "id": carrier.id,
            "name": carrier.name,
            "sip_uri": carrier.sip_uri,
            "priority": carrier.priority,
            "enabled": carrier.enabled,
            "max_concurrent_calls": carrier.max_concurrent_calls,
            "max_daily_calls": carrier.max_daily_calls,
            "cost_per_minute": carrier.cost_per_minute,
            "region": carrier.region,
            "created_at": carrier.created_at,
            "updated_at": carrier.updated_at,
            "score": metric.score if metric else None,
            "asr": metric.asr if metric else None,
            "acd": metric.acd if metric else None,
            "fail_rate": metric.fail_rate if metric else None,
            "calls_total": metric.calls_total if metric else None,
            "circuit_breaker_state": metric.circuit_breaker_state if metric else None,
            "dispatcher_flags": dispatcher.flags if dispatcher else None
        }
        result.append(carrier_dict)
    
    return result


@app.get("/api/v1/carriers/{carrier_id}", response_model=schemas.CarrierWithMetrics)
def get_carrier(carrier_id: int, db: Session = Depends(get_db)):
    """Get carrier by ID"""
    carrier = db.query(Carrier).filter(Carrier.id == carrier_id).first()
    if not carrier:
        raise HTTPException(status_code=404, detail="Carrier not found")
    
    metric = db.query(CarrierMetric).filter(
        CarrierMetric.carrier_id == carrier_id
    ).first()
    
    dispatcher = db.query(Dispatcher).filter(
        Dispatcher.destination == carrier.sip_uri,
        Dispatcher.setid == 1
    ).first()
    
    return {
        **carrier.__dict__,
        "score": metric.score if metric else None,
        "asr": metric.asr if metric else None,
        "acd": metric.acd if metric else None,
        "fail_rate": metric.fail_rate if metric else None,
        "calls_total": metric.calls_total if metric else None,
        "circuit_breaker_state": metric.circuit_breaker_state if metric else None,
        "dispatcher_flags": dispatcher.flags if dispatcher else None
    }


@app.post("/api/v1/carriers", response_model=schemas.CarrierResponse, status_code=201)
def create_carrier(
    carrier: schemas.CarrierCreate,
    request: Request,
    db: Session = Depends(get_db)
):
    """Create a new carrier"""
    # Check if carrier with same name exists
    existing = db.query(Carrier).filter(Carrier.name == carrier.name).first()
    if existing:
        raise HTTPException(status_code=400, detail="Carrier with this name already exists")
    
    # Create carrier
    db_carrier = Carrier(**carrier.dict())
    db.add(db_carrier)
    db.flush()
    
    # Create dispatcher entry
    dispatcher = Dispatcher(
        setid=1,
        destination=carrier.sip_uri,
        flags=50,  # Default score
        priority=carrier.priority,
        attrs=f"carrier_id={db_carrier.id};region={carrier.region}",
        description=carrier.name
    )
    db.add(dispatcher)
    
    # Create initial metrics entry
    metric = CarrierMetric(
        carrier_id=db_carrier.id,
        window_start=datetime.utcnow()
    )
    db.add(metric)
    
    db.commit()
    db.refresh(db_carrier)
    
    # Log audit
    log_audit(db, "carriers", db_carrier.id, "create", request, new_value=carrier.json())
    
    logger.info(f"Created carrier: {db_carrier.name} (ID: {db_carrier.id})")
    
    return db_carrier


@app.put("/api/v1/carriers/{carrier_id}", response_model=schemas.CarrierResponse)
def update_carrier(
    carrier_id: int,
    carrier_update: schemas.CarrierUpdate,
    request: Request,
    db: Session = Depends(get_db)
):
    """Update carrier"""
    db_carrier = db.query(Carrier).filter(Carrier.id == carrier_id).first()
    if not db_carrier:
        raise HTTPException(status_code=404, detail="Carrier not found")
    
    old_value = schemas.CarrierResponse.from_orm(db_carrier).json()
    
    # Update fields
    update_data = carrier_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(db_carrier, field, value)
    
    db_carrier.updated_at = datetime.utcnow()
    
    # Update dispatcher if SIP URI or priority changed
    if 'sip_uri' in update_data or 'priority' in update_data:
        dispatcher = db.query(Dispatcher).filter(
            Dispatcher.attrs.like(f"%carrier_id={carrier_id}%")
        ).first()
        
        if dispatcher:
            if 'sip_uri' in update_data:
                dispatcher.destination = update_data['sip_uri']
            if 'priority' in update_data:
                dispatcher.priority = update_data['priority']
    
    db.commit()
    db.refresh(db_carrier)
    
    # Log audit
    log_audit(
        db, "carriers", carrier_id, "update", request,
        old_value=old_value,
        new_value=schemas.CarrierResponse.from_orm(db_carrier).json()
    )
    
    logger.info(f"Updated carrier: {db_carrier.name} (ID: {carrier_id})")
    
    return db_carrier


@app.delete("/api/v1/carriers/{carrier_id}", response_model=schemas.ActionResponse)
def delete_carrier(
    carrier_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    """Delete carrier"""
    carrier = db.query(Carrier).filter(Carrier.id == carrier_id).first()
    if not carrier:
        raise HTTPException(status_code=404, detail="Carrier not found")
    
    carrier_name = carrier.name
    
    # Delete dispatcher entries
    db.query(Dispatcher).filter(
        Dispatcher.attrs.like(f"%carrier_id={carrier_id}%")
    ).delete(synchronize_session=False)
    
    # Delete carrier (cascade will handle metrics)
    db.delete(carrier)
    db.commit()
    
    # Log audit
    log_audit(db, "carriers", carrier_id, "delete", request)
    
    logger.info(f"Deleted carrier: {carrier_name} (ID: {carrier_id})")
    
    return {
        "status": "success",
        "message": f"Carrier {carrier_name} deleted",
        "timestamp": datetime.utcnow()
    }


@app.post("/api/v1/carriers/{carrier_id}/enable", response_model=schemas.ActionResponse)
def enable_carrier(
    carrier_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    """Enable carrier"""
    carrier = db.query(Carrier).filter(Carrier.id == carrier_id).first()
    if not carrier:
        raise HTTPException(status_code=404, detail="Carrier not found")
    
    carrier.enabled = True
    carrier.updated_at = datetime.utcnow()
    db.commit()
    
    # Log audit
    log_audit(db, "carriers", carrier_id, "enable", request)
    
    logger.info(f"Enabled carrier: {carrier.name} (ID: {carrier_id})")
    
    return {
        "status": "success",
        "message": f"Carrier {carrier.name} enabled",
        "timestamp": datetime.utcnow()
    }


@app.post("/api/v1/carriers/{carrier_id}/disable", response_model=schemas.ActionResponse)
def disable_carrier(
    carrier_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    """Disable carrier"""
    carrier = db.query(Carrier).filter(Carrier.id == carrier_id).first()
    if not carrier:
        raise HTTPException(status_code=404, detail="Carrier not found")
    
    carrier.enabled = False
    carrier.updated_at = datetime.utcnow()
    
    # Set dispatcher flags to 0
    dispatcher = db.query(Dispatcher).filter(
        Dispatcher.destination == carrier.sip_uri
    ).first()
    if dispatcher:
        dispatcher.flags = 0
    
    db.commit()
    
    # Log audit
    log_audit(db, "carriers", carrier_id, "disable", request)
    
    logger.warning(f"Disabled carrier: {carrier.name} (ID: {carrier_id})")
    
    return {
        "status": "success",
        "message": f"Carrier {carrier.name} disabled",
        "timestamp": datetime.utcnow()
    }


# Statistics endpoints
@app.get("/api/v1/stats/carriers", response_model=List[schemas.CarrierStats])
def get_carriers_stats(db: Session = Depends(get_db)):
    """Get statistics for all carriers"""
    carriers = db.query(Carrier).all()
    metrics = db.query(CarrierMetric).all()
    
    result = []
    for carrier in carriers:
        metric = next((m for m in metrics if m.carrier_id == carrier.id), None)
        if metric:
            result.append({
                "carrier_id": carrier.id,
                "carrier_name": carrier.name,
                "calls_total": metric.calls_total,
                "calls_answered": metric.calls_answered,
                "calls_failed": metric.calls_failed,
                "asr": metric.asr,
                "acd": metric.acd,
                "fail_rate": metric.fail_rate,
                "score": metric.score
            })
    
    return result


@app.get("/api/v1/stats/system", response_model=schemas.SystemStats)
def get_system_stats(db: Session = Depends(get_db)):
    """Get system-wide statistics"""
    total_carriers = db.query(Carrier).count()
    enabled_carriers = db.query(Carrier).filter(Carrier.enabled == True).count()
    disabled_carriers = total_carriers - enabled_carriers
    
    metrics = db.query(CarrierMetric).all()
    
    total_calls = sum(m.calls_total for m in metrics)
    total_answered = sum(m.calls_answered for m in metrics)
    average_asr = total_answered / total_calls if total_calls > 0 else 0.0
    
    return {
        "total_carriers": total_carriers,
        "enabled_carriers": enabled_carriers,
        "disabled_carriers": disabled_carriers,
        "total_calls": total_calls,
        "total_answered": total_answered,
        "average_asr": average_asr,
        "timestamp": datetime.utcnow()
    }


# Routing overrides endpoints
@app.get("/api/v1/routing-overrides", response_model=List[schemas.RoutingOverrideResponse])
def list_routing_overrides(db: Session = Depends(get_db)):
    """List all routing overrides"""
    overrides = db.query(RoutingOverride).all()
    return overrides


@app.post("/api/v1/routing-overrides", response_model=schemas.RoutingOverrideResponse, status_code=201)
def create_routing_override(
    override: schemas.RoutingOverrideCreate,
    request: Request,
    db: Session = Depends(get_db)
):
    """Create routing override"""
    db_override = RoutingOverride(**override.dict(), created_by="admin")
    db.add(db_override)
    db.commit()
    db.refresh(db_override)
    
    log_audit(db, "routing_overrides", db_override.id, "create", request)
    
    return db_override


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
