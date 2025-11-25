"""API routes for scoring worker"""

from fastapi import APIRouter, HTTPException, Response, Request
from typing import Dict, Any, List, Optional
from datetime import datetime
from pydantic import BaseModel
import structlog

logger = structlog.get_logger()

router = APIRouter()


class CarrierScore(BaseModel):
    carrier_id: int
    carrier_name: str
    score: float
    asr: float
    acd: float
    fail_rate: float
    circuit_breaker_status: Optional[str]
    last_updated: datetime


class ForceStateRequest(BaseModel):
    carrier_id: int
    enabled: bool
    reason: Optional[str]


class MetricsQuery(BaseModel):
    carrier_id: Optional[int] = None
    window_type: str = "5min"
    limit: int = 100


@router.get("/health")
async def health_check(request: Request) -> Dict[str, Any]:
    """Health check endpoint"""
    worker = request.app.state.worker
    if not worker:
        raise HTTPException(status_code=503, detail="Worker not initialized")
        
    health_status = await worker.health_checker.check_all()
    
    status_code = 200 if health_status['healthy'] else 503
    return Response(
        content=health_status,
        status_code=status_code
    )


@router.get("/metrics")
async def get_prometheus_metrics(request: Request):
    """Prometheus metrics endpoint"""
    worker = request.app.state.worker
    if not worker:
        raise HTTPException(status_code=503, detail="Worker not initialized")
        
    metrics = worker.prometheus.get_metrics()
    return Response(
        content=metrics,
        media_type="text/plain; version=0.0.4"
    )


@router.get("/carriers/scores", response_model=List[CarrierScore])
async def get_carrier_scores(request: Request) -> List[CarrierScore]:
    """Get current scores for all carriers"""
    worker = request.app.state.worker
    if not worker:
        raise HTTPException(status_code=503, detail="Worker not initialized")
        
    try:
        carriers = await worker.score_updater.get_active_carriers()
        scores = []
        
        for carrier in carriers:
            # Get latest metrics from database
            metrics = await worker.score_updater.get_carrier_metrics(
                carrier['id'],
                window_type='5min',
                limit=1
            )
            
            if metrics:
                latest = metrics[0]
                scores.append(CarrierScore(
                    carrier_id=carrier['id'],
                    carrier_name=carrier['name'],
                    score=latest.get('score', 0),
                    asr=latest.get('asr', 0),
                    acd=latest.get('acd', 0),
                    fail_rate=latest.get('fail_rate', 0),
                    circuit_breaker_status=carrier.get('circuit_breaker_status'),
                    last_updated=latest.get('updated_at', datetime.utcnow())
                ))
        
        return scores
        
    except Exception as e:
        logger.error("Failed to get carrier scores", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/carriers/{carrier_id}/score", response_model=CarrierScore)
async def get_carrier_score(request: Request, carrier_id: int) -> CarrierScore:
    """Get score for a specific carrier"""
    worker = request.app.state.worker
    if not worker:
        raise HTTPException(status_code=503, detail="Worker not initialized")
        
    try:
        # Get carrier info
        carriers = await worker.score_updater.get_active_carriers()
        carrier = next((c for c in carriers if c['id'] == carrier_id), None)
        
        if not carrier:
            raise HTTPException(status_code=404, detail="Carrier not found")
            
        # Get latest metrics
        metrics = await worker.score_updater.get_carrier_metrics(
            carrier_id,
            window_type='5min',
            limit=1
        )
        
        if not metrics:
            raise HTTPException(status_code=404, detail="No metrics available")
            
        latest = metrics[0]
        
        return CarrierScore(
            carrier_id=carrier_id,
            carrier_name=carrier['name'],
            score=latest.get('score', 0),
            asr=latest.get('asr', 0),
            acd=latest.get('acd', 0),
            fail_rate=latest.get('fail_rate', 0),
            circuit_breaker_status=carrier.get('circuit_breaker_status'),
            last_updated=latest.get('updated_at', datetime.utcnow())
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to get carrier score", carrier_id=carrier_id, error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/carriers/{carrier_id}/stats")
async def get_carrier_stats(request: Request, carrier_id: int) -> Dict[str, Any]:
    """Get real-time statistics for a carrier"""
    worker = request.app.state.worker
    if not worker:
        raise HTTPException(status_code=503, detail="Worker not initialized")
        
    try:
        stats = await worker.metrics_calculator.get_carrier_stats(carrier_id)
        return stats
        
    except Exception as e:
        logger.error("Failed to get carrier stats", carrier_id=carrier_id, error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/carriers/force_state")
async def force_carrier_state(request: Request, data: ForceStateRequest) -> Dict[str, str]:
    """Force enable/disable a carrier"""
    worker = request.app.state.worker
    if not worker:
        raise HTTPException(status_code=503, detail="Worker not initialized")
        
    try:
        await worker.score_updater.force_carrier_state(
            data.carrier_id,
            data.enabled
        )
        
        # Log audit entry
        logger.info("Carrier state forced",
                   carrier_id=data.carrier_id,
                   enabled=data.enabled,
                   reason=data.reason)
        
        return {
            "status": "success",
            "message": f"Carrier {data.carrier_id} {'enabled' if data.enabled else 'disabled'}"
        }
        
    except Exception as e:
        logger.error("Failed to force carrier state", data=data.dict(), error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/carriers/recalculate")
async def trigger_recalculation(request: Request) -> Dict[str, str]:
    """Manually trigger score recalculation"""
    worker = request.app.state.worker
    if not worker:
        raise HTTPException(status_code=503, detail="Worker not initialized")
        
    try:
        await worker.calculate_and_update_scores()
        
        return {
            "status": "success",
            "message": "Score recalculation triggered"
        }
        
    except Exception as e:
        logger.error("Failed to trigger recalculation", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/metrics/query")
async def query_metrics(request: Request, query: MetricsQuery) -> List[Dict[str, Any]]:
    """Query historical metrics"""
    worker = request.app.state.worker
    if not worker:
        raise HTTPException(status_code=503, detail="Worker not initialized")
        
    try:
        metrics = await worker.score_updater.get_carrier_metrics(
            carrier_id=query.carrier_id,
            window_type=query.window_type,
            limit=query.limit
        )
        
        return metrics
        
    except Exception as e:
        logger.error("Failed to query metrics", query=query.dict(), error=str(e))
        raise HTTPException(status_code=500, detail=str(e))