"""Redis client for minute-bucket metrics"""
import redis
from typing import Dict, List, Optional
from datetime import datetime, timedelta
import logging
from app.config import settings

logger = logging.getLogger(__name__)


class RedisMetricsClient:
    """Redis client for storing and retrieving minute-bucket metrics"""
    
    def __init__(self):
        self.client = redis.Redis(
            host=settings.redis_host,
            port=settings.redis_port,
            db=settings.redis_db,
            password=settings.redis_password,
            decode_responses=True,
            socket_connect_timeout=5,
            socket_keepalive=True
        )
        self.ttl_hours = settings.metrics_retention_hours
    
    @staticmethod
    def _get_epoch_minute(dt: datetime = None) -> int:
        """Convert datetime to epoch minute"""
        if dt is None:
            dt = datetime.utcnow()
        return int(dt.timestamp() // 60)
    
    @staticmethod
    def _epoch_minute_to_datetime(epoch_minute: int) -> datetime:
        """Convert epoch minute to datetime"""
        return datetime.fromtimestamp(epoch_minute * 60)
    
    def _get_key(self, metric_type: str, carrier_id: int, epoch_minute: int) -> str:
        """Generate Redis key for metric"""
        return f"{metric_type}:{carrier_id}:{epoch_minute}"
    
    def increment_calls(self, carrier_id: int, count: int = 1, dt: datetime = None):
        """Increment call count for carrier in current minute"""
        epoch_minute = self._get_epoch_minute(dt)
        key = self._get_key("calls", carrier_id, epoch_minute)
        
        try:
            self.client.incrby(key, count)
            self.client.expire(key, self.ttl_hours * 3600)
        except Exception as e:
            logger.error(f"Error incrementing calls for carrier {carrier_id}: {e}")
    
    def increment_answered(self, carrier_id: int, count: int = 1, dt: datetime = None):
        """Increment answered calls for carrier"""
        epoch_minute = self._get_epoch_minute(dt)
        key = self._get_key("answered", carrier_id, epoch_minute)
        
        try:
            self.client.incrby(key, count)
            self.client.expire(key, self.ttl_hours * 3600)
        except Exception as e:
            logger.error(f"Error incrementing answered for carrier {carrier_id}: {e}")
    
    def add_duration(self, carrier_id: int, duration_seconds: int, dt: datetime = None):
        """Add call duration for carrier"""
        epoch_minute = self._get_epoch_minute(dt)
        key = self._get_key("duration", carrier_id, epoch_minute)
        
        try:
            self.client.incrby(key, duration_seconds)
            self.client.expire(key, self.ttl_hours * 3600)
        except Exception as e:
            logger.error(f"Error adding duration for carrier {carrier_id}: {e}")
    
    def increment_errors(self, carrier_id: int, count: int = 1, dt: datetime = None):
        """Increment error count for carrier"""
        epoch_minute = self._get_epoch_minute(dt)
        key = self._get_key("errors", carrier_id, epoch_minute)
        
        try:
            self.client.incrby(key, count)
            self.client.expire(key, self.ttl_hours * 3600)
        except Exception as e:
            logger.error(f"Error incrementing errors for carrier {carrier_id}: {e}")
    
    def get_metrics_window(self, carrier_id: int, window_minutes: int) -> Dict[str, int]:
        """Get aggregated metrics for carrier over time window"""
        now = datetime.utcnow()
        start_minute = self._get_epoch_minute(now) - window_minutes
        end_minute = self._get_epoch_minute(now)
        
        calls = 0
        answered = 0
        duration = 0
        errors = 0
        
        try:
            # Iterate through minutes in window
            for epoch_minute in range(start_minute, end_minute + 1):
                calls += int(self.client.get(self._get_key("calls", carrier_id, epoch_minute)) or 0)
                answered += int(self.client.get(self._get_key("answered", carrier_id, epoch_minute)) or 0)
                duration += int(self.client.get(self._get_key("duration", carrier_id, epoch_minute)) or 0)
                errors += int(self.client.get(self._get_key("errors", carrier_id, epoch_minute)) or 0)
            
            return {
                "calls": calls,
                "answered": answered,
                "duration": duration,
                "errors": errors,
                "failed": calls - answered,
                "window_minutes": window_minutes
            }
        except Exception as e:
            logger.error(f"Error getting metrics window for carrier {carrier_id}: {e}")
            return {
                "calls": 0,
                "answered": 0,
                "duration": 0,
                "errors": 0,
                "failed": 0,
                "window_minutes": window_minutes
            }
    
    def get_all_carriers_metrics(self, carrier_ids: List[int], window_minutes: int) -> Dict[int, Dict]:
        """Get metrics for all carriers in one call"""
        metrics = {}
        for carrier_id in carrier_ids:
            metrics[carrier_id] = self.get_metrics_window(carrier_id, window_minutes)
        return metrics
    
    def cleanup_old_keys(self):
        """Remove expired keys (handled automatically by TTL, this is for manual cleanup)"""
        try:
            cutoff_minute = self._get_epoch_minute(datetime.utcnow() - timedelta(hours=self.ttl_hours))
            
            # This is expensive, better to rely on TTL
            # For production, consider using Redis SCAN with pattern
            logger.info(f"Cleanup would remove keys older than {cutoff_minute}")
            
        except Exception as e:
            logger.error(f"Error during cleanup: {e}")
    
    def health_check(self) -> bool:
        """Check Redis connection health"""
        try:
            return self.client.ping()
        except Exception as e:
            logger.error(f"Redis health check failed: {e}")
            return False


# Global Redis client instance
redis_client = RedisMetricsClient()
