"""Configuration management for scoring worker"""

import os
import yaml
from typing import Dict, List, Optional
from pydantic import BaseSettings, Field, validator
from pathlib import Path


class Settings(BaseSettings):
    """Application settings with environment variable support"""
    
    # Environment
    environment: str = Field(default="development", env="ENVIRONMENT")
    
    # MySQL Configuration
    mysql_host: str = Field(default="localhost", env="MYSQL_HOST")
    mysql_port: int = Field(default=3306, env="MYSQL_PORT")
    mysql_user: str = Field(default="routing_user", env="MYSQL_USER")
    mysql_password: str = Field(env="MYSQL_PASSWORD")
    mysql_database: str = Field(default="routing_switch", env="MYSQL_DATABASE")
    mysql_pool_size: int = Field(default=10, env="MYSQL_POOL_SIZE")
    
    # Redis Configuration
    redis_host: str = Field(default="localhost", env="REDIS_HOST")
    redis_port: int = Field(default=6379, env="REDIS_PORT")
    redis_password: Optional[str] = Field(default=None, env="REDIS_PASSWORD")
    redis_db: int = Field(default=0, env="REDIS_DB")
    redis_pool_size: int = Field(default=10, env="REDIS_POOL_SIZE")
    
    # RabbitMQ Configuration
    rabbitmq_host: str = Field(default="localhost", env="RABBITMQ_HOST")
    rabbitmq_port: int = Field(default=5672, env="RABBITMQ_PORT")
    rabbitmq_user: str = Field(default="admin", env="RABBITMQ_USER")
    rabbitmq_pass: str = Field(default="admin123", env="RABBITMQ_PASS")
    rabbitmq_vhost: str = Field(default="/", env="RABBITMQ_VHOST")
    rabbitmq_exchange: str = Field(default="call_events", env="RABBITMQ_EXCHANGE")
    rabbitmq_queue: str = Field(default="scoring_queue", env="RABBITMQ_QUEUE")
    rabbitmq_routing_key: str = Field(default="call.*", env="RABBITMQ_ROUTING_KEY")
    
    # Scoring Configuration
    scoring_interval: int = Field(default=30, env="SCORING_INTERVAL")  # seconds
    scoring_windows: List[str] = Field(default=["1min", "5min", "15min", "60min"])
    
    # Scoring Weights (loaded from config file)
    scoring_weights: Dict[str, float] = Field(default={
        "asr": 50.0,
        "acd": 30.0,
        "fail": 40.0,
        "priority": 10.0
    })
    
    # Advanced Scoring Options
    enable_ema_smoothing: bool = Field(default=True, env="ENABLE_EMA_SMOOTHING")
    ema_alpha: float = Field(default=0.3, env="EMA_ALPHA")
    
    # Circuit Breaker Configuration
    circuit_breaker_enabled: bool = Field(default=True, env="CIRCUIT_BREAKER_ENABLED")
    circuit_breaker_failure_threshold: int = Field(default=5, env="CB_FAILURE_THRESHOLD")
    circuit_breaker_recovery_timeout: int = Field(default=60, env="CB_RECOVERY_TIMEOUT")
    circuit_breaker_expected_exception: Optional[str] = Field(default=None)
    
    # Logging
    log_level: str = Field(default="INFO", env="LOG_LEVEL")
    log_format: str = Field(default="json", env="LOG_FORMAT")
    
    # Metrics & Monitoring
    enable_metrics: bool = Field(default=True, env="ENABLE_METRICS")
    metrics_port: int = Field(default=8001, env="METRICS_PORT")
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False
        
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.load_config_file()
        
    def load_config_file(self):
        """Load additional configuration from YAML file"""
        config_path = Path("/app/config.yaml")
        if config_path.exists():
            with open(config_path, 'r') as f:
                config = yaml.safe_load(f)
                
                # Update scoring weights if present
                if 'scoring' in config and 'weights' in config['scoring']:
                    self.scoring_weights.update(config['scoring']['weights'])
                    
                # Update windows if present
                if 'scoring' in config and 'windows' in config['scoring']:
                    self.scoring_windows = config['scoring']['windows']
                    
                # Update circuit breaker settings if present
                if 'circuit_breaker' in config:
                    cb_config = config['circuit_breaker']
                    self.circuit_breaker_enabled = cb_config.get('enabled', self.circuit_breaker_enabled)
                    self.circuit_breaker_failure_threshold = cb_config.get('failure_threshold', self.circuit_breaker_failure_threshold)
                    self.circuit_breaker_recovery_timeout = cb_config.get('recovery_timeout', self.circuit_breaker_recovery_timeout)
    
    @validator('scoring_windows')
    def validate_windows(cls, v):
        """Validate scoring windows"""
        valid_windows = ['1min', '5min', '15min', '30min', '60min', '6hour', '24hour']
        for window in v:
            if window not in valid_windows:
                raise ValueError(f"Invalid window: {window}. Must be one of {valid_windows}")
        return v
    
    @validator('ema_alpha')
    def validate_ema_alpha(cls, v):
        """Validate EMA alpha is between 0 and 1"""
        if not 0 <= v <= 1:
            raise ValueError("EMA alpha must be between 0 and 1")
        return v
    
    @property
    def mysql_url(self) -> str:
        """Get MySQL connection URL"""
        return f"mysql+aiomysql://{self.mysql_user}:{self.mysql_password}@{self.mysql_host}:{self.mysql_port}/{self.mysql_database}"
    
    @property
    def redis_url(self) -> str:
        """Get Redis connection URL"""
        if self.redis_password:
            return f"redis://:{self.redis_password}@{self.redis_host}:{self.redis_port}/{self.redis_db}"
        return f"redis://{self.redis_host}:{self.redis_port}/{self.redis_db}"
    
    @property
    def rabbitmq_url(self) -> str:
        """Get RabbitMQ connection URL"""
        return f"amqp://{self.rabbitmq_user}:{self.rabbitmq_pass}@{self.rabbitmq_host}:{self.rabbitmq_port}{self.rabbitmq_vhost}"