"""Prometheus metrics for monitoring"""

from prometheus_client import Counter, Histogram, Gauge, CollectorRegistry, generate_latest
import time

# Create a custom registry
registry = CollectorRegistry()


class PrometheusMetrics:
    """Prometheus metrics collector"""
    
    def __init__(self):
        # Counters
        self.events_processed = Counter(
            'scoring_events_processed_total',
            'Total number of events processed',
            registry=registry
        )
        
        self.processing_errors = Counter(
            'scoring_processing_errors_total',
            'Total number of processing errors',
            registry=registry
        )
        
        self.scores_calculated = Counter(
            'scoring_scores_calculated_total',
            'Total number of scores calculated',
            ['carrier_id'],
            registry=registry
        )
        
        self.scoring_errors = Counter(
            'scoring_calculation_errors_total',
            'Total number of scoring calculation errors',
            registry=registry
        )
        
        self.health_check_failures = Counter(
            'scoring_health_check_failures_total',
            'Total number of health check failures',
            ['component'],
            registry=registry
        )
        
        # Histograms
        self.processing_duration = Histogram(
            'scoring_event_processing_duration_seconds',
            'Event processing duration',
            registry=registry
        )
        
        self.scoring_duration = Histogram(
            'scoring_calculation_duration_seconds',
            'Score calculation duration',
            registry=registry
        )
        
        self.redis_operation_duration = Histogram(
            'scoring_redis_operation_duration_seconds',
            'Redis operation duration',
            ['operation'],
            registry=registry
        )
        
        self.mysql_operation_duration = Histogram(
            'scoring_mysql_operation_duration_seconds',
            'MySQL operation duration',
            ['operation'],
            registry=registry
        )
        
        # Gauges
        self.current_score = Gauge(
            'scoring_current_carrier_score',
            'Current carrier score',
            ['carrier_id', 'carrier_name'],
            registry=registry
        )
        
        self.current_asr = Gauge(
            'scoring_current_carrier_asr',
            'Current carrier ASR',
            ['carrier_id', 'carrier_name'],
            registry=registry
        )
        
        self.current_acd = Gauge(
            'scoring_current_carrier_acd',
            'Current carrier ACD',
            ['carrier_id', 'carrier_name'],
            registry=registry
        )
        
        self.current_fail_rate = Gauge(
            'scoring_current_carrier_fail_rate',
            'Current carrier fail rate',
            ['carrier_id', 'carrier_name'],
            registry=registry
        )
        
        self.rabbitmq_queue_size = Gauge(
            'scoring_rabbitmq_queue_size',
            'RabbitMQ queue size',
            registry=registry
        )
        
        self.redis_memory_usage = Gauge(
            'scoring_redis_memory_usage_bytes',
            'Redis memory usage',
            registry=registry
        )
        
        self.mysql_connections = Gauge(
            'scoring_mysql_connections',
            'MySQL connection pool size',
            ['state'],
            registry=registry
        )
        
    def get_metrics(self) -> bytes:
        """Get metrics in Prometheus format"""
        return generate_latest(registry)
        
    def record_processing_time(self, duration: float):
        """Record event processing time"""
        self.processing_duration.observe(duration)
        
    def record_scoring_time(self, duration: float):
        """Record score calculation time"""
        self.scoring_duration.observe(duration)
        
    def update_carrier_metrics(self, carrier_id: int, carrier_name: str,
                              score: float, asr: float, acd: float, fail_rate: float):
        """Update carrier-specific metrics"""
        self.current_score.labels(
            carrier_id=str(carrier_id),
            carrier_name=carrier_name
        ).set(score)
        
        self.current_asr.labels(
            carrier_id=str(carrier_id),
            carrier_name=carrier_name
        ).set(asr)
        
        self.current_acd.labels(
            carrier_id=str(carrier_id),
            carrier_name=carrier_name
        ).set(acd)
        
        self.current_fail_rate.labels(
            carrier_id=str(carrier_id),
            carrier_name=carrier_name
        ).set(fail_rate)