"""Score updater for updating carrier scores and dispatcher flags in MySQL"""

import aiomysql
from typing import Dict, Any, List, Optional
from datetime import datetime
import structlog
from contextlib import asynccontextmanager

logger = structlog.get_logger()


class ScoreUpdater:
    """Updates carrier scores and dispatcher flags in MySQL"""
    
    def __init__(self, settings):
        self.settings = settings
        self.pool = None
        
    async def connect(self):
        """Create MySQL connection pool"""
        logger.info("Creating MySQL connection pool", host=self.settings.mysql_host)
        
        self.pool = await aiomysql.create_pool(
            host=self.settings.mysql_host,
            port=self.settings.mysql_port,
            user=self.settings.mysql_user,
            password=self.settings.mysql_password,
            db=self.settings.mysql_database,
            minsize=5,
            maxsize=self.settings.mysql_pool_size,
            autocommit=True,
            echo=False
        )
        
        logger.info("MySQL connection pool created")
        
    async def disconnect(self):
        """Close MySQL connection pool"""
        if self.pool:
            self.pool.close()
            await self.pool.wait_closed()
            logger.info("MySQL connection pool closed")
            
    @asynccontextmanager
    async def get_connection(self):
        """Get a connection from the pool"""
        async with self.pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cursor:
                yield cursor
                
    async def get_active_carriers(self) -> List[Dict[str, Any]]:
        """Get all active carriers from database"""
        async with self.get_connection() as cursor:
            query = """
                SELECT 
                    c.id,
                    c.name,
                    c.priority,
                    c.max_concurrent_calls,
                    cb.status as circuit_breaker_status
                FROM carriers c
                LEFT JOIN circuit_breaker_status cb ON c.id = cb.carrier_id
                WHERE c.enabled = 1
                ORDER BY c.priority DESC
            """
            
            await cursor.execute(query)
            carriers = await cursor.fetchall()
            
            logger.info(f"Found {len(carriers)} active carriers")
            return carriers
            
    async def update_carrier_score(self, carrier_id: int, metrics: Dict, score: float):
        """Update carrier metrics and score in database"""
        async with self.get_connection() as cursor:
            try:
                # Update carrier_metrics table
                query = """
                    INSERT INTO carrier_metrics (
                        carrier_id, window_start, window_end, window_type,
                        calls_total, calls_answered, calls_failed,
                        asr, acd, fail_rate, score
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                    )
                    ON DUPLICATE KEY UPDATE
                        calls_total = VALUES(calls_total),
                        calls_answered = VALUES(calls_answered),
                        calls_failed = VALUES(calls_failed),
                        asr = VALUES(asr),
                        acd = VALUES(acd),
                        fail_rate = VALUES(fail_rate),
                        score = VALUES(score),
                        updated_at = NOW()
                """
                
                now = datetime.utcnow()
                window_start = now.replace(second=0, microsecond=0)
                window_end = now
                
                await cursor.execute(query, (
                    carrier_id,
                    window_start,
                    window_end,
                    '5min',  # Default to 5min window for scoring
                    metrics.get('calls_total', 0),
                    metrics.get('calls_answered', 0),
                    metrics.get('calls_failed', 0),
                    metrics.get('asr', 0),
                    metrics.get('acd', 0),
                    metrics.get('fail_rate', 0),
                    score
                ))
                
                # Check if we need to update circuit breaker
                if self.settings.circuit_breaker_enabled:
                    await self._update_circuit_breaker(cursor, carrier_id, metrics)
                    
                logger.debug("Updated carrier score",
                           carrier_id=carrier_id,
                           score=score,
                           asr=metrics.get('asr'))
                           
            except Exception as e:
                logger.error("Failed to update carrier score",
                           carrier_id=carrier_id,
                           error=str(e))
                raise
                
    async def update_dispatcher_flags(self, carrier_id: int, score: float):
        """Update dispatcher flags based on carrier score"""
        async with self.get_connection() as cursor:
            try:
                # Convert score to dispatcher flag (multiply by 10 for integer)
                flag_value = int(score * 10)
                
                # Update dispatcher table
                query = """
                    UPDATE dispatcher
                    SET flags = %s
                    WHERE carrier_id = %s
                """
                
                await cursor.execute(query, (flag_value, carrier_id))
                
                rows_affected = cursor.rowcount
                if rows_affected > 0:
                    logger.debug("Updated dispatcher flags",
                               carrier_id=carrier_id,
                               flags=flag_value)
                else:
                    logger.warning("No dispatcher entry found for carrier",
                                 carrier_id=carrier_id)
                                 
            except Exception as e:
                logger.error("Failed to update dispatcher flags",
                           carrier_id=carrier_id,
                           error=str(e))
                raise
                
    async def _update_circuit_breaker(self, cursor, carrier_id: int, metrics: Dict):
        """Update circuit breaker status based on metrics"""
        fail_rate = metrics.get('fail_rate', 0)
        calls_total = metrics.get('calls_total', 0)
        
        # Get current circuit breaker status
        query = """
            SELECT status, failure_count, opened_at
            FROM circuit_breaker_status
            WHERE carrier_id = %s
        """
        await cursor.execute(query, (carrier_id,))
        cb_status = await cursor.fetchone()
        
        if not cb_status:
            # Create initial circuit breaker entry
            query = """
                INSERT INTO circuit_breaker_status (carrier_id, status, failure_count)
                VALUES (%s, 'closed', 0)
            """
            await cursor.execute(query, (carrier_id,))
            return
            
        current_status = cb_status['status']
        failure_count = cb_status['failure_count']
        
        # Determine new status
        new_status = current_status
        new_failure_count = failure_count
        
        if current_status == 'closed':
            # Check if we should open the circuit
            if fail_rate > 0.5 and calls_total > 10:  # >50% failure with enough samples
                new_failure_count += 1
                
                if new_failure_count >= self.settings.circuit_breaker_failure_threshold:
                    new_status = 'open'
                    logger.warning("Opening circuit breaker",
                                 carrier_id=carrier_id,
                                 fail_rate=fail_rate)
            else:
                # Reset failure count on success
                new_failure_count = 0
                
        elif current_status == 'open':
            # Check if we should move to half-open
            opened_at = cb_status['opened_at']
            if opened_at:
                time_open = (datetime.utcnow() - opened_at).total_seconds()
                if time_open >= self.settings.circuit_breaker_recovery_timeout:
                    new_status = 'half_open'
                    logger.info("Circuit breaker half-open",
                              carrier_id=carrier_id)
                              
        elif current_status == 'half_open':
            # Test if circuit should close or re-open
            if fail_rate < 0.3:  # Success threshold
                new_status = 'closed'
                new_failure_count = 0
                logger.info("Closing circuit breaker",
                          carrier_id=carrier_id)
            else:
                new_status = 'open'
                logger.warning("Re-opening circuit breaker",
                             carrier_id=carrier_id,
                             fail_rate=fail_rate)
                             
        # Update circuit breaker status if changed
        if new_status != current_status or new_failure_count != failure_count:
            query = """
                UPDATE circuit_breaker_status
                SET status = %s,
                    failure_count = %s,
                    opened_at = %s,
                    last_check = NOW()
                WHERE carrier_id = %s
            """
            
            opened_at = datetime.utcnow() if new_status == 'open' else None
            await cursor.execute(query, (new_status, new_failure_count, opened_at, carrier_id))
            
    async def force_carrier_state(self, carrier_id: int, enabled: bool):
        """Force enable/disable a carrier"""
        async with self.get_connection() as cursor:
            query = """
                UPDATE carriers
                SET enabled = %s
                WHERE id = %s
            """
            
            await cursor.execute(query, (enabled, carrier_id))
            
            # Also update dispatcher flags
            if not enabled:
                await self.update_dispatcher_flags(carrier_id, 0)
                
            logger.info("Forced carrier state",
                       carrier_id=carrier_id,
                       enabled=enabled)
                       
    async def get_carrier_metrics(self, carrier_id: int = None, 
                                 window_type: str = '5min',
                                 limit: int = 100) -> List[Dict]:
        """Get historical metrics for carriers"""
        async with self.get_connection() as cursor:
            if carrier_id:
                query = """
                    SELECT cm.*, c.name as carrier_name
                    FROM carrier_metrics cm
                    JOIN carriers c ON cm.carrier_id = c.id
                    WHERE cm.carrier_id = %s
                    AND cm.window_type = %s
                    ORDER BY cm.window_start DESC
                    LIMIT %s
                """
                await cursor.execute(query, (carrier_id, window_type, limit))
            else:
                query = """
                    SELECT cm.*, c.name as carrier_name
                    FROM carrier_metrics cm
                    JOIN carriers c ON cm.carrier_id = c.id
                    WHERE cm.window_type = %s
                    ORDER BY cm.window_start DESC
                    LIMIT %s
                """
                await cursor.execute(query, (window_type, limit))
                
            return await cursor.fetchall()
            
    async def save_call_event(self, event: Dict[str, Any]):
        """Save call event to database for historical tracking"""
        async with self.get_connection() as cursor:
            query = """
                INSERT INTO call_events (
                    carrier_id, call_id, from_number, to_number,
                    sip_code, sip_reason, start_ts, end_ts,
                    duration_seconds, answered, failed,
                    kamailio_node, routing_time_ms
                ) VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                )
            """
            
            await cursor.execute(query, (
                event.get('carrier_id'),
                event.get('call_id'),
                event.get('from_number'),
                event.get('to_number'),
                event.get('sip_code'),
                event.get('sip_reason'),
                event.get('start_ts'),
                event.get('end_ts'),
                event.get('duration_seconds', 0),
                event.get('answered', False),
                event.get('failed', False),
                event.get('kamailio_node'),
                event.get('routing_time_ms')
            ))