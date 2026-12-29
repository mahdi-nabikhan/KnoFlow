from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "KnoFlow API"
    ENVIRONMENT: Literal["development", "staging", "productions"] = "development"
    DEBUG: bool = True
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    LOG_FORMAT: Literal["json", "console"] = "json"

    DATABASE_URL: str = (
        "postgresql+asyncpg://knoflow:knoflow_dev_password@127.0.0.1:25432/knoflow_db"
    )
    MIGRATION_DATABASE_URL: str = (
        "postgresql+asyncpg://knoflow:knoflow_dev_password@127.0.0.1:25432/knoflow_db"
    )
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_ECHO: bool = False

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", case_sensitive=True, extra="ignore"
    )

    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    STORAGE_LOCAL_DIR: str = "storage"
    MAX_UPLOAD_SIZE_MB: int = 20


@lru_cache
def get_setting() -> Settings:
    return Settings()


settings = get_setting()
