"""Scoring algorithm implementation"""
import logging
from typing import Dict, List, Tuple
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from app.config import scoring_config
from app.redis_client import redis_client
from app.database import Carrier, CarrierMetric, Dispatcher

logger = logging.getLogger(__name__)


class CarrierScorer:
    """Calculate and update carrier scores"""
    
    def __init__(self):
        self.config = scoring_config
    
    def calculate_score(self, metrics: Dict[str, int], priority: int) -> float:
        """
        Calculate carrier score based on metrics
        
        Formula:
        score = w_asr * norm_asr + w_acd * norm_acd - w_fail * norm_fail + w_priority * norm_priority
        
        Args:
            metrics: Dictionary with keys: calls, answered, duration, errors, failed
            priority: Manual carrier priority (0-200)
        
        Returns:
            Score (0-100)
        """
        calls = metrics.get('calls', 0)
        answered = metrics.get('answered', 0)
        duration = metrics.get('duration', 0)
        failed = metrics.get('failed', 0)
        
        # Avoid division by zero
        if calls == 0:
            return 50.0  # Neutral score for new carriers
        
        # Calculate raw metrics
        asr = answered / calls if calls > 0 else 0.0
        acd = (duration / answered) if answered > 0 else 0.0
        fail_rate = failed / calls if calls > 0 else 0.0
        
        # Normalize metrics
        norm_asr = asr  # Already 0-1
        norm_acd = min(acd / self.config.acd_target_seconds, 1.0)  # Normalize to 0-1
        norm_fail = min(fail_rate, 1.0)  # Already 0-1
        norm_priority = priority / 100.0  # Normalize to 0-2 range
        
        # Calculate weighted score
        score = (
            self.config.weight_asr * norm_asr +
            self.config.weight_acd * norm_acd -
            self.config.weight_fail * norm_fail +
            self.config.weight_priority * norm_priority
        )
        
        # Normalize to 0-100 range
        max_possible = (
            self.config.weight_asr +
            self.config.weight_acd +
            self.config.weight_priority * 2  # Max priority is 200
        )
        score = max(0, min(100, (score / max_possible) * 100))
        
        logger.debug(
            f"Score calculation: ASR={asr:.2f}, ACD={acd:.1f}s, Fail={fail_rate:.2f}, "
            f"Priority={priority}, Score={score:.2f}"
        )
        
        return score
    
    def blend_scores(self, short_score: float, long_score: float) -> float:
        """Blend short and long window scores using alpha"""
        return (
            self.config.alpha_blend * short_score +
            (1 - self.config.alpha_blend) * long_score
        )
    
    def check_circuit_breaker(
        self,
        carrier_id: int,
        current_state: str,
        metrics: Dict[str, int],
        consecutive_failures: int,
        opened_at: datetime = None
    ) -> Tuple[str, int]:
        """
        Check and update circuit breaker state
        
        States:
        - closed: Normal operation
        - open: Carrier disabled due to high fail rate
        - half_open: Testing carrier recovery
        
        Returns:
            Tuple of (new_state, new_consecutive_failures)
        """
        calls = metrics.get('calls', 0)
        failed = metrics.get('failed', 0)
        
        # Get short window metrics for circuit breaker decision
        short_metrics = redis_client.get_metrics_window(
            carrier_id,
            self.config.cb_fail_window_minutes
        )
        short_calls = short_metrics.get('calls', 0)
        short_failed = short_metrics.get('failed', 0)
        
        fail_rate = short_failed / short_calls if short_calls > 0 else 0.0
        
        # State machine
        if current_state == 'closed':
            # Check if we should open circuit
            if fail_rate >= self.config.cb_fail_threshold and short_calls >= 10:
                logger.warning(
                    f"Opening circuit breaker for carrier {carrier_id}: "
                    f"fail_rate={fail_rate:.2f}, threshold={self.config.cb_fail_threshold}"
                )
                return 'open', consecutive_failures + 1
            else:
                # Reset consecutive failures if we're doing well
                if fail_rate < self.config.cb_fail_threshold / 2:
                    return 'closed', 0
                return 'closed', consecutive_failures
        
        elif current_state == 'open':
            # Check if cooldown period has passed
            if opened_at:
                cooldown_end = opened_at + timedelta(minutes=self.config.cb_cooldown_minutes)
                if datetime.utcnow() >= cooldown_end:
                    logger.info(f"Moving carrier {carrier_id} to half_open state")
                    return 'half_open', consecutive_failures
            return 'open', consecutive_failures
        
        elif current_state == 'half_open':
            # Check if enough successful calls to close circuit
            answered = short_metrics.get('answered', 0)
            if answered >= self.config.cb_half_open_test_calls and fail_rate < self.config.cb_fail_threshold:
                logger.info(f"Closing circuit breaker for carrier {carrier_id}")
                return 'closed', 0
            elif fail_rate >= self.config.cb_fail_threshold:
                logger.warning(f"Reopening circuit breaker for carrier {carrier_id}")
                return 'open', consecutive_failures + 1
            return 'half_open', consecutive_failures
        
        return current_state, consecutive_failures
    
    def score_all_carriers(self, db: Session):
        """Score all enabled carriers and update database"""
        try:
            # Get all enabled carriers
            carriers = db.query(Carrier).filter(Carrier.enabled == True).all()
            
            if not carriers:
                logger.warning("No enabled carriers found")
                return
            
            logger.info(f"Scoring {len(carriers)} carriers")
            
            for carrier in carriers:
                try:
                    self.score_carrier(db, carrier)
                except Exception as e:
                    logger.error(f"Error scoring carrier {carrier.id} ({carrier.name}): {e}")
            
            db.commit()
            logger.info("Carrier scoring completed")
            
        except Exception as e:
            logger.error(f"Error in score_all_carriers: {e}")
            db.rollback()
    
    def score_carrier(self, db: Session, carrier: Carrier):
        """Score a single carrier and update metrics"""
        carrier_id = carrier.id
        
        # Get metrics from Redis for different windows
        short_metrics = redis_client.get_metrics_window(
            carrier_id,
            self.config.window_short_minutes
        )
        medium_metrics = redis_client.get_metrics_window(
            carrier_id,
            self.config.window_medium_minutes
        )
        long_metrics = redis_client.get_metrics_window(
            carrier_id,
            self.config.window_long_minutes
        )
        
        # Calculate scores for different windows
        short_score = self.calculate_score(short_metrics, carrier.priority)
        medium_score = self.calculate_score(medium_metrics, carrier.priority)
        long_score = self.calculate_score(long_metrics, carrier.priority)
        
        # Blend short and long scores
        final_score = self.blend_scores(short_score, long_score)
        
        # Get or create carrier metrics record
        metric = db.query(CarrierMetric).filter(
            CarrierMetric.carrier_id == carrier_id
        ).first()
        
        if not metric:
            metric = CarrierMetric(
                carrier_id=carrier_id,
                window_start=datetime.utcnow()
            )
            db.add(metric)
        
        # Check circuit breaker
        new_state, new_failures = self.check_circuit_breaker(
            carrier_id,
            metric.circuit_breaker_state,
            medium_metrics,
            metric.consecutive_failures,
            metric.circuit_breaker_opened_at
        )
        
        # Update circuit breaker state
        if new_state != metric.circuit_breaker_state:
            metric.circuit_breaker_state = new_state
            if new_state == 'open':
                metric.circuit_breaker_opened_at = datetime.utcnow()
        metric.consecutive_failures = new_failures
        
        # Apply circuit breaker to score
        if metric.circuit_breaker_state == 'open':
            final_score = 0.0  # Disable carrier
        elif metric.circuit_breaker_state == 'half_open':
            final_score = final_score * 0.5  # Reduce priority
        
        # Update metrics
        calls = medium_metrics.get('calls', 0)
        answered = medium_metrics.get('answered', 0)
        failed = medium_metrics.get('failed', 0)
        duration = medium_metrics.get('duration', 0)
        
        metric.window_start = datetime.utcnow() - timedelta(minutes=self.config.window_medium_minutes)
        metric.window_duration_minutes = self.config.window_medium_minutes
        metric.calls_total = calls
        metric.calls_answered = answered
        metric.calls_failed = failed
        metric.asr = answered / calls if calls > 0 else 0.0
        metric.acd = duration / answered if answered > 0 else 0.0
        metric.fail_rate = failed / calls if calls > 0 else 0.0
        metric.score = final_score
        metric.score_short_window = short_score
        metric.score_long_window = long_score
        metric.last_call_at = datetime.utcnow() if calls > 0 else metric.last_call_at
        metric.updated_at = datetime.utcnow()
        
        # Update dispatcher flags
        self.update_dispatcher_flags(db, carrier, final_score)
        
        logger.info(
            f"Carrier {carrier.id} ({carrier.name}): "
            f"Score={final_score:.1f}, ASR={metric.asr:.2f}, ACD={metric.acd:.1f}s, "
            f"Calls={calls}, CB={metric.circuit_breaker_state}"
        )
    
    def update_dispatcher_flags(self, db: Session, carrier: Carrier, score: float):
        """Update dispatcher flags based on score"""
        # Convert score (0-100) to flags (0-100)
        flags = int(score)
        
        # Update dispatcher table
        dispatcher = db.query(Dispatcher).filter(
            Dispatcher.destination == carrier.sip_uri,
            Dispatcher.setid == 1
        ).first()
        
        if dispatcher:
            dispatcher.flags = flags
            logger.debug(f"Updated dispatcher flags for {carrier.name}: {flags}")
        else:
            logger.warning(f"No dispatcher entry found for carrier {carrier.name}")


# Global scorer instance
scorer = CarrierScorer()
