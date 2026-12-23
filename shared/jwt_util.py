"""JWT key loading and validation (RS256)."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import jwt
from fastapi import HTTPException


@lru_cache(maxsize=4)
def _read_pem(env_var: str) -> str:
    return Path(os.environ[env_var]).read_text(encoding="utf-8")


def issue_rs256_token(user_id: str, *, private_key_env: str = "JWT_PRIVATE_KEY_PATH") -> str:
    import time

    now = int(time.time())
    expire_minutes = int(os.environ.get("JWT_EXPIRE_MINUTES", "15"))
    payload = {
        "sub": user_id,
        "iss": os.environ["JWT_ISSUER"],
        "aud": os.environ["JWT_AUDIENCE"],
        "iat": now,
        "exp": now + expire_minutes * 60,
    }
    return jwt.encode(payload, _read_pem(private_key_env), algorithm="RS256")


def decode_rs256_token(token: str, *, public_key_env: str = "JWT_PUBLIC_KEY_PATH") -> dict:
    try:
        return jwt.decode(
            token,
            _read_pem(public_key_env),
            algorithms=["RS256"],
            issuer=os.environ["JWT_ISSUER"],
            audience=os.environ["JWT_AUDIENCE"],
        )
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(status_code=401, detail="Token expired") from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(status_code=401, detail="Invalid token") from exc