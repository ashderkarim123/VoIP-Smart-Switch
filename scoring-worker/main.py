#!/usr/bin/env python3
"""
Scoring Worker Service
Consumes call events from RabbitMQ, updates Redis metrics, and computes carrier scores
"""
import os
import json
import time
import logging
import threading
from datetime import datetime, timedelta
from typing import Dict, Optional
import pika
import redis
import mysql.connector
from mysql.connector import Error
import yaml
from fastapi import FastAPI
from fastapi.responses import JSONResponse
import uvicorn

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Configuration
CONFIG_FILE = os.getenv('CONFIG_FILE', '/app/config/scoring_config.yaml')
DB_HOST = os.getenv('DB_HOST', 'mysql')
DB_NAME = os.getenv('DB_NAME', 'vicidial_routing')
DB_USER = os.getenv('DB_USER', 'routing_user')
DB_PASS = os.getenv('DB_PASS', 'routing_pass')
REDIS_HOST = os.getenv('REDIS_HOST', 'redis')
REDIS_PORT = int(os.getenv('REDIS_PORT', 6379))
RABBITMQ_HOST = os.getenv('RABBITMQ_HOST', 'rabbitmq')
RABBITMQ_PORT = int(os.getenv('RABBITMQ_PORT', 5672))
RABBITMQ_USER = os.getenv('RABBITMQ_USER', 'admin')
RABBITMQ_PASS = os.getenv('RABBITMQ_PASS', 'adminpass')
RABBITMQ_QUEUE = os.getenv('RABBITMQ_QUEUE', 'call_events')
RABBITMQ_EXCHANGE = os.getenv('RABBITMQ_EXCHANGE', 'call_routing')
SCORE_UPDATE_INTERVAL = int(os.getenv('SCORE_UPDATE_INTERVAL', 60))  # seconds

# FastAPI app for health checks and metrics
app = FastAPI(title="Scoring Worker API")

# Global state
redis_client = None
db_connection = None
config = None
last_score_update = 0


def load_config() -> Dict:
    """Load configuration from YAML file"""
    default_config = {
        'scoring': {
            'weights': {
                'asr': 50,
                'acd': 30,
                'fail': 40,
                'priority': 10
            },
            'windows': {
                'short_minutes': 5,
                'medium_minutes': 60,
                'long_minutes': 1440
            },
            'smoothing': {
                'enabled': True,
                'alpha': 0.3
            }
        },
        'circuit_breaker': {
            'fail_threshold': 0.3,
            'window_minutes': 5,
            'cooldown_minutes': 10
        }
    }
    
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r') as f:
                file_config = yaml.safe_load(f)
                default_config.update(file_config)
        except Exception as e:
            logger.warning(f"Failed to load config file: {e}, using defaults")
    
    return default_config


def get_redis_client():
    """Get Redis client connection"""
    global redis_client
    if redis_client is None:
        redis_client = redis.Redis(
            host=REDIS_HOST,
            port=REDIS_PORT,
            decode_responses=True,
            socket_connect_timeout=5,
            socket_timeout=5
        )
        try:
            redis_client.ping()
            logger.info("Connected to Redis")
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            raise
    return redis_client


def get_db_connection():
    """Get MySQL database connection"""
    global db_connection
    if db_connection is None or not db_connection.is_connected():
        try:
            db_connection = mysql.connector.connect(
                host=DB_HOST,
                database=DB_NAME,
                user=DB_USER,
                password=DB_PASS,
                autocommit=False
            )
            logger.info("Connected to MySQL")
        except Error as e:
            logger.error(f"Failed to connect to MySQL: {e}")
            raise
    return db_connection


def get_carrier_id_from_destination(destination: str) -> Optional[int]:
    """Extract carrier_id from destination URI"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        # Try to match destination in dispatcher table
        cursor.execute(
            "SELECT carrier_id FROM dispatcher WHERE destination = %s",
            (destination,)
        )
        result = cursor.fetchone()
        cursor.close()
        
        if result and result.get('carrier_id'):
            return result['carrier_id']
        
        # Try to match in carriers table by SIP URI
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT id FROM carriers WHERE sip_uri LIKE %s",
            (f"%{destination}%",)
        )
        result = cursor.fetchone()
        cursor.close()
        
        return result['id'] if result else None
        
    except Exception as e:
        logger.error(f"Error getting carrier_id: {e}")
        return None


def update_redis_buckets(event: Dict):
    """Update Redis minute-level buckets for metrics"""
    try:
        r = get_redis_client()
        
        # Extract carrier_id
        carrier_id = event.get('carrier_id')
        if not carrier_id:
            destination = event.get('destination', '')
            carrier_id = get_carrier_id_from_destination(destination)
            if not carrier_id:
                logger.warning(f"Could not determine carrier_id for destination: {destination}")
                return
        
        # Get current minute (epoch minute)
        now = datetime.now()
        minute_key = int(now.timestamp() // 60)
        
        # Update buckets
        minute_prefix = f"{minute_key}"
        
        # Increment calls counter
        r.incr(f"calls:{carrier_id}:{minute_prefix}")
        
        # If answered, increment answered counter
        if event.get('answered', False):
            r.incr(f"answered:{carrier_id}:{minute_prefix}")
        
        # Add duration (in seconds)
        duration = event.get('duration_seconds', 0)
        if duration > 0:
            r.incrby(f"duration:{carrier_id}:{minute_prefix}", duration)
        
        # Track errors (4xx, 5xx, 6xx)
        sip_code = event.get('sip_code', 0)
        if sip_code >= 400:
            r.incr(f"errors:{carrier_id}:{minute_prefix}")
        
        # Set TTL for buckets (48 hours)
        ttl = 48 * 60 * 60
        for key_pattern in [f"calls:{carrier_id}:{minute_prefix}",
                           f"answered:{carrier_id}:{minute_prefix}",
                           f"duration:{carrier_id}:{minute_prefix}",
                           f"errors:{carrier_id}:{minute_prefix}"]:
            r.expire(key_pattern, ttl)
        
        logger.debug(f"Updated Redis buckets for carrier {carrier_id}, minute {minute_prefix}")
        
    except Exception as e:
        logger.error(f"Error updating Redis buckets: {e}")


def store_call_event(event: Dict):
    """Store call event in MySQL"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        carrier_id = event.get('carrier_id')
        if not carrier_id:
            destination = event.get('destination', '')
            carrier_id = get_carrier_id_from_destination(destination)
        
        # Parse timestamps
        start_ts = event.get('start_ts')
        end_ts = event.get('end_ts')
        
        cursor.execute("""
            INSERT INTO call_events 
            (carrier_id, call_id, from_uri, to_uri, dst, sip_code, sip_reason,
             start_ts, end_ts, duration_seconds, answered, failover_attempts,
             routing_time_ms, kamailio_node)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            carrier_id,
            event.get('call_id'),
            event.get('from_uri'),
            event.get('to_uri'),
            event.get('dst'),
            event.get('sip_code'),
            event.get('sip_reason'),
            start_ts,
            end_ts,
            event.get('duration_seconds', 0),
            1 if event.get('answered', False) else 0,
            event.get('failover_attempts', 0),
            event.get('routing_time_ms', 0),
            event.get('kamailio_node', 'unknown')
        ))
        
        conn.commit()
        cursor.close()
        
    except Exception as e:
        logger.error(f"Error storing call event: {e}")
        if conn:
            conn.rollback()


def get_metrics_from_redis(carrier_id: int, window_minutes: int) -> Dict:
    """Get aggregated metrics from Redis for a time window"""
    try:
        r = get_redis_client()
        
        now = datetime.now()
        current_minute = int(now.timestamp() // 60)
        
        total_calls = 0
        total_answered = 0
        total_duration = 0
        total_errors = 0
        
        # Aggregate over window
        for i in range(window_minutes):
            minute_key = current_minute - i
            minute_prefix = str(minute_key)
            
            calls = r.get(f"calls:{carrier_id}:{minute_prefix}")
            answered = r.get(f"answered:{carrier_id}:{minute_prefix}")
            duration = r.get(f"duration:{carrier_id}:{minute_prefix}")
            errors = r.get(f"errors:{carrier_id}:{minute_prefix}")
            
            if calls:
                total_calls += int(calls)
            if answered:
                total_answered += int(answered)
            if duration:
                total_duration += int(duration)
            if errors:
                total_errors += int(errors)
        
        # Calculate metrics
        asr = (total_answered / total_calls) if total_calls > 0 else 0.0
        acd = (total_duration / total_answered) if total_answered > 0 else 0.0
        fail_rate = (total_errors / total_calls) if total_calls > 0 else 0.0
        
        return {
            'calls_total': total_calls,
            'calls_answered': total_answered,
            'calls_failed': total_errors,
            'asr': asr,
            'acd': acd,
            'fail_rate': fail_rate
        }
        
    except Exception as e:
        logger.error(f"Error getting metrics from Redis: {e}")
        return {
            'calls_total': 0,
            'calls_answered': 0,
            'calls_failed': 0,
            'asr': 0.0,
            'acd': 0.0,
            'fail_rate': 0.0
        }


def compute_score(carrier_id: int, metrics: Dict, priority: int = 100) -> float:
    """Compute carrier score using configurable weights"""
    global config
    
    weights = config['scoring']['weights']
    
    # Normalize metrics
    norm_asr = min(max(metrics['asr'], 0.0), 1.0)
    norm_acd = min(metrics['acd'] / 120.0, 1.0)  # Normalize to 120 seconds
    norm_fail = min(max(metrics['fail_rate'], 0.0), 1.0)
    norm_priority = priority / 100.0
    
    # Compute score
    score = (
        weights['asr'] * norm_asr +
        weights['acd'] * norm_acd -
        weights['fail'] * norm_fail +
        weights['priority'] * norm_priority
    )
    
    # Apply smoothing if enabled
    if config['scoring']['smoothing']['enabled']:
        # Get previous score from DB
        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute(
                "SELECT score FROM carrier_metrics WHERE carrier_id = %s ORDER BY window_start DESC LIMIT 1",
                (carrier_id,)
            )
            prev_result = cursor.fetchone()
            cursor.close()
            
            if prev_result and prev_result.get('score'):
                prev_score = prev_result['score']
                alpha = config['scoring']['smoothing']['alpha']
                score = alpha * score + (1 - alpha) * prev_score
        except Exception as e:
            logger.debug(f"No previous score found for carrier {carrier_id}: {e}")
    
    return max(0.0, score)  # Ensure non-negative


def update_carrier_scores():
    """Update scores for all enabled carriers"""
    global config, last_score_update
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        # Get all enabled carriers
        cursor.execute("SELECT id, priority FROM carriers WHERE enabled = 1")
        carriers = cursor.fetchall()
        cursor.close()
        
        window_minutes = config['scoring']['windows']['medium_minutes']
        now = datetime.now()
        
        for carrier in carriers:
            carrier_id = carrier['id']
            priority = carrier.get('priority', 100)
            
            # Get metrics from Redis
            metrics = get_metrics_from_redis(carrier_id, window_minutes)
            
            # Compute score
            score = compute_score(carrier_id, metrics, priority)
            
            # Update carrier_metrics table
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO carrier_metrics 
                (carrier_id, window_start, window_duration_minutes, calls_total,
                 calls_answered, calls_failed, asr, acd, fail_rate, score)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                calls_total = VALUES(calls_total),
                calls_answered = VALUES(calls_answered),
                calls_failed = VALUES(calls_failed),
                asr = VALUES(asr),
                acd = VALUES(acd),
                fail_rate = VALUES(fail_rate),
                score = VALUES(score),
                updated_at = NOW()
            """, (
                carrier_id,
                now.replace(second=0, microsecond=0),
                window_minutes,
                metrics['calls_total'],
                metrics['calls_answered'],
                metrics['calls_failed'],
                metrics['asr'],
                metrics['acd'],
                metrics['fail_rate'],
                score
            ))
            
            # Update dispatcher flags (score * 10, rounded)
            dispatcher_flags = int(score * 10)
            cursor.execute("""
                UPDATE dispatcher 
                SET flags = %s 
                WHERE carrier_id = %s
            """, (dispatcher_flags, carrier_id))
            
            conn.commit()
            cursor.close()
            
            logger.info(f"Updated carrier {carrier_id}: score={score:.2f}, flags={dispatcher_flags}, "
                       f"ASR={metrics['asr']:.2%}, ACD={metrics['acd']:.1f}s, "
                       f"fail_rate={metrics['fail_rate']:.2%}")
        
        last_score_update = time.time()
        
    except Exception as e:
        logger.error(f"Error updating carrier scores: {e}")
        if conn:
            conn.rollback()


def process_event(ch, method, properties, body):
    """Process call event from RabbitMQ"""
    try:
        event = json.loads(body.decode('utf-8'))
        logger.debug(f"Received event: {event.get('call_id', 'unknown')}")
        
        # Update Redis buckets
        update_redis_buckets(event)
        
        # Store event in MySQL
        store_call_event(event)
        
        # Acknowledge message
        ch.basic_ack(delivery_tag=method.delivery_tag)
        
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in message: {e}")
        ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
    except Exception as e:
        logger.error(f"Error processing event: {e}")
        ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)


def start_rabbitmq_consumer():
    """Start RabbitMQ consumer"""
    while True:
        try:
            credentials = pika.PlainCredentials(RABBITMQ_USER, RABBITMQ_PASS)
            parameters = pika.ConnectionParameters(
                host=RABBITMQ_HOST,
                port=RABBITMQ_PORT,
                credentials=credentials,
                heartbeat=600,
                blocked_connection_timeout=300
            )
            
            connection = pika.BlockingConnection(parameters)
            channel = connection.channel()
            
            # Declare exchange and queue
            channel.exchange_declare(exchange=RABBITMQ_EXCHANGE, exchange_type='direct', durable=True)
            channel.queue_declare(queue=RABBITMQ_QUEUE, durable=True)
            channel.queue_bind(exchange=RABBITMQ_EXCHANGE, queue=RABBITMQ_QUEUE, routing_key='call_event')
            
            # Set QoS
            channel.basic_qos(prefetch_count=10)
            
            # Start consuming
            logger.info("Starting RabbitMQ consumer...")
            channel.basic_consume(queue=RABBITMQ_QUEUE, on_message_callback=process_event)
            channel.start_consuming()
            
        except pika.exceptions.AMQPConnectionError as e:
            logger.error(f"RabbitMQ connection error: {e}, retrying in 5 seconds...")
            time.sleep(5)
        except Exception as e:
            logger.error(f"RabbitMQ consumer error: {e}, retrying in 5 seconds...")
            time.sleep(5)


def start_score_updater():
    """Start periodic score update thread"""
    while True:
        try:
            time.sleep(SCORE_UPDATE_INTERVAL)
            update_carrier_scores()
        except Exception as e:
            logger.error(f"Error in score updater: {e}")


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    try:
        # Check Redis
        r = get_redis_client()
        r.ping()
        
        # Check MySQL
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT 1")
        cursor.close()
        
        return {
            "status": "healthy",
            "redis": "connected",
            "mysql": "connected",
            "last_score_update": last_score_update
        }
    except Exception as e:
        return JSONResponse(
            status_code=503,
            content={"status": "unhealthy", "error": str(e)}
        )


@app.get("/metrics/carriers")
async def get_all_metrics():
    """Get metrics for all carriers"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT c.id, c.name, c.enabled, c.priority,
                   cm.asr, cm.acd, cm.fail_rate, cm.score,
                   cm.calls_total, cm.calls_answered, cm.calls_failed,
                   cm.updated_at
            FROM carriers c
            LEFT JOIN carrier_metrics cm ON c.id = cm.carrier_id
            ORDER BY cm.score DESC, c.priority DESC
        """)
        results = cursor.fetchall()
        cursor.close()
        return {"carriers": results}
    except Exception as e:
        logger.error(f"Error getting metrics: {e}")
        return JSONResponse(status_code=500, content={"error": str(e)})


@app.get("/metrics/carriers/{carrier_id}")
async def get_carrier_metrics(carrier_id: int):
    """Get metrics for a specific carrier"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT c.id, c.name, c.enabled, c.priority,
                   cm.asr, cm.acd, cm.fail_rate, cm.score,
                   cm.calls_total, cm.calls_answered, cm.calls_failed,
                   cm.updated_at
            FROM carriers c
            LEFT JOIN carrier_metrics cm ON c.id = cm.carrier_id
            WHERE c.id = %s
        """, (carrier_id,))
        result = cursor.fetchone()
        cursor.close()
        
        if not result:
            return JSONResponse(status_code=404, content={"error": "Carrier not found"})
        
        return result
    except Exception as e:
        logger.error(f"Error getting carrier metrics: {e}")
        return JSONResponse(status_code=500, content={"error": str(e)})


def main():
    """Main entry point"""
    global config
    
    logger.info("Starting Scoring Worker Service...")
    
    # Load configuration
    config = load_config()
    logger.info(f"Configuration loaded: {config}")
    
    # Initialize connections
    get_redis_client()
    get_db_connection()
    
    # Start score updater thread
    score_thread = threading.Thread(target=start_score_updater, daemon=True)
    score_thread.start()
    
    # Start RabbitMQ consumer thread
    consumer_thread = threading.Thread(target=start_rabbitmq_consumer, daemon=True)
    consumer_thread.start()
    
    # Start FastAPI server for health checks and metrics
    uvicorn.run(app, host="0.0.0.0", port=8001, log_level="info")


if __name__ == '__main__':
    main()
