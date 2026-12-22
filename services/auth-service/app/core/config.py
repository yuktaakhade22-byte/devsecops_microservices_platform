"""Runtime configuration loaded from the environment.

Secrets have no defaults. A missing or placeholder value stops the process
during startup instead of falling back to a known password or signing key.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, ValidationError, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]

_PLACEHOLDER_FRAGMENTS = (
    "replace-with",
    "changeme",
    "change-me",
    "your-secret",
)


def validate_jwt_secret(value: str) -> str:
    """Reject short, padded, or copy-pasted placeholder signing keys."""
    if value != value.strip() or not value.strip():
        raise ValueError("JWT_SECRET_KEY must not have leading or trailing whitespace")
    if len(value) < 32:
        raise ValueError("JWT_SECRET_KEY must be at least 32 characters")
    lowered = value.lower()
    if any(fragment in lowered for fragment in _PLACEHOLDER_FRAGMENTS):
        raise ValueError("JWT_SECRET_KEY must be a unique random value, not a placeholder")
    return value


class Settings(BaseSettings):
    """Process settings. Environment variables override the optional `.env` file."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    environment: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"
    app_name: str = "auth-service"
    database_url: str
    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=15, ge=1, le=1440)
    jwt_issuer: str = "auth-service"
    jwt_audience: str = "devsecops-platform"

    @field_validator("log_level")
    @classmethod
    def normalize_log_level(cls, value: str) -> str:
        upper = value.upper()
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        if upper not in allowed:
            raise ValueError("LOG_LEVEL must be DEBUG, INFO, WARNING, ERROR, or CRITICAL")
        return upper

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        allowed_prefixes = ("postgresql+psycopg://", "sqlite+pysqlite://")
        if not value.startswith(allowed_prefixes):
            raise ValueError("DATABASE_URL must start with postgresql+psycopg:// or sqlite+pysqlite://")
        return value

    @field_validator("jwt_secret_key")
    @classmethod
    def validate_secret(cls, value: str) -> str:
        return validate_jwt_secret(value)

    @field_validator("jwt_algorithm")
    @classmethod
    def validate_algorithm(cls, value: str) -> str:
        if value != "HS256":
            raise ValueError("JWT_ALGORITHM must be HS256")
        return value

    @model_validator(mode="after")
    def validate_runtime(self) -> Self:
        if self.environment == "production" and self.database_url.startswith("sqlite"):
            raise ValueError("SQLite is not allowed when ENVIRONMENT=production")
        if self.environment != "test" and "CHANGE_ME" in self.database_url:
            raise ValueError("DATABASE_URL still contains the CHANGE_ME placeholder")
        return self


def _format_validation_error(exc: ValidationError) -> str:
    parts = [f"{'.'.join(str(item) for item in error['loc'])}: {error['msg']}" for error in exc.errors()]
    return "Invalid configuration: " + "; ".join(parts)


@lru_cache
def get_settings() -> Settings:
    """Load and cache settings. Validation failures omit the submitted secret values."""
    try:
        return Settings()
    except ValidationError as exc:
        raise RuntimeError(_format_validation_error(exc)) from None
