#!/usr/bin/env python3
"""
Admin API for Carrier Management
FastAPI-based REST API for managing carriers, viewing metrics, and configuration
"""
import os
import logging
from datetime import datetime
from typing import List, Optional
from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
import mysql.connector
from mysql.connector import Error
import redis

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration
DB_HOST = os.getenv('DB_HOST', 'mysql')
DB_NAME = os.getenv('DB_NAME', 'vicidial_routing')
DB_USER = os.getenv('DB_USER', 'routing_user')
DB_PASS = os.getenv('DB_PASS', 'routing_pass')
REDIS_HOST = os.getenv('REDIS_HOST', 'redis')
REDIS_PORT = int(os.getenv('REDIS_PORT', 6379))

# FastAPI app
app = FastAPI(
    title="Vicidial Routing Admin API",
    description="Admin API for managing intelligent call routing",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, restrict to specific origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Security (simplified for PoC - in production use proper JWT/OAuth)
security = HTTPBearer(auto_error=False)


# Pydantic models
class CarrierCreate(BaseModel):
    name: str
    sip_uri: str
    priority: int = Field(default=100, ge=0, le=1000)
    enabled: bool = True
    max_daily_calls: int = Field(default=0, ge=0)
    max_concurrent_calls: int = Field(default=0, ge=0)


class CarrierUpdate(BaseModel):
    name: Optional[str] = None
    sip_uri: Optional[str] = None
    priority: Optional[int] = Field(None, ge=0, le=1000)
    enabled: Optional[bool] = None
    max_daily_calls: Optional[int] = Field(None, ge=0)
    max_concurrent_calls: Optional[int] = Field(None, ge=0)


class CarrierResponse(BaseModel):
    id: int
    name: str
    sip_uri: str
    priority: int
    enabled: bool
    max_daily_calls: int
    max_concurrent_calls: int
    created_at: datetime
    updated_at: datetime


class CarrierMetrics(BaseModel):
    carrier_id: int
    carrier_name: str
    asr: float
    acd: float
    fail_rate: float
    score: float
    calls_total: int
    calls_answered: int
    calls_failed: int
    updated_at: Optional[datetime]


class ForceAction(BaseModel):
    carrier_id: int
    reason: Optional[str] = None


# Database connection helper
def get_db_connection():
    """Get MySQL database connection"""
    try:
        conn = mysql.connector.connect(
            host=DB_HOST,
            database=DB_NAME,
            user=DB_USER,
            password=DB_PASS,
            autocommit=False
        )
        return conn
    except Error as e:
        logger.error(f"Database connection error: {e}")
        raise HTTPException(status_code=503, detail="Database unavailable")


def get_redis_client():
    """Get Redis client"""
    try:
        return redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)
    except Exception as e:
        logger.error(f"Redis connection error: {e}")
        return None


# Authentication (simplified for PoC)
def verify_token(credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)):
    """Verify authentication token (simplified for PoC)"""
    # In production, implement proper JWT verification
    if credentials is None:
        # For PoC, allow unauthenticated access
        return True
    return True


# Audit logging
def log_audit(user_id: str, action: str, resource_type: str, resource_id: int, 
              old_value: str = None, new_value: str = None, ip_address: str = None):
    """Log admin actions"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO admin_audit_log 
            (user_id, action, resource_type, resource_id, old_value, new_value, ip_address)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (user_id, action, resource_type, resource_id, old_value, new_value, ip_address))
        conn.commit()
        cursor.close()
        conn.close()
    except Exception as e:
        logger.error(f"Failed to log audit: {e}")


# Health check
@app.get("/health")
async def health_check():
    """Health check endpoint"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT 1")
        cursor.close()
        conn.close()
        
        r = get_redis_client()
        if r:
            r.ping()
        
        return {"status": "healthy"}
    except Exception as e:
        return {"status": "unhealthy", "error": str(e)}


# Carrier CRUD endpoints
@app.get("/api/carriers", response_model=List[CarrierResponse])
async def list_carriers(token: bool = Depends(verify_token)):
    """List all carriers"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM carriers ORDER BY priority DESC, name")
        carriers = cursor.fetchall()
        cursor.close()
        return carriers
    except Error as e:
        logger.error(f"Error listing carriers: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.close()


@app.get("/api/carriers/{carrier_id}", response_model=CarrierResponse)
async def get_carrier(carrier_id: int, token: bool = Depends(verify_token)):
    """Get carrier by ID"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM carriers WHERE id = %s", (carrier_id,))
        carrier = cursor.fetchone()
        cursor.close()
        
        if not carrier:
            raise HTTPException(status_code=404, detail="Carrier not found")
        
        return carrier
    except HTTPException:
        raise
    except Error as e:
        logger.error(f"Error getting carrier: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.close()


@app.post("/api/carriers", response_model=CarrierResponse, status_code=status.HTTP_201_CREATED)
async def create_carrier(carrier: CarrierCreate, token: bool = Depends(verify_token)):
    """Create a new carrier"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO carriers (name, sip_uri, priority, enabled, max_daily_calls, max_concurrent_calls)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (carrier.name, carrier.sip_uri, carrier.priority, carrier.enabled,
              carrier.max_daily_calls, carrier.max_concurrent_calls))
        
        carrier_id = cursor.lastrowid
        
        # Create dispatcher entry
        cursor.execute("""
            INSERT INTO dispatcher (setid, destination, flags, priority, description, carrier_id)
            VALUES (1, %s, 100, 0, %s, %s)
        """, (carrier.sip_uri, f"{carrier.name} - Auto-created", carrier_id))
        
        conn.commit()
        cursor.close()
        
        log_audit("admin", "create", "carrier", carrier_id, None, str(carrier.dict()))
        
        # Return created carrier
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM carriers WHERE id = %s", (carrier_id,))
        new_carrier = cursor.fetchone()
        cursor.close()
        
        return new_carrier
        
    except Error as e:
        conn.rollback()
        logger.error(f"Error creating carrier: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.close()


@app.put("/api/carriers/{carrier_id}", response_model=CarrierResponse)
async def update_carrier(carrier_id: int, carrier_update: CarrierUpdate, 
                        token: bool = Depends(verify_token)):
    """Update a carrier"""
    conn = get_db_connection()
    try:
        # Get current carrier
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM carriers WHERE id = %s", (carrier_id,))
        current = cursor.fetchone()
        
        if not current:
            raise HTTPException(status_code=404, detail="Carrier not found")
        
        old_value = str(current)
        
        # Build update query
        updates = []
        values = []
        
        if carrier_update.name is not None:
            updates.append("name = %s")
            values.append(carrier_update.name)
        if carrier_update.sip_uri is not None:
            updates.append("sip_uri = %s")
            values.append(carrier_update.sip_uri)
        if carrier_update.priority is not None:
            updates.append("priority = %s")
            values.append(carrier_update.priority)
        if carrier_update.enabled is not None:
            updates.append("enabled = %s")
            values.append(carrier_update.enabled)
        if carrier_update.max_daily_calls is not None:
            updates.append("max_daily_calls = %s")
            values.append(carrier_update.max_daily_calls)
        if carrier_update.max_concurrent_calls is not None:
            updates.append("max_concurrent_calls = %s")
            values.append(carrier_update.max_concurrent_calls)
        
        if not updates:
            return current
        
        values.append(carrier_id)
        query = f"UPDATE carriers SET {', '.join(updates)} WHERE id = %s"
        
        cursor.execute(query, values)
        conn.commit()
        cursor.close()
        
        log_audit("admin", "update", "carrier", carrier_id, old_value, str(carrier_update.dict()))
        
        # Return updated carrier
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM carriers WHERE id = %s", (carrier_id,))
        updated = cursor.fetchone()
        cursor.close()
        
        return updated
        
    except HTTPException:
        raise
    except Error as e:
        conn.rollback()
        logger.error(f"Error updating carrier: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.close()


@app.delete("/api/carriers/{carrier_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_carrier(carrier_id: int, token: bool = Depends(verify_token)):
    """Delete a carrier"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM carriers WHERE id = %s", (carrier_id,))
        conn.commit()
        cursor.close()
        
        log_audit("admin", "delete", "carrier", carrier_id, None, None)
        
    except Error as e:
        conn.rollback()
        logger.error(f"Error deleting carrier: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.close()


# Metrics endpoints
@app.get("/api/metrics/carriers", response_model=List[CarrierMetrics])
async def get_all_metrics(token: bool = Depends(verify_token)):
    """Get metrics for all carriers"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT c.id as carrier_id, c.name as carrier_name,
                   COALESCE(cm.asr, 0) as asr,
                   COALESCE(cm.acd, 0) as acd,
                   COALESCE(cm.fail_rate, 0) as fail_rate,
                   COALESCE(cm.score, 0) as score,
                   COALESCE(cm.calls_total, 0) as calls_total,
                   COALESCE(cm.calls_answered, 0) as calls_answered,
                   COALESCE(cm.calls_failed, 0) as calls_failed,
                   cm.updated_at
            FROM carriers c
            LEFT JOIN carrier_metrics cm ON c.id = cm.carrier_id
            ORDER BY cm.score DESC NULLS LAST, c.priority DESC
        """)
        metrics = cursor.fetchall()
        cursor.close()
        return metrics
    except Error as e:
        logger.error(f"Error getting metrics: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.close()


@app.get("/api/metrics/carriers/{carrier_id}", response_model=CarrierMetrics)
async def get_carrier_metrics(carrier_id: int, token: bool = Depends(verify_token)):
    """Get metrics for a specific carrier"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT c.id as carrier_id, c.name as carrier_name,
                   COALESCE(cm.asr, 0) as asr,
                   COALESCE(cm.acd, 0) as acd,
                   COALESCE(cm.fail_rate, 0) as fail_rate,
                   COALESCE(cm.score, 0) as score,
                   COALESCE(cm.calls_total, 0) as calls_total,
                   COALESCE(cm.calls_answered, 0) as calls_answered,
                   COALESCE(cm.calls_failed, 0) as calls_failed,
                   cm.updated_at
            FROM carriers c
            LEFT JOIN carrier_metrics cm ON c.id = cm.carrier_id
            WHERE c.id = %s
        """, (carrier_id,))
        metrics = cursor.fetchone()
        cursor.close()
        
        if not metrics:
            raise HTTPException(status_code=404, detail="Carrier not found")
        
        return metrics
    except HTTPException:
        raise
    except Error as e:
        logger.error(f"Error getting carrier metrics: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.close()


# Admin actions
@app.post("/api/admin/carriers/{carrier_id}/disable")
async def force_disable_carrier(carrier_id: int, action: ForceAction, 
                                token: bool = Depends(verify_token)):
    """Force disable a carrier"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("UPDATE carriers SET enabled = 0 WHERE id = %s", (carrier_id,))
        cursor.execute("UPDATE dispatcher SET flags = 0 WHERE carrier_id = %s", (carrier_id,))
        conn.commit()
        cursor.close()
        
        log_audit("admin", "force_disable", "carrier", carrier_id, None, action.reason)
        
        return {"status": "disabled", "carrier_id": carrier_id}
    except Error as e:
        conn.rollback()
        logger.error(f"Error disabling carrier: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.close()


@app.post("/api/admin/carriers/{carrier_id}/enable")
async def force_enable_carrier(carrier_id: int, action: ForceAction,
                               token: bool = Depends(verify_token)):
    """Force enable a carrier"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("UPDATE carriers SET enabled = 1 WHERE id = %s", (carrier_id,))
        # Reset flags to default
        cursor.execute("UPDATE dispatcher SET flags = 100 WHERE carrier_id = %s", (carrier_id,))
        conn.commit()
        cursor.close()
        
        log_audit("admin", "force_enable", "carrier", carrier_id, None, action.reason)
        
        return {"status": "enabled", "carrier_id": carrier_id}
    except Error as e:
        conn.rollback()
        logger.error(f"Error enabling carrier: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.close()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
