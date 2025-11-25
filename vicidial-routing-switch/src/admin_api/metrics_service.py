"""Metrics service for Admin API"""

from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
import aioredis
import structlog
import os

logger = structlog.get_logger()


class MetricsService:
    """Service for handling metrics and analytics"""
    
    def __init__(self, db):
        self.db = db
        self.redis = None
        self.redis_config = {
            'address': f"redis://{os.getenv('REDIS_HOST', 'redis')}:6379",
            'db': 0,
            'password': os.getenv('REDIS_PASSWORD')
        }
    
    async def connect_redis(self):
        """Connect to Redis if not connected"""
        if not self.redis:
            self.redis = await aioredis.create_redis_pool(
                self.redis_config['address'],
                db=self.redis_config['db'],
                password=self.redis_config['password']
            )
    
    async def get_dashboard_stats(self) -> Dict[str, Any]:
        """Get dashboard statistics"""
        stats = {}
        
        # Get carrier counts
        query = """
            SELECT 
                COUNT(*) as total_carriers,
                SUM(enabled) as active_carriers
            FROM carriers
        """
        result = await self.db.fetchone(query)
        stats['total_carriers'] = result['total_carriers']
        stats['active_carriers'] = result['active_carriers']
        
        # Get today's call statistics
        query = """
            SELECT 
                COUNT(*) as total_calls,
                SUM(answered) as answered_calls,
                SUM(failed) as failed_calls,
                AVG(duration_seconds) as avg_duration
            FROM call_events
            WHERE DATE(start_ts) = CURDATE()
        """
        result = await self.db.fetchone(query)
        stats['total_calls_today'] = result['total_calls'] or 0
        stats['answered_calls_today'] = result['answered_calls'] or 0
        stats['failed_calls_today'] = result['failed_calls'] or 0
        
        # Calculate overall ASR
        if stats['total_calls_today'] > 0:
            stats['overall_asr'] = stats['answered_calls_today'] / stats['total_calls_today']
        else:
            stats['overall_asr'] = 0
        
        stats['overall_acd'] = result['avg_duration'] or 0
        
        # Get active calls
        query = "SELECT COUNT(*) as active_calls FROM call_events WHERE end_ts IS NULL"
        result = await self.db.fetchone(query)
        stats['active_calls'] = result['active_calls']
        
        # Get active alerts
        query = "SELECT COUNT(*) as alerts FROM alert_rules WHERE enabled = 1"
        result = await self.db.fetchone(query)
        stats['alerts_active'] = result['alerts']
        
        # Determine system health
        if stats['overall_asr'] < 0.2:
            stats['system_health'] = 'critical'
        elif stats['overall_asr'] < 0.4:
            stats['system_health'] = 'degraded'
        else:
            stats['system_health'] = 'healthy'
        
        # Get top performing carriers
        query = """
            SELECT 
                c.id,
                c.name,
                cm.asr,
                cm.acd,
                cm.score
            FROM carriers c
            JOIN carrier_metrics cm ON c.id = cm.carrier_id
            WHERE c.enabled = 1
            AND cm.window_type = '5min'
            AND cm.window_start = (
                SELECT MAX(window_start) 
                FROM carrier_metrics 
                WHERE carrier_id = c.id AND window_type = '5min'
            )
            ORDER BY cm.score DESC
            LIMIT 5
        """
        stats['top_carriers'] = await self.db.fetchall(query)
        
        # Get recent issues
        query = """
            SELECT 
                'circuit_breaker' as issue_type,
                carrier_id,
                c.name as carrier_name,
                cb.status,
                cb.opened_at as timestamp
            FROM circuit_breaker_status cb
            JOIN carriers c ON cb.carrier_id = c.id
            WHERE cb.status != 'closed'
            ORDER BY cb.opened_at DESC
            LIMIT 5
        """
        stats['recent_issues'] = await self.db.fetchall(query)
        
        return stats
    
    async def get_carrier_metrics(self, window: str = "5min", limit: int = 100) -> List[Dict]:
        """Get metrics for all carriers"""
        query = """
            SELECT 
                cm.*,
                c.name as carrier_name,
                c.enabled,
                c.priority
            FROM carrier_metrics cm
            JOIN carriers c ON cm.carrier_id = c.id
            WHERE cm.window_type = %s
            AND cm.window_start >= DATE_SUB(NOW(), INTERVAL 24 HOUR)
            ORDER BY cm.window_start DESC, c.name
            LIMIT %s
        """
        
        return await self.db.fetchall(query, (window, limit))
    
    async def get_carrier_metrics_detail(
        self, 
        carrier_id: int,
        window: str = "5min",
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """Get detailed metrics for a specific carrier"""
        
        # Default date range if not provided
        if not end_date:
            end_date = datetime.utcnow()
        if not start_date:
            start_date = end_date - timedelta(hours=24)
        
        # Get time series data
        query = """
            SELECT 
                window_start,
                window_end,
                calls_total,
                calls_answered,
                calls_failed,
                asr,
                acd,
                fail_rate,
                score
            FROM carrier_metrics
            WHERE carrier_id = %s
            AND window_type = %s
            AND window_start BETWEEN %s AND %s
            ORDER BY window_start
        """
        
        time_series = await self.db.fetchall(
            query, 
            (carrier_id, window, start_date, end_date)
        )
        
        # Get aggregated stats
        query = """
            SELECT 
                SUM(calls_total) as total_calls,
                SUM(calls_answered) as total_answered,
                SUM(calls_failed) as total_failed,
                AVG(asr) as avg_asr,
                AVG(acd) as avg_acd,
                AVG(fail_rate) as avg_fail_rate,
                MIN(asr) as min_asr,
                MAX(asr) as max_asr,
                STDDEV(asr) as stddev_asr
            FROM carrier_metrics
            WHERE carrier_id = %s
            AND window_type = %s
            AND window_start BETWEEN %s AND %s
        """
        
        aggregates = await self.db.fetchone(
            query,
            (carrier_id, window, start_date, end_date)
        )
        
        # Get SIP error distribution
        query = """
            SELECT 
                sip_code,
                sip_reason,
                COUNT(*) as count
            FROM call_events
            WHERE carrier_id = %s
            AND start_ts BETWEEN %s AND %s
            AND sip_code >= 400
            GROUP BY sip_code, sip_reason
            ORDER BY count DESC
            LIMIT 10
        """
        
        error_distribution = await self.db.fetchall(
            query,
            (carrier_id, start_date, end_date)
        )
        
        return {
            'carrier_id': carrier_id,
            'window': window,
            'start_date': start_date.isoformat(),
            'end_date': end_date.isoformat(),
            'time_series': time_series,
            'aggregates': aggregates,
            'error_distribution': error_distribution
        }
    
    async def get_realtime_metrics(self) -> Dict[str, Any]:
        """Get real-time metrics from Redis"""
        await self.connect_redis()
        
        metrics = {
            'timestamp': datetime.utcnow().isoformat(),
            'active_calls': 0,
            'calls_per_second': 0,
            'carriers_active': 0,
            'carriers_degraded': 0,
            'carriers_failed': 0,
            'overall_asr': 0,
            'overall_acd': 0
        }
        
        # Get current minute key
        now = datetime.utcnow()
        minute_key = int(now.replace(second=0, microsecond=0).timestamp() / 60)
        
        # Get carrier list
        carriers = await self.db.fetchall("SELECT id FROM carriers WHERE enabled = 1")
        
        total_calls = 0
        total_answered = 0
        total_duration = 0
        
        for carrier in carriers:
            carrier_id = carrier['id']
            
            # Get metrics from Redis
            calls = await self.redis.get(f"calls:{carrier_id}:{minute_key}")
            answered = await self.redis.get(f"answered:{carrier_id}:{minute_key}")
            duration = await self.redis.get(f"duration:{carrier_id}:{minute_key}")
            errors = await self.redis.get(f"errors:{carrier_id}:{minute_key}")
            
            calls = int(calls or 0)
            answered = int(answered or 0)
            duration = int(duration or 0)
            errors = int(errors or 0)
            
            total_calls += calls
            total_answered += answered
            total_duration += duration
            
            # Categorize carrier status
            if calls > 0:
                metrics['carriers_active'] += 1
                asr = answered / calls if calls > 0 else 0
                
                if asr < 0.2 or (errors / calls if calls > 0 else 0) > 0.5:
                    metrics['carriers_failed'] += 1
                elif asr < 0.4:
                    metrics['carriers_degraded'] += 1
        
        # Calculate overall metrics
        if total_calls > 0:
            metrics['overall_asr'] = total_answered / total_calls
            metrics['calls_per_second'] = total_calls / 60
        
        if total_answered > 0:
            metrics['overall_acd'] = total_duration / total_answered
        
        # Get system load (simplified)
        metrics['system_load'] = {
            'cpu': 0,  # Would get from system metrics
            'memory': 0,
            'network': 0
        }
        
        return metrics
    
    async def query_metrics(self, query: Dict) -> List[Dict]:
        """Query historical metrics with filters"""
        conditions = ["1=1"]
        params = []
        
        # Build WHERE conditions
        if query.get('carrier_ids'):
            placeholders = ','.join(['%s'] * len(query['carrier_ids']))
            conditions.append(f"cm.carrier_id IN ({placeholders})")
            params.extend(query['carrier_ids'])
        
        if query.get('window'):
            conditions.append("cm.window_type = %s")
            params.append(query['window'])
        
        if query.get('start_date'):
            conditions.append("cm.window_start >= %s")
            params.append(query['start_date'])
        
        if query.get('end_date'):
            conditions.append("cm.window_end <= %s")
            params.append(query['end_date'])
        
        where_clause = " AND ".join(conditions)
        
        # Build query
        sql = f"""
            SELECT 
                cm.*,
                c.name as carrier_name
            FROM carrier_metrics cm
            JOIN carriers c ON cm.carrier_id = c.id
            WHERE {where_clause}
            ORDER BY cm.window_start DESC
            LIMIT %s OFFSET %s
        """
        
        params.extend([query.get('limit', 100), query.get('offset', 0)])
        
        return await self.db.fetchall(sql, tuple(params))
    
    async def get_active_alerts(self) -> List[Dict]:
        """Check for currently active alerts"""
        alerts = []
        
        # Get alert rules
        rules = await self.db.fetchall("SELECT * FROM alert_rules WHERE enabled = 1")
        
        for rule in rules:
            # Check each rule against current metrics
            triggered = await self._check_alert_rule(rule)
            
            if triggered:
                alerts.append({
                    'rule_id': rule['id'],
                    'rule_name': rule['name'],
                    'metric_type': rule['metric_type'],
                    'severity': rule['severity'],
                    'triggered_at': datetime.utcnow().isoformat(),
                    'details': triggered
                })
        
        return alerts
    
    async def _check_alert_rule(self, rule: Dict) -> Optional[Dict]:
        """Check if an alert rule is triggered"""
        metric_type = rule['metric_type']
        threshold = rule['threshold_value']
        operator = rule['comparison_operator']
        
        # Get current metric value based on type
        if metric_type == 'asr':
            query = """
                SELECT AVG(asr) as value
                FROM carrier_metrics
                WHERE window_type = '5min'
                AND window_start >= DATE_SUB(NOW(), INTERVAL 5 MINUTE)
            """
        elif metric_type == 'fail_rate':
            query = """
                SELECT AVG(fail_rate) as value
                FROM carrier_metrics
                WHERE window_type = '5min'
                AND window_start >= DATE_SUB(NOW(), INTERVAL 5 MINUTE)
            """
        elif metric_type == 'circuit_breaker':
            query = """
                SELECT COUNT(*) as value
                FROM circuit_breaker_status
                WHERE status = 'open'
            """
        else:
            return None
        
        result = await self.db.fetchone(query)
        
        if not result or result['value'] is None:
            return None
        
        current_value = float(result['value'])
        
        # Check threshold
        triggered = False
        if operator == '>':
            triggered = current_value > threshold
        elif operator == '<':
            triggered = current_value < threshold
        elif operator == '>=':
            triggered = current_value >= threshold
        elif operator == '<=':
            triggered = current_value <= threshold
        elif operator == '=':
            triggered = current_value == threshold
        elif operator == '!=':
            triggered = current_value != threshold
        
        if triggered:
            return {
                'current_value': current_value,
                'threshold_value': threshold,
                'operator': operator
            }
        
        return None