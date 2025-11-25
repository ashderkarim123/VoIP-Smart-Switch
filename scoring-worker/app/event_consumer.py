"""RabbitMQ event consumer for call events"""
import json
import logging
import pika
from datetime import datetime
from typing import Dict
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal, CallEvent, Carrier
from app.redis_client import redis_client

logger = logging.getLogger(__name__)


class EventConsumer:
    """Consume call events from RabbitMQ and update Redis metrics"""
    
    def __init__(self):
        self.connection = None
        self.channel = None
        self.should_stop = False
    
    def connect(self):
        """Establish connection to RabbitMQ"""
        try:
            credentials = pika.PlainCredentials(
                settings.rabbitmq_user,
                settings.rabbitmq_pass
            )
            parameters = pika.ConnectionParameters(
                host=settings.rabbitmq_host,
                port=settings.rabbitmq_port,
                virtual_host=settings.rabbitmq_vhost,
                credentials=credentials,
                heartbeat=600,
                blocked_connection_timeout=300
            )
            
            self.connection = pika.BlockingConnection(parameters)
            self.channel = self.connection.channel()
            
            # Declare exchange
            self.channel.exchange_declare(
                exchange=settings.rabbitmq_exchange,
                exchange_type='topic',
                durable=True
            )
            
            # Declare queue
            result = self.channel.queue_declare(
                queue=settings.rabbitmq_queue,
                durable=True
            )
            queue_name = result.method.queue
            
            # Bind queue to routing keys
            for routing_key in settings.rabbitmq_routing_keys:
                self.channel.queue_bind(
                    exchange=settings.rabbitmq_exchange,
                    queue=queue_name,
                    routing_key=routing_key
                )
            
            # Set QoS
            self.channel.basic_qos(prefetch_count=10)
            
            logger.info(f"Connected to RabbitMQ: {settings.rabbitmq_host}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to connect to RabbitMQ: {e}")
            return False
    
    def start_consuming(self):
        """Start consuming messages"""
        if not self.channel:
            if not self.connect():
                raise Exception("Failed to connect to RabbitMQ")
        
        logger.info("Starting event consumer...")
        
        self.channel.basic_consume(
            queue=settings.rabbitmq_queue,
            on_message_callback=self.on_message,
            auto_ack=False
        )
        
        try:
            self.channel.start_consuming()
        except KeyboardInterrupt:
            logger.info("Stopping consumer...")
            self.stop()
    
    def stop(self):
        """Stop consuming and close connection"""
        self.should_stop = True
        if self.channel:
            self.channel.stop_consuming()
        if self.connection and not self.connection.is_closed:
            self.connection.close()
        logger.info("Event consumer stopped")
    
    def on_message(self, channel, method, properties, body):
        """Handle incoming message"""
        try:
            # Parse JSON event
            event = json.loads(body.decode('utf-8'))
            
            # Process event
            self.process_event(event)
            
            # Acknowledge message
            channel.basic_ack(delivery_tag=method.delivery_tag)
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse event JSON: {e}")
            # Reject and don't requeue malformed messages
            channel.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
            
        except Exception as e:
            logger.error(f"Error processing event: {e}")
            # Nack and requeue for retry
            channel.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
    
    def process_event(self, event: Dict):
        """Process a call event and update metrics"""
        event_type = event.get('event')
        call_id = event.get('call_id')
        carrier_uri = event.get('carrier_uri')
        answered = event.get('answered', False)
        sip_code = event.get('sip_code')
        
        logger.debug(f"Processing event: {event_type} for call {call_id}")
        
        # Get carrier ID from URI
        carrier_id = self._get_carrier_id_from_uri(carrier_uri)
        
        if not carrier_id:
            logger.warning(f"Carrier not found for URI: {carrier_uri}")
            return
        
        # Update Redis metrics
        current_time = datetime.utcnow()
        
        # Always increment total calls
        redis_client.increment_calls(carrier_id, 1, current_time)
        
        if answered:
            # Increment answered calls
            redis_client.increment_answered(carrier_id, 1, current_time)
            
            # Add duration if available (will be updated on BYE)
            # For now, we don't have duration in INVITE
            pass
        else:
            # Increment errors for failed calls
            redis_client.increment_errors(carrier_id, 1, current_time)
        
        # Store event in database for historical analysis
        self._store_event_in_db(event, carrier_id)
        
        logger.debug(
            f"Updated metrics for carrier {carrier_id}: "
            f"answered={answered}, sip_code={sip_code}"
        )
    
    def _get_carrier_id_from_uri(self, carrier_uri: str) -> int:
        """Get carrier ID from SIP URI"""
        if not carrier_uri:
            return None
        
        # Extract hostname from SIP URI (e.g., sip:mock-carrier-a:5070 -> mock-carrier-a)
        try:
            # Remove 'sip:' prefix
            if carrier_uri.startswith('sip:'):
                carrier_uri = carrier_uri[4:]
            
            # Get hostname (before first : or @)
            hostname = carrier_uri.split(':')[0].split('@')[-1]
            
            # Look up carrier by hostname in sip_uri
            db = SessionLocal()
            try:
                carrier = db.query(Carrier).filter(
                    Carrier.sip_uri.like(f"%{hostname}%")
                ).first()
                
                if carrier:
                    return carrier.id
                
            finally:
                db.close()
        
        except Exception as e:
            logger.error(f"Error extracting carrier ID from URI {carrier_uri}: {e}")
        
        return None
    
    def _store_event_in_db(self, event: Dict, carrier_id: int):
        """Store call event in database"""
        db = SessionLocal()
        try:
            call_event = CallEvent(
                carrier_id=carrier_id,
                call_id=event.get('call_id'),
                from_user=event.get('from'),
                to_user=event.get('to'),
                destination_uri=event.get('carrier_uri'),
                sip_code=event.get('sip_code'),
                sip_reason=event.get('sip_reason'),
                start_ts=datetime.fromisoformat(event.get('start_ts', datetime.utcnow().isoformat())),
                answered=event.get('answered', False),
                routing_time_ms=event.get('routing_time_ms'),
                kamailio_node=event.get('kamailio_node'),
                failover_count=event.get('failover_count', 0)
            )
            
            db.add(call_event)
            db.commit()
            
        except Exception as e:
            logger.error(f"Error storing event in database: {e}")
            db.rollback()
        finally:
            db.close()


# Global consumer instance
consumer = EventConsumer()
