"""Validation for access tokens created by the Auth Service."""

import uuid

import jwt
from fastapi import HTTPException, status

from app.core.config import get_settings


def decode_access_token(token: str) -> uuid.UUID:
    """Return the user ID from a valid Auth Service access token."""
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
        if payload.get("type") != "access":
            raise ValueError("Not an access token")
        subject = payload.get("sub")
        if not isinstance(subject, str) or not subject:
            raise ValueError("Invalid token subject")
        return uuid.UUID(subject)
    except (jwt.PyJWTError, ValueError, TypeError, KeyError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None
