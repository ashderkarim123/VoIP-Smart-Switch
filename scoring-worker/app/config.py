"""Configuration management for scoring worker"""
import os
from typing import Optional
from pydantic_settings import BaseSettings
import yaml


class Settings(BaseSettings):
    """Application settings"""
    
    # MySQL settings
    mysql_host: str = "mysql"
    mysql_port: int = 3306
    mysql_database: str = "routing"
    mysql_user: str = "routing"
    mysql_password: str = "routingpass123"
    
    # Redis settings
    redis_host: str = "redis"
    redis_port: int = 6379
    redis_db: int = 0
    redis_password: Optional[str] = None
    
    # RabbitMQ settings
    rabbitmq_host: str = "rabbitmq"
    rabbitmq_port: int = 5672
    rabbitmq_user: str = "routing"
    rabbitmq_pass: str = "routingpass123"
    rabbitmq_vhost: str = "/"
    rabbitmq_exchange: str = "call_events"
    rabbitmq_queue: str = "scoring_worker"
    rabbitmq_routing_keys: list = ["call.answered", "call.failed"]
    
    # Worker settings
    config_file: str = "/config/scoring.yaml"
    log_level: str = "INFO"
    worker_id: str = "scoring-worker-1"
    
    # Processing settings
    scoring_interval_seconds: int = 30
    metrics_retention_hours: int = 168  # 7 days
    
    # Health check
    health_check_port: int = 8001
    
    @property
    def mysql_url(self) -> str:
        return f"mysql://{self.mysql_user}:{self.mysql_password}@{self.mysql_host}:{self.mysql_port}/{self.mysql_database}"
    
    @property
    def rabbitmq_url(self) -> str:
        return f"amqp://{self.rabbitmq_user}:{self.rabbitmq_pass}@{self.rabbitmq_host}:{self.rabbitmq_port}/{self.rabbitmq_vhost}"
    
    class Config:
        env_file = ".env"
        case_sensitive = False


class ScoringConfig:
    """Scoring algorithm configuration"""
    
    def __init__(self, config_file: str):
        self.config_file = config_file
        self.load_config()
    
    def load_config(self):
        """Load scoring configuration from YAML"""
        try:
            with open(self.config_file, 'r') as f:
                config = yaml.safe_load(f)
            
            # Weights
            weights = config.get('scoring', {}).get('weights', {})
            self.weight_asr = float(weights.get('asr', 50))
            self.weight_acd = float(weights.get('acd', 30))
            self.weight_fail = float(weights.get('fail', 40))
            self.weight_priority = float(weights.get('priority', 10))
            
            # Windows
            windows = config.get('scoring', {}).get('windows', {})
            self.window_short_minutes = int(windows.get('short_minutes', 5))
            self.window_medium_minutes = int(windows.get('medium_minutes', 60))
            self.window_long_minutes = int(windows.get('long_minutes', 360))
            
            # Blending
            self.alpha_blend = float(config.get('scoring', {}).get('alpha_blend', 0.7))
            
            # Circuit breaker
            cb = config.get('circuit_breaker', {})
            self.cb_fail_threshold = float(cb.get('fail_threshold', 0.30))
            self.cb_fail_window_minutes = int(cb.get('fail_window_minutes', 5))
            self.cb_cooldown_minutes = int(cb.get('cooldown_minutes', 15))
            self.cb_half_open_test_calls = int(cb.get('half_open_test_calls', 5))
            
            # Failover
            failover = config.get('failover', {})
            self.max_retries = int(failover.get('max_retries', 2))
            
            # Normalization
            norm = config.get('scoring', {}).get('normalization', {})
            self.acd_target_seconds = float(norm.get('acd_target_seconds', 120))
            
        except FileNotFoundError:
            # Use defaults if config file not found
            self._set_defaults()
        except Exception as e:
            print(f"Error loading config: {e}. Using defaults.")
            self._set_defaults()
    
    def _set_defaults(self):
        """Set default configuration"""
        self.weight_asr = 50
        self.weight_acd = 30
        self.weight_fail = 40
        self.weight_priority = 10
        self.window_short_minutes = 5
        self.window_medium_minutes = 60
        self.window_long_minutes = 360
        self.alpha_blend = 0.7
        self.cb_fail_threshold = 0.30
        self.cb_fail_window_minutes = 5
        self.cb_cooldown_minutes = 15
        self.cb_half_open_test_calls = 5
        self.max_retries = 2
        self.acd_target_seconds = 120
    
    def reload(self):
        """Reload configuration from file"""
        self.load_config()


# Global settings instance
settings = Settings()
scoring_config = ScoringConfig(settings.config_file)
