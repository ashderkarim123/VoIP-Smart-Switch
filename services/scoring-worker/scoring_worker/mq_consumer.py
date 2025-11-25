from __future__ import annotations

import json
import logging
import threading
import time
from typing import Callable

import pika

from .config import get_settings
from .events import KamailioEvent
from .metrics import EVENT_PUBLISH_ERRORS, EVENTS_PROCESSED


log = logging.getLogger(__name__)
settings = get_settings()


class RabbitPublisher:
    def __init__(self) -> None:
        self._connection: pika.BlockingConnection | None = None
        self._channel: pika.adapters.blocking_connection.BlockingChannel | None = None
        self._ensure_connection()

    def _ensure_connection(self) -> None:
        if self._connection and self._connection.is_open:
            return
        params = pika.URLParameters(settings.rabbitmq_url)
        self._connection = pika.BlockingConnection(params)
        self._channel = self._connection.channel()
        self._channel.queue_declare(queue=settings.rabbitmq_queue, durable=True)

    def publish(self, payload: dict) -> None:
        try:
            self._ensure_connection()
            assert self._channel
            self._channel.basic_publish(
                exchange="",
                routing_key=settings.rabbitmq_queue,
                body=json.dumps(payload).encode(),
                properties=pika.BasicProperties(delivery_mode=2),
            )
        except Exception:
            EVENT_PUBLISH_ERRORS.inc()
            log.exception("Failed to publish event to RabbitMQ")
            self.close()
            raise

    def close(self) -> None:
        if self._channel and self._channel.is_open:
            self._channel.close()
        if self._connection and self._connection.is_open:
            self._connection.close()


class RabbitConsumer(threading.Thread):
    daemon = True

    def __init__(self, handler: Callable[[KamailioEvent], None]):
        super().__init__(name="rabbit-consumer")
        self._handler = handler
        self._stop = threading.Event()
        self._connection: pika.BlockingConnection | None = None
        self._channel: pika.adapters.blocking_connection.BlockingChannel | None = None

    def run(self) -> None:
        while not self._stop.is_set():
            try:
                params = pika.URLParameters(settings.rabbitmq_url)
                self._connection = pika.BlockingConnection(params)
                self._channel = self._connection.channel()
                self._channel.basic_qos(prefetch_count=50)
                self._channel.queue_declare(queue=settings.rabbitmq_queue, durable=True)
                for method_frame, properties, body in self._channel.consume(settings.rabbitmq_queue, inactivity_timeout=1):
                    if self._stop.is_set():
                        break
                    if not body or method_frame is None:
                        continue
                    try:
                        data = json.loads(body)
                        event = KamailioEvent(**data)
                        self._handler(event)
                    except Exception:
                        EVENTS_PROCESSED.labels(status="failed").inc()
                        log.exception("Failed processing call event")
                    finally:
                        if self._channel and method_frame:
                            self._channel.basic_ack(method_frame.delivery_tag)
            except Exception:
                log.exception("RabbitMQ consumer exception, retrying in 5s")
                time.sleep(5)
            finally:
                self._cleanup()

    def stop(self) -> None:
        self._stop.set()
        self._cleanup()

    def _cleanup(self) -> None:
        if self._channel and self._channel.is_open:
            self._channel.close()
        if self._connection and self._connection.is_open:
            self._connection.close()
