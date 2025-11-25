"""Main application entry point for scoring worker"""
import logging
import signal
import sys
import time
import threading
from datetime import datetime

from app.config import settings, scoring_config
from app.event_consumer import consumer
from app.scorer import scorer
from app.database import SessionLocal, engine, Base
from app.redis_client import redis_client
from app.api import app

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)


class ScoringWorker:
    """Main scoring worker application"""
    
    def __init__(self):
        self.should_stop = False
        self.scoring_thread = None
        self.consumer_thread = None
        self.api_thread = None
    
    def start(self):
        """Start the worker"""
        logger.info(f"Starting Scoring Worker {settings.worker_id}")
        
        # Register signal handlers
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
        
        # Wait for database to be ready
        self._wait_for_db()
        
        # Wait for Redis to be ready
        self._wait_for_redis()
        
        # Initialize database tables
        try:
            Base.metadata.create_all(bind=engine)
            logger.info("Database tables initialized")
        except Exception as e:
            logger.error(f"Failed to initialize database: {e}")
            sys.exit(1)
        
        # Start API server in background thread
        self.api_thread = threading.Thread(target=self._run_api, daemon=True)
        self.api_thread.start()
        logger.info("API server started")
        
        # Start event consumer in background thread
        self.consumer_thread = threading.Thread(target=self._run_consumer, daemon=True)
        self.consumer_thread.start()
        logger.info("Event consumer started")
        
        # Run scoring loop in main thread
        self._run_scoring_loop()
    
    def _wait_for_db(self, max_retries=30, delay=2):
        """Wait for database to be ready"""
        logger.info("Waiting for database...")
        for i in range(max_retries):
            try:
                db = SessionLocal()
                db.execute("SELECT 1")
                db.close()
                logger.info("Database is ready")
                return
            except Exception as e:
                if i < max_retries - 1:
                    logger.debug(f"Database not ready, retrying... ({e})")
                    time.sleep(delay)
                else:
                    logger.error(f"Database connection failed after {max_retries} attempts")
                    raise
    
    def _wait_for_redis(self, max_retries=30, delay=2):
        """Wait for Redis to be ready"""
        logger.info("Waiting for Redis...")
        for i in range(max_retries):
            try:
                if redis_client.health_check():
                    logger.info("Redis is ready")
                    return
            except Exception as e:
                if i < max_retries - 1:
                    logger.debug(f"Redis not ready, retrying... ({e})")
                    time.sleep(delay)
                else:
                    logger.error(f"Redis connection failed after {max_retries} attempts")
                    raise
    
    def _run_api(self):
        """Run FastAPI server"""
        import uvicorn
        uvicorn.run(
            app,
            host="0.0.0.0",
            port=settings.health_check_port,
            log_level=settings.log_level.lower()
        )
    
    def _run_consumer(self):
        """Run RabbitMQ consumer"""
        max_retries = 5
        retry_delay = 5
        
        for attempt in range(max_retries):
            try:
                consumer.start_consuming()
                break
            except Exception as e:
                logger.error(f"Consumer error (attempt {attempt + 1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    time.sleep(retry_delay)
                else:
                    logger.error("Consumer failed after max retries")
    
    def _run_scoring_loop(self):
        """Run periodic scoring loop"""
        logger.info(f"Starting scoring loop (interval: {settings.scoring_interval_seconds}s)")
        
        while not self.should_stop:
            try:
                start_time = time.time()
                
                # Score all carriers
                db = SessionLocal()
                try:
                    scorer.score_all_carriers(db)
                finally:
                    db.close()
                
                # Calculate elapsed time
                elapsed = time.time() - start_time
                logger.info(f"Scoring cycle completed in {elapsed:.2f}s")
                
                # Sleep until next interval
                sleep_time = max(0, settings.scoring_interval_seconds - elapsed)
                if sleep_time > 0:
                    time.sleep(sleep_time)
                
            except KeyboardInterrupt:
                logger.info("Received interrupt signal")
                break
            except Exception as e:
                logger.error(f"Error in scoring loop: {e}")
                time.sleep(settings.scoring_interval_seconds)
        
        logger.info("Scoring loop stopped")
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals"""
        logger.info(f"Received signal {signum}, shutting down...")
        self.should_stop = True
        consumer.stop()
        sys.exit(0)


def main():
    """Main entry point"""
    worker = ScoringWorker()
    worker.start()


if __name__ == "__main__":
    main()
