"""Metrics calculator for carrier performance using Redis buckets"""

import asyncio
import aioredis
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
import structlog

logger = structlog.get_logger()


class MetricsCalculator:
    """Calculate carrier metrics from Redis minute buckets"""
    
    def __init__(self, settings):
        self.settings = settings
        self.redis = None
        self._last_update = None
        
    async def connect(self):
        """Connect to Redis"""
        logger.info("Connecting to Redis", host=self.settings.redis_host)
        
        self.redis = await aioredis.create_redis_pool(
            f"redis://{self.settings.redis_host}:{self.settings.redis_port}",
            db=self.settings.redis_db,
            password=self.settings.redis_password,
            minsize=5,
            maxsize=self.settings.redis_pool_size
        )
        
        logger.info("Connected to Redis successfully")
        
    async def disconnect(self):
        """Disconnect from Redis"""
        if self.redis:
            self.redis.close()
            await self.redis.wait_closed()
            logger.info("Disconnected from Redis")
            
    async def update_buckets(self, event: Dict[str, Any]):
        """Update Redis minute buckets based on call event"""
        if not self.redis:
            await self.connect()
            
        try:
            # Extract event details
            carrier_id = event.get('carrier_id')
            if not carrier_id:
                return
                
            timestamp = event.get('timestamp', datetime.utcnow())
            minute_key = self._get_minute_key(timestamp)
            
            # Prepare Redis pipeline
            pipe = self.redis.pipeline()
            
            # Update based on event type
            event_type = event.get('event_type')
            
            if event_type == 'call_start':
                # Increment total calls
                key = f"calls:{carrier_id}:{minute_key}"
                pipe.incr(key)
                pipe.expire(key, 86400 * 2)  # 2 days TTL
                
            elif event_type == 'call_answer':
                # Increment answered calls
                key = f"answered:{carrier_id}:{minute_key}"
                pipe.incr(key)
                pipe.expire(key, 86400 * 2)
                
            elif event_type == 'call_end':
                # Update duration and final status
                duration = event.get('duration_seconds', 0)
                
                # Add to duration bucket
                duration_key = f"duration:{carrier_id}:{minute_key}"
                pipe.incrby(duration_key, duration)
                pipe.expire(duration_key, 86400 * 2)
                
                # Update error count if failed
                sip_code = event.get('sip_code', 200)
                if sip_code >= 400:
                    error_key = f"errors:{carrier_id}:{minute_key}"
                    pipe.incr(error_key)
                    pipe.expire(error_key, 86400 * 2)
                    
                    # Track specific error codes
                    error_code_key = f"errors:{carrier_id}:{minute_key}:{sip_code}"
                    pipe.incr(error_code_key)
                    pipe.expire(error_code_key, 86400 * 2)
                    
            # Execute pipeline
            await pipe.execute()
            
            # Update last update time
            self._last_update = datetime.utcnow()
            
            logger.debug("Updated Redis buckets",
                       carrier_id=carrier_id,
                       event_type=event_type,
                       minute_key=minute_key)
                       
        except Exception as e:
            logger.error("Failed to update Redis buckets", error=str(e), event=event)
            
    async def calculate_metrics(self, carrier_id: int, windows: List[str]) -> Dict[str, Any]:
        """Calculate metrics for a carrier across multiple time windows"""
        if not self.redis:
            await self.connect()
            
        metrics = {}
        
        for window in windows:
            window_metrics = await self._calculate_window_metrics(carrier_id, window)
            metrics[window] = window_metrics
            
        # Calculate combined metrics (weighted average)
        combined = self._combine_window_metrics(metrics)
        
        return combined
        
    async def _calculate_window_metrics(self, carrier_id: int, window: str) -> Dict[str, float]:
        """Calculate metrics for a specific time window"""
        # Parse window duration
        window_minutes = self._parse_window(window)
        
        # Get minute keys for the window
        now = datetime.utcnow()
        minute_keys = []
        for i in range(window_minutes):
            timestamp = now - timedelta(minutes=i)
            minute_keys.append(self._get_minute_key(timestamp))
            
        # Fetch data from Redis
        pipe = self.redis.pipeline()
        
        for minute_key in minute_keys:
            pipe.get(f"calls:{carrier_id}:{minute_key}")
            pipe.get(f"answered:{carrier_id}:{minute_key}")
            pipe.get(f"duration:{carrier_id}:{minute_key}")
            pipe.get(f"errors:{carrier_id}:{minute_key}")
            
        results = await pipe.execute()
        
        # Parse results (4 values per minute)
        total_calls = 0
        total_answered = 0
        total_duration = 0
        total_errors = 0
        
        for i in range(0, len(results), 4):
            calls = int(results[i] or 0)
            answered = int(results[i+1] or 0)
            duration = int(results[i+2] or 0)
            errors = int(results[i+3] or 0)
            
            total_calls += calls
            total_answered += answered
            total_duration += duration
            total_errors += errors
            
        # Calculate metrics
        metrics = {
            'calls_total': total_calls,
            'calls_answered': total_answered,
            'calls_failed': total_errors,
            'total_duration': total_duration
        }
        
        # Calculate rates
        if total_calls > 0:
            metrics['asr'] = total_answered / total_calls
            metrics['fail_rate'] = total_errors / total_calls
        else:
            metrics['asr'] = 0
            metrics['fail_rate'] = 0
            
        # Calculate ACD (Average Call Duration)
        if total_answered > 0:
            metrics['acd'] = total_duration / total_answered
        else:
            metrics['acd'] = 0
            
        logger.debug("Calculated window metrics",
                   carrier_id=carrier_id,
                   window=window,
                   metrics=metrics)
                   
        return metrics
        
    def _combine_window_metrics(self, window_metrics: Dict[str, Dict]) -> Dict[str, Any]:
        """Combine metrics from multiple windows with weighted average"""
        # Define window weights (more recent = higher weight)
        window_weights = {
            '1min': 0.4,
            '5min': 0.3,
            '15min': 0.2,
            '60min': 0.1
        }
        
        combined = {
            'asr': 0,
            'acd': 0,
            'fail_rate': 0,
            'calls_total': 0
        }
        
        total_weight = 0
        
        for window, metrics in window_metrics.items():
            weight = window_weights.get(window, 0.1)
            
            # Only use windows with data
            if metrics.get('calls_total', 0) > 0:
                combined['asr'] += metrics.get('asr', 0) * weight
                combined['acd'] += metrics.get('acd', 0) * weight
                combined['fail_rate'] += metrics.get('fail_rate', 0) * weight
                combined['calls_total'] += metrics.get('calls_total', 0)
                total_weight += weight
                
        # Normalize by total weight
        if total_weight > 0:
            combined['asr'] /= total_weight
            combined['acd'] /= total_weight
            combined['fail_rate'] /= total_weight
            
        # Add window-specific metrics for reference
        combined['windows'] = window_metrics
        
        return combined
        
    def _get_minute_key(self, timestamp: datetime) -> str:
        """Get minute bucket key for a timestamp"""
        # Round down to minute
        minute_ts = timestamp.replace(second=0, microsecond=0)
        # Convert to epoch minute
        epoch_minute = int(minute_ts.timestamp() / 60)
        return str(epoch_minute)
        
    def _parse_window(self, window: str) -> int:
        """Parse window string to minutes"""
        window_map = {
            '1min': 1,
            '5min': 5,
            '15min': 15,
            '30min': 30,
            '60min': 60,
            '6hour': 360,
            '24hour': 1440
        }
        return window_map.get(window, 5)
        
    async def get_last_update_time(self) -> Optional[datetime]:
        """Get the last time metrics were updated"""
        return self._last_update
        
    async def get_carrier_stats(self, carrier_id: int) -> Dict[str, Any]:
        """Get current statistics for a carrier"""
        stats = {}
        
        # Get current minute stats
        now = datetime.utcnow()
        minute_key = self._get_minute_key(now)
        
        pipe = self.redis.pipeline()
        pipe.get(f"calls:{carrier_id}:{minute_key}")
        pipe.get(f"answered:{carrier_id}:{minute_key}")
        pipe.get(f"errors:{carrier_id}:{minute_key}")
        
        results = await pipe.execute()
        
        stats['current_minute'] = {
            'calls': int(results[0] or 0),
            'answered': int(results[1] or 0),
            'errors': int(results[2] or 0),
            'minute_key': minute_key
        }
        
        # Get last 5 minute aggregate
        stats['last_5min'] = await self._calculate_window_metrics(carrier_id, '5min')
        
        return stats