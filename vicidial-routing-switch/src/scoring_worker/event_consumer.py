"""RabbitMQ event consumer for call events"""

import json
import asyncio
from typing import AsyncGenerator, Dict, Any, Optional
from datetime import datetime
import aio_pika
import structlog
from tenacity import retry, stop_after_attempt, wait_exponential

logger = structlog.get_logger()


class EventConsumer:
    """Consumes call events from RabbitMQ"""
    
    def __init__(self, settings):
        self.settings = settings
        self.connection = None
        self.channel = None
        self.queue = None
        self.exchange = None
        
    @retry(stop=stop_after_attempt(5), wait=wait_exponential(multiplier=1, max=10))
    async def connect(self):
        """Connect to RabbitMQ with retry logic"""
        logger.info("Connecting to RabbitMQ", host=self.settings.rabbitmq_host)
        
        try:
            # Create connection
            self.connection = await aio_pika.connect_robust(
                self.settings.rabbitmq_url,
                loop=asyncio.get_event_loop()
            )
            
            # Create channel
            self.channel = await self.connection.channel()
            await self.channel.set_qos(prefetch_count=10)
            
            # Declare exchange
            self.exchange = await self.channel.declare_exchange(
                self.settings.rabbitmq_exchange,
                aio_pika.ExchangeType.TOPIC,
                durable=True
            )
            
            # Declare queue
            self.queue = await self.channel.declare_queue(
                self.settings.rabbitmq_queue,
                durable=True,
                arguments={
                    'x-message-ttl': 300000,  # 5 minutes TTL
                    'x-max-length': 10000,     # Max 10k messages
                    'x-overflow': 'drop-head'   # Drop oldest when full
                }
            )
            
            # Bind queue to exchange
            await self.queue.bind(
                self.exchange,
                routing_key=self.settings.rabbitmq_routing_key
            )
            
            logger.info("Connected to RabbitMQ successfully")
            
        except Exception as e:
            logger.error("Failed to connect to RabbitMQ", error=str(e))
            raise
            
    async def disconnect(self):
        """Disconnect from RabbitMQ"""
        if self.connection and not self.connection.is_closed:
            await self.connection.close()
            logger.info("Disconnected from RabbitMQ")
            
    async def consume(self) -> AsyncGenerator[Dict[str, Any], None]:
        """Consume messages from queue"""
        if not self.queue:
            await self.connect()
            
        async with self.queue.iterator() as queue_iter:
            async for message in queue_iter:
                try:
                    # Parse message body
                    event = self.parse_message(message)
                    
                    if event:
                        logger.debug("Received event", 
                                   call_id=event.get('call_id'),
                                   event_type=event.get('event_type'))
                        
                        # Acknowledge message
                        await message.ack()
                        
                        # Yield the event for processing
                        yield event
                    else:
                        # Reject invalid message
                        await message.reject(requeue=False)
                        
                except Exception as e:
                    logger.error("Error processing message", error=str(e))
                    # Requeue message for retry
                    await message.reject(requeue=True)
                    
    def parse_message(self, message: aio_pika.IncomingMessage) -> Optional[Dict[str, Any]]:
        """Parse and validate message"""
        try:
            # Decode message body
            body = message.body.decode('utf-8')
            data = json.loads(body)
            
            # Validate required fields
            required_fields = ['call_id', 'event_type', 'timestamp']
            if not all(field in data for field in required_fields):
                logger.warning("Invalid message format", data=data)
                return None
                
            # Parse timestamp if string
            if isinstance(data['timestamp'], str):
                data['timestamp'] = datetime.fromisoformat(data['timestamp'])
                
            # Add metadata
            data['_metadata'] = {
                'routing_key': message.routing_key,
                'headers': dict(message.headers) if message.headers else {},
                'received_at': datetime.utcnow()
            }
            
            return data
            
        except (json.JSONDecodeError, KeyError, ValueError) as e:
            logger.error("Failed to parse message", error=str(e), body=message.body[:200])
            return None
            
    async def publish_event(self, event: Dict[str, Any], routing_key: str = None):
        """Publish an event to the exchange"""
        if not self.exchange:
            await self.connect()
            
        routing_key = routing_key or "call.event"
        
        try:
            # Serialize event
            if 'timestamp' in event and isinstance(event['timestamp'], datetime):
                event['timestamp'] = event['timestamp'].isoformat()
                
            body = json.dumps(event).encode('utf-8')
            
            # Create message
            message = aio_pika.Message(
                body=body,
                content_type='application/json',
                delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
                timestamp=datetime.utcnow()
            )
            
            # Publish
            await self.exchange.publish(
                message,
                routing_key=routing_key
            )
            
            logger.debug("Published event", routing_key=routing_key, event_type=event.get('event_type'))
            
        except Exception as e:
            logger.error("Failed to publish event", error=str(e), event=event)