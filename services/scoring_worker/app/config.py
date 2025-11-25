import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict

import yaml
from pydantic import BaseModel, Field


class WindowConfig(BaseModel):
    short_minutes: int = 5
    long_minutes: int = 60
    alpha: float = 0.7


class WeightConfig(BaseModel):
    w_asr: float = 50
    w_acd: float = 30
    w_fail: float = 40
    w_priority: float = 10


class CircuitBreakerConfig(BaseModel):
    fail_rate_threshold: float = 0.35
    min_attempts: int = 20
    cooldown_minutes: int = 5


class RedisConfig(BaseModel):
    url: str
    bucket_ttl_seconds: int = 259200


class RabbitConfig(BaseModel):
    url: str
    queue: str = "call-events"
    prefetch: int = 10


class MysqlConfig(BaseModel):
    dsn: str


class APIConfig(BaseModel):
    host: str = "0.0.0.0"
    port: int = 8080
    auth_token: str = "changeme"


class Settings(BaseModel):
    redis: RedisConfig
    mysql: MysqlConfig
    rabbitmq: RabbitConfig
    windows: WindowConfig = Field(default_factory=WindowConfig)
    weights: WeightConfig = Field(default_factory=WeightConfig)
    circuit_breaker: CircuitBreakerConfig = Field(default_factory=CircuitBreakerConfig)
    api: APIConfig = Field(default_factory=APIConfig)
    overrides: Dict[str, Any] = Field(default_factory=dict)


def _load_yaml(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        raw = fh.read()
    return yaml.safe_load(raw)


def _substitute_env(value: Any) -> Any:
    if isinstance(value, str) and value.startswith("${") and value.endswith("}"):
        inner = value[2:-1]
        key, _, default = inner.partition(":-")
        return os.getenv(key, default or "")
    if isinstance(value, dict):
        return {k: _substitute_env(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_substitute_env(v) for v in value]
    return value


@lru_cache
def load_settings(config_path: str | None = None) -> Settings:
    path = Path(config_path or os.getenv("SCORING_CONFIG", "/config/scoring-config.yaml"))
    data = _load_yaml(path)
    data = _substitute_env(data)
    return Settings(**data)
