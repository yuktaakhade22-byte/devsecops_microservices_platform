from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import bcrypt
import jwt
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared import storage  # noqa: E402
from shared.health import build_health_router  # noqa: E402
from shared.logging_setup import configure_logging  # noqa: E402
from shared.metrics import HTTP_LATENCY, HTTP_REQUESTS, metrics_response  # noqa: E402


class LoginBody(BaseModel):
    username: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=1, max_length=256)


def _load_private_key() -> str:
    path = os.environ["JWT_PRIVATE_KEY_PATH"]
    return Path(path).read_text(encoding="utf-8")


def _issue_token(user_id: str) -> str:
    now = int(time.time())
    expire_minutes = int(os.environ.get("JWT_EXPIRE_MINUTES", "15"))
    payload = {
        "sub": user_id,
        "iss": os.environ["JWT_ISSUER"],
        "aud": os.environ["JWT_AUDIENCE"],
        "iat": now,
        "exp": now + expire_minutes * 60,
    }
    return jwt.encode(payload, _load_private_key(), algorithm="RS256")


def create_app() -> FastAPI:
    log_level = os.environ.get("LOG_LEVEL", "INFO")
    configure_logging(log_level)
    storage.init_db()

    app = FastAPI(
        title="auth-service",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.include_router(build_health_router(storage.ping))

    @app.middleware("http")
    async def record_metrics(request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        path = request.url.path
        HTTP_REQUESTS.labels(request.method, path, str(response.status_code)).inc()
        HTTP_LATENCY.labels(request.method, path).observe(time.perf_counter() - start)
        return response

    @app.get("/metrics")
    def metrics() -> Response:
        body, content_type = metrics_response()
        return Response(content=body, media_type=content_type)

    @app.post("/auth/login")
    def login(body: LoginBody) -> JSONResponse:
        expected_user = os.environ["AUTH_DEMO_USERNAME"]
        expected_user_id = os.environ["AUTH_DEMO_USER_ID"]
        password_hash = os.environ["AUTH_DEMO_PASSWORD_HASH"].encode("utf-8")

        if body.username != expected_user:
            raise HTTPException(status_code=401, detail="Invalid credentials")
        if not bcrypt.checkpw(body.password.encode("utf-8"), password_hash):
            raise HTTPException(status_code=401, detail="Invalid credentials")

        token = _issue_token(expected_user_id)
        return JSONResponse({"access_token": token, "token_type": "bearer"})

    return app


app = create_app()