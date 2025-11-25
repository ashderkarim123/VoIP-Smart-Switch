#!/usr/bin/env python3
"""
RabbitMQ event publisher for Kamailio call events
"""
import sys
import json
import pika
import os
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# RabbitMQ connection parameters
RABBITMQ_HOST = os.getenv('RABBITMQ_HOST', 'rabbitmq')
RABBITMQ_PORT = int(os.getenv('RABBITMQ_PORT', 5672))
RABBITMQ_USER = os.getenv('RABBITMQ_USER', 'admin')
RABBITMQ_PASS = os.getenv('RABBITMQ_PASS', 'adminpass')
RABBITMQ_QUEUE = os.getenv('RABBITMQ_QUEUE', 'call_events')
RABBITMQ_EXCHANGE = os.getenv('RABBITMQ_EXCHANGE', 'call_routing')

def publish_event(event_json_str):
    """Publish event to RabbitMQ"""
    try:
        # Parse JSON to validate
        event = json.loads(event_json_str)
        
        # Connect to RabbitMQ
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
        
        # Publish message
        channel.basic_publish(
            exchange=RABBITMQ_EXCHANGE,
            routing_key='call_event',
            body=event_json_str,
            properties=pika.BasicProperties(
                delivery_mode=2,  # Make message persistent
                content_type='application/json'
            )
        )
        
        connection.close()
        logger.info(f"Published event: {event.get('call_id', 'unknown')}")
        return True
        
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON: {e}")
        return False
    except Exception as e:
        logger.error(f"Failed to publish event: {e}")
        return False

if __name__ == '__main__':
    if len(sys.argv) < 2:
        logger.error("Usage: publish_event.py <json_event>")
        sys.exit(1)
    
    event_json = sys.argv[1]
    success = publish_event(event_json)
    sys.exit(0 if success else 1)
