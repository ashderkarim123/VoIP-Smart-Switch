from __future__ import annotations

import json
import logging
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict

import yaml
from pydantic import BaseModel, BaseSettings, Field


log = logging.getLogger(__name__)


class WeightConfig(BaseModel):
    w_asr: float = 50.0
    w_acd: float = 30.0
    w_fail: float = 40.0
    w_priority: float = 10.0
    short_minutes: int = 5
    long_minutes: int = 60
    smoothing_alpha: float = 0.7
    long_window_weight: float = 0.3


class Settings(BaseSettings):
    mysql_host: str = Field(default="mysql")
    mysql_port: int = Field(default=3306)
    mysql_db: str = Field(default="icrs")
    mysql_user: str = Field(default="icrs_app")
    mysql_password: str = Field(default="icrs_app_pw")
    redis_url: str = Field(default="redis://redis:6379/0")
    rabbitmq_url: str = Field(default="amqp://guest:guest@rabbitmq:5672/%2f")
    rabbitmq_queue: str = Field(default="icrs.call-events")
    scheduler_interval_seconds: int = Field(default=15)
    redis_ttl_minutes: int = Field(default=2880)
    config_file: str = Field(default="/app/config.yaml")
    kamailio_event_token: str = Field(default="kamailio-secret")
    admin_api_key: str = Field(default="local-admin")
    log_level: str = Field(default="INFO")

    class Config:
        env_prefix = "ICRS_"
        case_sensitive = False


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()  # type: ignore[arg-type]
    logging.getLogger().setLevel(getattr(logging, settings.log_level.upper(), logging.INFO))
    return settings


@lru_cache(maxsize=1)
def get_weight_config() -> WeightConfig:
    settings = get_settings()
    cfg_path = Path(settings.config_file)
    if not cfg_path.exists():
        log.warning("Config file %s not found, falling back to defaults", cfg_path)
        return WeightConfig()
    data: Dict[str, Any] = yaml.safe_load(cfg_path.read_text()) or {}
    weights = data.get("weights", {})
    windows = data.get("windows", {})
    scoring = data.get("scoring", {})
    payload = {
        "w_asr": weights.get("w_asr", 50),
        "w_acd": weights.get("w_acd", 30),
        "w_fail": weights.get("w_fail", 40),
        "w_priority": weights.get("w_priority", 10),
        "short_minutes": windows.get("short_minutes", 5),
        "long_minutes": windows.get("long_minutes", 60),
        "smoothing_alpha": windows.get("smoothing_alpha", 0.7),
        "long_window_weight": scoring.get("long_window_weight", 0.3),
    }
    return WeightConfig(**payload)


def settings_json() -> str:
    settings = get_settings()
    weights = get_weight_config()
    return json.dumps({"settings": settings.model_dump(), "weights": weights.model_dump()}, indent=2)
