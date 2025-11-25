"""Health checker for monitoring component status"""

import asyncio
import aioredis
import aiomysql
import aio_pika
from typing import Dict, Any
from datetime import datetime
import structlog

logger = structlog.get_logger()


class HealthChecker:
    """Health checker for all system components"""
    
    def __init__(self, settings):
        self.settings = settings
        self.checks = {
            'mysql': self.check_mysql,
            'redis': self.check_redis,
            'rabbitmq': self.check_rabbitmq,
        }
        
    async def check_all(self) -> Dict[str, Any]:
        """Run all health checks"""
        results = {
            'timestamp': datetime.utcnow().isoformat(),
            'healthy': True,
            'checks': {}
        }
        
        # Run all checks concurrently
        check_tasks = {name: check() for name, check in self.checks.items()}
        check_results = await asyncio.gather(
            *check_tasks.values(),
            return_exceptions=True
        )
        
        # Process results
        for (name, _), result in zip(check_tasks.items(), check_results):
            if isinstance(result, Exception):
                results['checks'][name] = {
                    'status': 'error',
                    'error': str(result),
                    'healthy': False
                }
                results['healthy'] = False
            else:
                results['checks'][name] = result
                if not result.get('healthy', False):
                    results['healthy'] = False
                    
        return results
        
    async def check_mysql(self) -> Dict[str, Any]:
        """Check MySQL connectivity and performance"""
        start_time = asyncio.get_event_loop().time()
        
        try:
            conn = await aiomysql.connect(
                host=self.settings.mysql_host,
                port=self.settings.mysql_port,
                user=self.settings.mysql_user,
                password=self.settings.mysql_password,
                db=self.settings.mysql_database,
                connect_timeout=5
            )
            
            async with conn.cursor() as cursor:
                # Simple query to test connection
                await cursor.execute("SELECT 1")
                await cursor.fetchone()
                
                # Check replication status if applicable
                await cursor.execute("SHOW SLAVE STATUS")
                slave_status = await cursor.fetchone()
                
            conn.close()
            
            response_time = (asyncio.get_event_loop().time() - start_time) * 1000
            
            return {
                'status': 'healthy',
                'healthy': True,
                'response_time_ms': round(response_time, 2),
                'replication': 'active' if slave_status else 'none'
            }
            
        except Exception as e:
            return {
                'status': 'unhealthy',
                'healthy': False,
                'error': str(e)
            }
            
    async def check_redis(self) -> Dict[str, Any]:
        """Check Redis connectivity and performance"""
        start_time = asyncio.get_event_loop().time()
        
        try:
            redis = await aioredis.create_redis(
                f"redis://{self.settings.redis_host}:{self.settings.redis_port}",
                db=self.settings.redis_db,
                password=self.settings.redis_password
            )
            
            # Ping test
            await redis.ping()
            
            # Get info
            info = await redis.info()
            
            # Check memory usage
            used_memory = int(info.get('used_memory', 0))
            max_memory = int(info.get('maxmemory', 0)) or float('inf')
            memory_usage = (used_memory / max_memory * 100) if max_memory else 0
            
            redis.close()
            await redis.wait_closed()
            
            response_time = (asyncio.get_event_loop().time() - start_time) * 1000
            
            return {
                'status': 'healthy',
                'healthy': True,
                'response_time_ms': round(response_time, 2),
                'memory_usage_percent': round(memory_usage, 2),
                'connected_clients': int(info.get('connected_clients', 0))
            }
            
        except Exception as e:
            return {
                'status': 'unhealthy',
                'healthy': False,
                'error': str(e)
            }
            
    async def check_rabbitmq(self) -> Dict[str, Any]:
        """Check RabbitMQ connectivity"""
        start_time = asyncio.get_event_loop().time()
        
        try:
            connection = await aio_pika.connect_robust(
                self.settings.rabbitmq_url,
                timeout=5
            )
            
            # Check if connection is open
            if connection.is_closed:
                raise Exception("Connection is closed")
                
            await connection.close()
            
            response_time = (asyncio.get_event_loop().time() - start_time) * 1000
            
            return {
                'status': 'healthy',
                'healthy': True,
                'response_time_ms': round(response_time, 2)
            }
            
        except Exception as e:
            return {
                'status': 'unhealthy',
                'healthy': False,
                'error': str(e)
            }