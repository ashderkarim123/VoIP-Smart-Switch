"""Database operations for Admin API"""

import aiomysql
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
import json
import structlog
import os

logger = structlog.get_logger()


class Database:
    """Database connection and operations manager"""
    
    def __init__(self):
        self.pool = None
        self.config = {
            'host': os.getenv('MYSQL_HOST', 'localhost'),
            'port': int(os.getenv('MYSQL_PORT', 3306)),
            'user': os.getenv('MYSQL_USER', 'routing_user'),
            'password': os.getenv('MYSQL_PASSWORD'),
            'db': os.getenv('MYSQL_DATABASE', 'routing_switch'),
            'minsize': 5,
            'maxsize': 20,
            'autocommit': True,
            'echo': False
        }
    
    async def connect(self):
        """Create database connection pool"""
        logger.info("Creating MySQL connection pool")
        self.pool = await aiomysql.create_pool(**self.config)
        logger.info("Database connected")
    
    async def disconnect(self):
        """Close database connection pool"""
        if self.pool:
            self.pool.close()
            await self.pool.wait_closed()
            logger.info("Database disconnected")
    
    async def execute(self, query: str, params: tuple = None) -> int:
        """Execute a query and return affected rows"""
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cursor:
                await cursor.execute(query, params)
                return cursor.rowcount
    
    async def fetchone(self, query: str, params: tuple = None) -> Optional[Dict]:
        """Fetch one row as dictionary"""
        async with self.pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cursor:
                await cursor.execute(query, params)
                return await cursor.fetchone()
    
    async def fetchall(self, query: str, params: tuple = None) -> List[Dict]:
        """Fetch all rows as list of dictionaries"""
        async with self.pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cursor:
                await cursor.execute(query, params)
                return await cursor.fetchall()
    
    async def insert(self, table: str, data: Dict) -> int:
        """Insert data and return last insert id"""
        columns = ', '.join(data.keys())
        placeholders = ', '.join(['%s'] * len(data))
        query = f"INSERT INTO {table} ({columns}) VALUES ({placeholders})"
        
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cursor:
                await cursor.execute(query, tuple(data.values()))
                return cursor.lastrowid
    
    # ===================== User Operations =====================
    
    async def get_user_by_username(self, username: str) -> Optional[Dict]:
        """Get user by username"""
        query = "SELECT * FROM users WHERE username = %s"
        return await self.fetchone(query, (username,))
    
    async def get_user_by_id(self, user_id: int) -> Optional[Dict]:
        """Get user by ID"""
        query = "SELECT * FROM users WHERE id = %s"
        return await self.fetchone(query, (user_id,))
    
    async def create_user(self, **kwargs) -> int:
        """Create new user"""
        return await self.insert('users', kwargs)
    
    async def update_last_login(self, user_id: int):
        """Update user's last login time"""
        query = "UPDATE users SET last_login = NOW() WHERE id = %s"
        await self.execute(query, (user_id,))
    
    # ===================== Carrier Operations =====================
    
    async def get_carriers(self, include_disabled: bool = False) -> List[Dict]:
        """Get all carriers with current metrics"""
        where_clause = "" if include_disabled else "WHERE c.enabled = 1"
        
        query = f"""
            SELECT 
                c.*,
                cm.asr as current_asr,
                cm.acd as current_acd,
                cm.fail_rate as current_fail_rate,
                cm.score as current_score,
                cb.status as circuit_breaker_status,
                COUNT(DISTINCT ce.id) as active_calls,
                ds.total_calls as today_calls
            FROM carriers c
            LEFT JOIN carrier_metrics cm ON c.id = cm.carrier_id 
                AND cm.window_type = '5min'
                AND cm.window_start = (
                    SELECT MAX(window_start) 
                    FROM carrier_metrics 
                    WHERE carrier_id = c.id AND window_type = '5min'
                )
            LEFT JOIN circuit_breaker_status cb ON c.id = cb.carrier_id
            LEFT JOIN call_events ce ON c.id = ce.carrier_id 
                AND ce.end_ts IS NULL
            LEFT JOIN daily_stats ds ON c.id = ds.carrier_id 
                AND ds.stat_date = CURDATE()
            {where_clause}
            GROUP BY c.id
            ORDER BY c.priority DESC, c.name
        """
        
        return await self.fetchall(query)
    
    async def get_carrier(self, carrier_id: int) -> Optional[Dict]:
        """Get specific carrier with metrics"""
        query = """
            SELECT 
                c.*,
                cm.asr as current_asr,
                cm.acd as current_acd,
                cm.fail_rate as current_fail_rate,
                cm.score as current_score,
                cb.status as circuit_breaker_status
            FROM carriers c
            LEFT JOIN carrier_metrics cm ON c.id = cm.carrier_id 
                AND cm.window_type = '5min'
                AND cm.window_start = (
                    SELECT MAX(window_start) 
                    FROM carrier_metrics 
                    WHERE carrier_id = c.id AND window_type = '5min'
                )
            LEFT JOIN circuit_breaker_status cb ON c.id = cb.carrier_id
            WHERE c.id = %s
        """
        
        return await self.fetchone(query, (carrier_id,))
    
    async def create_carrier(self, data: Dict) -> int:
        """Create new carrier"""
        carrier_id = await self.insert('carriers', data)
        
        # Also create dispatcher entry
        dispatcher_data = {
            'setid': 1,
            'destination': data['sip_uri'],
            'flags': 0,
            'priority': data.get('priority', 100),
            'carrier_id': carrier_id,
            'description': data.get('name')
        }
        await self.insert('dispatcher', dispatcher_data)
        
        # Create circuit breaker entry
        cb_data = {
            'carrier_id': carrier_id,
            'status': 'closed',
            'failure_count': 0
        }
        await self.insert('circuit_breaker_status', cb_data)
        
        return carrier_id
    
    async def update_carrier(self, carrier_id: int, data: Dict):
        """Update carrier"""
        if not data:
            return
        
        set_clause = ', '.join([f"{k} = %s" for k in data.keys()])
        query = f"UPDATE carriers SET {set_clause} WHERE id = %s"
        values = list(data.values()) + [carrier_id]
        
        await self.execute(query, tuple(values))
        
        # Update dispatcher if sip_uri changed
        if 'sip_uri' in data:
            query = "UPDATE dispatcher SET destination = %s WHERE carrier_id = %s"
            await self.execute(query, (data['sip_uri'], carrier_id))
    
    async def delete_carrier(self, carrier_id: int):
        """Delete carrier (soft delete by disabling)"""
        query = "UPDATE carriers SET enabled = 0 WHERE id = %s"
        await self.execute(query, (carrier_id,))
        
        # Also disable in dispatcher
        query = "UPDATE dispatcher SET flags = 0 WHERE carrier_id = %s"
        await self.execute(query, (carrier_id,))
    
    async def update_dispatcher_for_carrier(self, carrier_id: int, enabled: bool):
        """Update dispatcher flags for carrier"""
        if enabled:
            # Re-enable with last known score
            query = """
                UPDATE dispatcher d
                JOIN carrier_metrics cm ON d.carrier_id = cm.carrier_id
                SET d.flags = FLOOR(cm.score * 10)
                WHERE d.carrier_id = %s
                AND cm.window_type = '5min'
                AND cm.window_start = (
                    SELECT MAX(window_start)
                    FROM carrier_metrics cm2
                    WHERE cm2.carrier_id = cm.carrier_id
                    AND cm2.window_type = '5min'
                )
            """
        else:
            # Disable
            query = "UPDATE dispatcher SET flags = 0 WHERE carrier_id = %s"
        
        await self.execute(query, (carrier_id,))
    
    # ===================== Routing Rules =====================
    
    async def get_routing_rules(self) -> List[Dict]:
        """Get all routing rules"""
        query = """
            SELECT * FROM routing_rules
            ORDER BY priority DESC, name
        """
        rows = await self.fetchall(query)
        
        # Parse JSON fields
        for row in rows:
            if row.get('conditions'):
                row['conditions'] = json.loads(row['conditions'])
            if row.get('carrier_preferences'):
                row['carrier_preferences'] = json.loads(row['carrier_preferences'])
        
        return rows
    
    async def get_routing_rule(self, rule_id: int) -> Optional[Dict]:
        """Get specific routing rule"""
        query = "SELECT * FROM routing_rules WHERE id = %s"
        row = await self.fetchone(query, (rule_id,))
        
        if row:
            if row.get('conditions'):
                row['conditions'] = json.loads(row['conditions'])
            if row.get('carrier_preferences'):
                row['carrier_preferences'] = json.loads(row['carrier_preferences'])
        
        return row
    
    async def create_routing_rule(self, data: Dict) -> int:
        """Create routing rule"""
        # Convert dict fields to JSON
        if 'conditions' in data:
            data['conditions'] = json.dumps(data['conditions'])
        if 'carrier_preferences' in data:
            data['carrier_preferences'] = json.dumps(data['carrier_preferences'])
        
        return await self.insert('routing_rules', data)
    
    async def update_routing_rule(self, rule_id: int, data: Dict):
        """Update routing rule"""
        # Convert dict fields to JSON
        if 'conditions' in data:
            data['conditions'] = json.dumps(data['conditions'])
        if 'carrier_preferences' in data:
            data['carrier_preferences'] = json.dumps(data['carrier_preferences'])
        
        set_clause = ', '.join([f"{k} = %s" for k in data.keys()])
        query = f"UPDATE routing_rules SET {set_clause} WHERE id = %s"
        values = list(data.values()) + [rule_id]
        
        await self.execute(query, tuple(values))
    
    async def delete_routing_rule(self, rule_id: int):
        """Delete routing rule"""
        query = "DELETE FROM routing_rules WHERE id = %s"
        await self.execute(query, (rule_id,))
    
    # ===================== Alert Rules =====================
    
    async def get_alert_rules(self) -> List[Dict]:
        """Get all alert rules"""
        query = "SELECT * FROM alert_rules ORDER BY severity DESC, name"
        rows = await self.fetchall(query)
        
        # Parse JSON fields
        for row in rows:
            if row.get('notification_channels'):
                row['notification_channels'] = json.loads(row['notification_channels'])
        
        return rows
    
    async def get_alert_rule(self, rule_id: int) -> Optional[Dict]:
        """Get specific alert rule"""
        query = "SELECT * FROM alert_rules WHERE id = %s"
        row = await self.fetchone(query, (rule_id,))
        
        if row and row.get('notification_channels'):
            row['notification_channels'] = json.loads(row['notification_channels'])
        
        return row
    
    async def create_alert_rule(self, data: Dict) -> int:
        """Create alert rule"""
        if 'notification_channels' in data:
            data['notification_channels'] = json.dumps(data['notification_channels'])
        
        return await self.insert('alert_rules', data)
    
    # ===================== Audit Log =====================
    
    async def create_audit_log(self, **kwargs) -> int:
        """Create audit log entry"""
        # Convert dict fields to JSON
        if 'old_value' in kwargs and kwargs['old_value']:
            kwargs['old_value'] = json.dumps(kwargs['old_value'])
        if 'new_value' in kwargs and kwargs['new_value']:
            kwargs['new_value'] = json.dumps(kwargs['new_value'])
        
        return await self.insert('audit_log', kwargs)
    
    async def get_audit_log(self, limit: int = 100, offset: int = 0) -> List[Dict]:
        """Get audit log entries"""
        query = """
            SELECT * FROM audit_log
            ORDER BY created_at DESC
            LIMIT %s OFFSET %s
        """
        rows = await self.fetchall(query, (limit, offset))
        
        # Parse JSON fields
        for row in rows:
            if row.get('old_value'):
                try:
                    row['old_value'] = json.loads(row['old_value'])
                except:
                    pass
            if row.get('new_value'):
                try:
                    row['new_value'] = json.loads(row['new_value'])
                except:
                    pass
        
        return rows