"""FastAPI health check and metrics API for scoring worker"""
from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Dict
from datetime import datetime

from app.database import get_db, Carrier, CarrierMetric
from app.redis_client import redis_client
from app.config import settings, scoring_config

app = FastAPI(
    title="Scoring Worker API",
    description="Health check and metrics API for the scoring worker",
    version="1.0.0"
)


@app.get("/health")
def health_check():
    """Health check endpoint"""
    # Check Redis connection
    redis_healthy = redis_client.health_check()
    
    # Check database connection
    db_healthy = False
    try:
        from app.database import SessionLocal
        db = SessionLocal()
        db.execute("SELECT 1")
        db.close()
        db_healthy = True
    except Exception:
        pass
    
    return {
        "status": "healthy" if (redis_healthy and db_healthy) else "unhealthy",
        "timestamp": datetime.utcnow().isoformat(),
        "worker_id": settings.worker_id,
        "redis": "ok" if redis_healthy else "error",
        "database": "ok" if db_healthy else "error"
    }


@app.get("/metrics/carriers")
def get_all_carrier_metrics(db: Session = Depends(get_db)):
    """Get metrics for all carriers"""
    carriers = db.query(Carrier).filter(Carrier.enabled == True).all()
    metrics = db.query(CarrierMetric).all()
    
    result = []
    for carrier in carriers:
        metric = next((m for m in metrics if m.carrier_id == carrier.id), None)
        
        if metric:
            result.append({
                "carrier_id": carrier.id,
                "carrier_name": carrier.name,
                "sip_uri": carrier.sip_uri,
                "priority": carrier.priority,
                "enabled": carrier.enabled,
                "score": metric.score,
                "asr": metric.asr,
                "acd": metric.acd,
                "fail_rate": metric.fail_rate,
                "calls_total": metric.calls_total,
                "calls_answered": metric.calls_answered,
                "calls_failed": metric.calls_failed,
                "circuit_breaker_state": metric.circuit_breaker_state,
                "last_updated": metric.updated_at.isoformat() if metric.updated_at else None
            })
    
    return {"carriers": result, "timestamp": datetime.utcnow().isoformat()}


@app.get("/metrics/carriers/{carrier_id}")
def get_carrier_metrics(carrier_id: int, db: Session = Depends(get_db)):
    """Get detailed metrics for a specific carrier"""
    carrier = db.query(Carrier).filter(Carrier.id == carrier_id).first()
    if not carrier:
        raise HTTPException(status_code=404, detail="Carrier not found")
    
    metric = db.query(CarrierMetric).filter(CarrierMetric.carrier_id == carrier_id).first()
    
    # Get Redis metrics for different windows
    short_metrics = redis_client.get_metrics_window(carrier_id, scoring_config.window_short_minutes)
    medium_metrics = redis_client.get_metrics_window(carrier_id, scoring_config.window_medium_minutes)
    long_metrics = redis_client.get_metrics_window(carrier_id, scoring_config.window_long_minutes)
    
    return {
        "carrier": {
            "id": carrier.id,
            "name": carrier.name,
            "sip_uri": carrier.sip_uri,
            "priority": carrier.priority,
            "enabled": carrier.enabled
        },
        "current_metrics": {
            "score": metric.score if metric else 0,
            "asr": metric.asr if metric else 0,
            "acd": metric.acd if metric else 0,
            "fail_rate": metric.fail_rate if metric else 0,
            "circuit_breaker_state": metric.circuit_breaker_state if metric else "closed",
            "last_updated": metric.updated_at.isoformat() if metric and metric.updated_at else None
        },
        "window_metrics": {
            "short": {
                "window_minutes": scoring_config.window_short_minutes,
                **short_metrics
            },
            "medium": {
                "window_minutes": scoring_config.window_medium_minutes,
                **medium_metrics
            },
            "long": {
                "window_minutes": scoring_config.window_long_minutes,
                **long_metrics
            }
        },
        "timestamp": datetime.utcnow().isoformat()
    }


@app.get("/config")
def get_scoring_config():
    """Get current scoring configuration"""
    return {
        "weights": {
            "asr": scoring_config.weight_asr,
            "acd": scoring_config.weight_acd,
            "fail": scoring_config.weight_fail,
            "priority": scoring_config.weight_priority
        },
        "windows": {
            "short_minutes": scoring_config.window_short_minutes,
            "medium_minutes": scoring_config.window_medium_minutes,
            "long_minutes": scoring_config.window_long_minutes
        },
        "circuit_breaker": {
            "fail_threshold": scoring_config.cb_fail_threshold,
            "fail_window_minutes": scoring_config.cb_fail_window_minutes,
            "cooldown_minutes": scoring_config.cb_cooldown_minutes,
            "half_open_test_calls": scoring_config.cb_half_open_test_calls
        },
        "alpha_blend": scoring_config.alpha_blend,
        "acd_target_seconds": scoring_config.acd_target_seconds
    }


@app.post("/config/reload")
def reload_config():
    """Reload scoring configuration from file"""
    try:
        scoring_config.reload()
        return {
            "status": "success",
            "message": "Configuration reloaded",
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to reload config: {str(e)}")
