"""Cryptographic helpers and startup configuration checks."""

import base64
import json
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from pydantic import ValidationError

from app.core.config import Settings, validate_jwt_secret
from app.core.security import TokenError, create_access_token, decode_access_token, hash_password, verify_password

PASSWORD = "Correct-Horse-Battery-1"


def test_password_hash_is_not_reversible_plaintext():
    hashed = hash_password(PASSWORD)
    assert hashed != PASSWORD
    assert hashed.startswith("$2")
    assert verify_password(PASSWORD, hashed)
    assert not verify_password("Other-Password-1", hashed)
    assert not verify_password(PASSWORD, "not-a-bcrypt-hash")


def test_access_token_round_trip():
    subject = str(uuid.uuid4())
    token = create_access_token(subject)
    assert decode_access_token(token) == subject


def test_expired_and_tampered_tokens_are_rejected():
    subject = str(uuid.uuid4())
    expired = create_access_token(subject, expires_delta=timedelta(seconds=-30))
    with pytest.raises(TokenError):
        decode_access_token(expired)

    token = create_access_token(subject)
    tampered = token[:-1] + ("a" if token[-1] != "a" else "b")
    with pytest.raises(TokenError):
        decode_access_token(tampered)


def test_non_access_token_type_is_rejected():
    settings_subject = str(uuid.uuid4())
    issued_at = datetime.now(timezone.utc)
    token = jwt.encode(
        {
            "sub": settings_subject,
            "iss": "auth-service",
            "aud": "devsecops-platform",
            "type": "refresh",
            "iat": issued_at,
            "exp": issued_at + timedelta(minutes=5),
        },
        "unit-test-signing-key-not-for-production",
        algorithm="HS256",
    )
    with pytest.raises(TokenError):
        decode_access_token(token)


def test_unsigned_token_is_rejected():
    issued_at = int(datetime.now(timezone.utc).timestamp())
    payload = {
        "sub": str(uuid.uuid4()),
        "iss": "auth-service",
        "aud": "devsecops-platform",
        "type": "access",
        "iat": issued_at,
        "exp": issued_at + 300,
    }
    token = f"{_b64({'alg': 'none', 'typ': 'JWT'})}.{_b64(payload)}."
    with pytest.raises(TokenError):
        decode_access_token(token)


def test_placeholder_and_short_secrets_are_rejected():
    with pytest.raises(ValueError):
        validate_jwt_secret("replace-with-a-random-32-plus-character-secret")
    with pytest.raises(ValueError):
        validate_jwt_secret("short-secret")
    with pytest.raises(ValueError):
        validate_jwt_secret("  unit-test-signing-key-not-for-production  ")


def test_production_cannot_use_sqlite_or_placeholder_database_url():
    with pytest.raises(ValidationError):
        Settings(
            environment="production",
            database_url="sqlite+pysqlite:///:memory:",
            jwt_secret_key="unit-test-signing-key-not-for-production",
        )
    with pytest.raises(ValidationError):
        Settings(
            environment="development",
            database_url="postgresql+psycopg://auth_user:CHANGE_ME@localhost:5432/auth_db",
            jwt_secret_key="unit-test-signing-key-not-for-production",
        )


def _b64(data: dict) -> str:
    raw = json.dumps(data, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()
