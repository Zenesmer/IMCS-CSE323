"""Application configuration loaded from environment variables or .env."""

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    app_name: str = "IMCS — Intelligent Multithreaded Communication System"
    app_version: str = "1.0.0"
    host: str = "127.0.0.1"
    port: int = 8000
    debug: bool = True

    database_url: str = f"sqlite:///{(BASE_DIR / 'backend' / 'imcs.db').as_posix()}"

    secret_key: str = "imcs-dev-secret-key-change-for-production-2026"
    algorithm: str = "HS256"
    token_expire_minutes: int = 720

    message_queue_capacity: int = 50
    worker_pool_size: int = 4
    max_message_length: int = 4000
    deadlock_max_wait_seconds: int = 30

    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ]

    model_config = SettingsConfigDict(
        env_prefix="IMCS_",
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
