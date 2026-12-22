"""Settings loaded from environment variables or the service's .env file."""

from functools import lru_cache
from pathlib import Path

from pydantic import ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

SERVICE_DIR = Path(__file__).resolve().parents[2]
_PLACEHOLDER_FRAGMENTS = ("replace-with", "changeme", "change-me", "your-secret")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(SERVICE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    database_url: str
    jwt_secret_key: str
    rabbitmq_url: str
    task_queue: str = "securetask.tasks"
    jwt_algorithm: str = "HS256"
    jwt_issuer: str = "auth-service"
    jwt_audience: str = "devsecops-platform"

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        allowed_prefixes = ("postgresql+psycopg://", "sqlite+pysqlite://")
        if not value.startswith(allowed_prefixes):
            raise ValueError("DATABASE_URL must use PostgreSQL or SQLite")
        return value

    @field_validator("jwt_secret_key")
    @classmethod
    def validate_jwt_secret_key(cls, value: str) -> str:
        if len(value) < 32 or value != value.strip():
            raise ValueError("JWT_SECRET_KEY must be at least 32 characters without surrounding whitespace")
        if any(fragment in value.lower() for fragment in _PLACEHOLDER_FRAGMENTS):
            raise ValueError("Set JWT_SECRET_KEY to the Auth Service signing key")
        return value

    @field_validator("jwt_algorithm")
    @classmethod
    def validate_jwt_algorithm(cls, value: str) -> str:
        if value != "HS256":
            raise ValueError("JWT_ALGORITHM must be HS256")
        return value


@lru_cache
def get_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as exc:
        errors = [f"{'.'.join(str(part) for part in error['loc'])}: {error['msg']}" for error in exc.errors()]
        raise RuntimeError("Invalid configuration: " + "; ".join(errors)) from None
