from __future__ import annotations

from pydantic import BaseSettings, Field


class Settings(BaseSettings):
    mysql_host: str = Field(default="mysql")
    mysql_port: int = Field(default=3306)
    mysql_user: str = Field(default="icrs_app")
    mysql_password: str = Field(default="icrs_app_pw")
    mysql_db: str = Field(default="icrs")
    jwt_secret: str = Field(default="admin-super-secret")
    jwt_algorithm: str = Field(default="HS256")
    access_token_exp_minutes: int = Field(default=60)

    class Config:
        env_prefix = "ADMIN_API_"


def get_settings() -> Settings:
    return Settings()
