"""Worker settings loaded from environment variables or .env."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

SERVICE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(SERVICE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    database_url: str
    rabbitmq_url: str
    task_queue: str = "securetask.tasks"
    prefetch_count: int = Field(default=1, ge=1)

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        allowed_prefixes = ("postgresql+psycopg://", "sqlite+pysqlite://")
        if not value.startswith(allowed_prefixes):
            raise ValueError("DATABASE_URL must use PostgreSQL or SQLite")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
