"""Password hashing and JWT creation.

The token contract below is what the API service will verify later:

- algorithm: HS256 only
- issuer: auth-service
- audience: devsecops-platform
- type: access
- sub: user id
"""

from datetime import datetime, timedelta, timezone
from functools import lru_cache

import bcrypt
import jwt

from app.core.config import get_settings


class TokenError(Exception):
    """Raised when a token is missing, expired, or not an access token."""


def hash_password(password: str) -> str:
    """Hash a password with bcrypt. The cost factor is fixed at 12."""
    digest = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12))
    return digest.decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Return True when the password matches. Malformed hashes return False."""
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


@lru_cache
def dummy_password_hash() -> str:
    """Hash used when the account does not exist, so login cost stays comparable."""
    return hash_password("dummy-password-not-a-credential")


def create_access_token(subject: str, expires_delta: timedelta | None = None) -> str:
    """Sign a short-lived access token. `subject` is the user id."""
    settings = get_settings()
    issued_at = datetime.now(timezone.utc)
    lifetime = expires_delta if expires_delta is not None else timedelta(
        minutes=settings.access_token_expire_minutes
    )
    payload = {
        "sub": subject,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "type": "access",
        "iat": issued_at,
        "exp": issued_at + lifetime,
    }
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    if isinstance(token, bytes):
        return token.decode("utf-8")
    return token


def decode_access_token(token: str) -> str:
    """Return the subject when the token is a valid access token for this service."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            audience=settings.jwt_audience,
            issuer=settings.jwt_issuer,
            options={"require": ["exp", "iat", "sub", "iss", "aud"]},
        )
    except jwt.PyJWTError as exc:
        raise TokenError("Invalid token") from exc

    if payload.get("type") != "access":
        raise TokenError("Invalid token")

    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject:
        raise TokenError("Invalid token")
    return subject
