#!/usr/bin/env python3
"""
Intelligent Call Routing - Scoring Worker
Main entry point for the scoring service that:
1. Consumes call events from RabbitMQ
2. Updates Redis minute buckets
3. Calculates carrier scores
4. Updates dispatcher flags in MySQL
"""

import asyncio
import signal
import sys
from datetime import datetime
import structlog
from contextlib import asynccontextmanager

from config import Settings
from event_consumer import EventConsumer
from metrics_calculator import MetricsCalculator
from score_updater import ScoreUpdater
from health_checker import HealthChecker
from prometheus_metrics import PrometheusMetrics
import uvicorn
from fastapi import FastAPI
from api_routes import router

# Configure structured logging
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.processors.dict_tracebacks,
        structlog.processors.JSONRenderer()
    ],
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger()


class ScoringWorker:
    """Main scoring worker orchestrator"""
    
    def __init__(self, settings: Settings):
        self.settings = settings
        self.running = False
        self.event_consumer = None
        self.metrics_calculator = None
        self.score_updater = None
        self.health_checker = None
        self.prometheus = None
        self.tasks = []
        
    async def startup(self):
        """Initialize all components"""
        logger.info("Starting scoring worker", 
                   version="1.0.0",
                   environment=self.settings.environment)
        
        # Initialize Prometheus metrics
        self.prometheus = PrometheusMetrics()
        
        # Initialize components
        self.event_consumer = EventConsumer(self.settings)
        self.metrics_calculator = MetricsCalculator(self.settings)
        self.score_updater = ScoreUpdater(self.settings)
        self.health_checker = HealthChecker(self.settings)
        
        # Connect to services
        await self.event_consumer.connect()
        await self.metrics_calculator.connect()
        await self.score_updater.connect()
        
        self.running = True
        logger.info("Scoring worker initialized successfully")
        
    async def shutdown(self):
        """Gracefully shutdown all components"""
        logger.info("Shutting down scoring worker")
        self.running = False
        
        # Cancel all running tasks
        for task in self.tasks:
            if not task.done():
                task.cancel()
        
        if self.tasks:
            await asyncio.gather(*self.tasks, return_exceptions=True)
        
        # Disconnect services
        if self.event_consumer:
            await self.event_consumer.disconnect()
        if self.metrics_calculator:
            await self.metrics_calculator.disconnect()
        if self.score_updater:
            await self.score_updater.disconnect()
            
        logger.info("Scoring worker shutdown complete")
        
    async def process_events(self):
        """Main event processing loop"""
        logger.info("Starting event processing loop")
        
        async for event in self.event_consumer.consume():
            if not self.running:
                break
                
            try:
                # Record metric
                self.prometheus.events_processed.inc()
                
                # Process event
                logger.debug("Processing event", event=event)
                
                # Update Redis buckets
                await self.metrics_calculator.update_buckets(event)
                
                # Check if we should recalculate scores
                if await self.should_recalculate_scores():
                    await self.calculate_and_update_scores()
                    
            except Exception as e:
                logger.error("Error processing event", error=str(e), event=event)
                self.prometheus.processing_errors.inc()
                
    async def should_recalculate_scores(self) -> bool:
        """Check if enough time has passed to recalculate scores"""
        last_update = await self.metrics_calculator.get_last_update_time()
        if not last_update:
            return True
            
        time_since_update = (datetime.utcnow() - last_update).total_seconds()
        return time_since_update >= self.settings.scoring_interval
        
    async def calculate_and_update_scores(self):
        """Calculate scores for all carriers and update dispatcher"""
        logger.info("Calculating carrier scores")
        
        try:
            # Get all active carriers
            carriers = await self.score_updater.get_active_carriers()
            
            for carrier in carriers:
                # Calculate metrics from Redis
                metrics = await self.metrics_calculator.calculate_metrics(
                    carrier['id'],
                    self.settings.scoring_windows
                )
                
                # Calculate score
                score = self.calculate_score(metrics, carrier['priority'])
                
                # Update database
                await self.score_updater.update_carrier_score(
                    carrier['id'],
                    metrics,
                    score
                )
                
                # Update dispatcher flags
                await self.score_updater.update_dispatcher_flags(
                    carrier['id'],
                    score
                )
                
                self.prometheus.scores_calculated.inc()
                logger.info("Updated carrier score",
                           carrier_id=carrier['id'],
                           carrier_name=carrier['name'],
                           score=score,
                           metrics=metrics)
                           
        except Exception as e:
            logger.error("Error calculating scores", error=str(e))
            self.prometheus.scoring_errors.inc()
            
    def calculate_score(self, metrics: dict, priority: int) -> float:
        """Calculate carrier score using weighted formula"""
        weights = self.settings.scoring_weights
        
        # Normalize metrics
        norm_asr = metrics.get('asr', 0)
        norm_acd = min(metrics.get('acd', 0) / 120, 1.0)
        norm_fail = min(metrics.get('fail_rate', 0), 1.0)
        norm_priority = priority / 100.0
        
        # Calculate weighted score
        score = (
            weights['asr'] * norm_asr +
            weights['acd'] * norm_acd -
            weights['fail'] * norm_fail +
            weights['priority'] * norm_priority
        )
        
        # Apply smoothing if enabled
        if self.settings.enable_ema_smoothing:
            score = self.apply_ema_smoothing(score, metrics.get('previous_score', score))
            
        return max(0, min(100, score))  # Clamp between 0 and 100
        
    def apply_ema_smoothing(self, new_score: float, previous_score: float) -> float:
        """Apply Exponential Moving Average smoothing"""
        alpha = self.settings.ema_alpha
        return alpha * new_score + (1 - alpha) * previous_score
        
    async def periodic_health_check(self):
        """Periodic health check of all components"""
        while self.running:
            try:
                await asyncio.sleep(30)  # Check every 30 seconds
                
                health_status = await self.health_checker.check_all()
                if not health_status['healthy']:
                    logger.warning("Health check failed", status=health_status)
                    self.prometheus.health_check_failures.inc()
                    
            except Exception as e:
                logger.error("Error in health check", error=str(e))
                
    async def run(self):
        """Main run loop"""
        await self.startup()
        
        try:
            # Create concurrent tasks
            self.tasks = [
                asyncio.create_task(self.process_events()),
                asyncio.create_task(self.periodic_health_check()),
            ]
            
            # Wait for all tasks
            await asyncio.gather(*self.tasks)
            
        except asyncio.CancelledError:
            logger.info("Worker cancelled")
        finally:
            await self.shutdown()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """FastAPI lifespan manager"""
    # Startup
    settings = Settings()
    app.state.worker = ScoringWorker(settings)
    asyncio.create_task(app.state.worker.run())
    yield
    # Shutdown
    await app.state.worker.shutdown()


# Create FastAPI app for health checks and admin endpoints
app = FastAPI(
    title="Scoring Worker API",
    version="1.0.0",
    lifespan=lifespan
)

app.include_router(router, prefix="/api")


def handle_signal(signum, frame):
    """Handle shutdown signals"""
    logger.info(f"Received signal {signum}, shutting down...")
    sys.exit(0)


def main():
    """Main entry point"""
    # Register signal handlers
    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)
    
    # Start the server with API and worker
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8001,
        log_level="info"
    )


if __name__ == "__main__":
    main()