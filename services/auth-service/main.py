from __future__ import annotations

import os

import bcrypt
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from shared.bootstrap import install_repo_root

install_repo_root(__file__)

from shared import storage  # noqa: E402
from shared.health import build_health_router  # noqa: E402
from shared.jwt_util import issue_rs256_token  # noqa: E402
from shared.logging_setup import configure_logging  # noqa: E402
from shared.metrics import wire_prometheus  # noqa: E402


class LoginBody(BaseModel):
    username: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=1, max_length=256)


def create_app() -> FastAPI:
    configure_logging(os.environ.get("LOG_LEVEL", "INFO"))
    storage.init_db()

    app = FastAPI(
        title="auth-service",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.include_router(build_health_router(storage.ping))
    wire_prometheus(app)

    @app.post("/auth/login")
    def login(body: LoginBody) -> JSONResponse:
        expected_user = os.environ["AUTH_DEMO_USERNAME"]
        expected_user_id = os.environ["AUTH_DEMO_USER_ID"]
        password_hash = os.environ["AUTH_DEMO_PASSWORD_HASH"].encode("utf-8")

        if body.username != expected_user:
            raise HTTPException(status_code=401, detail="Invalid credentials")
        if not bcrypt.checkpw(body.password.encode("utf-8"), password_hash):
            raise HTTPException(status_code=401, detail="Invalid credentials")

        token = issue_rs256_token(expected_user_id)
        return JSONResponse({"access_token": token, "token_type": "bearer"})

    return app


app = create_app()