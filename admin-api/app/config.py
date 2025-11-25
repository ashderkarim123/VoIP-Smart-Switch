"""Admin API Configuration"""
import os
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Admin API settings"""
    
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
    
    # JWT settings
    jwt_secret: str = "change-me-in-production-use-vault"
    jwt_algorithm: str = "HS256"
    jwt_expiration_hours: int = 24
    
    # CORS settings
    cors_origins: list = ["http://localhost:3000", "http://localhost:8000"]
    
    # Logging
    log_level: str = "INFO"
    
    @property
    def mysql_url(self) -> str:
        return f"mysql://{self.mysql_user}:{self.mysql_password}@{self.mysql_host}:{self.mysql_port}/{self.mysql_database}"
    
    class Config:
        env_file = ".env"
        case_sensitive = False


settings = Settings()
