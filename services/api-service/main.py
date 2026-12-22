from __future__ import annotations

import os
import sys
import time
from pathlib import Path
from typing import Annotated

import jwt
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared import messaging, storage  # noqa: E402
from shared.health import build_health_router  # noqa: E402
from shared.messaging import PublishError  # noqa: E402
from shared.logging_setup import configure_logging  # noqa: E402
from shared.metrics import HTTP_LATENCY, HTTP_REQUESTS, metrics_response  # noqa: E402

security = HTTPBearer(auto_error=False)


class CreateJobBody(BaseModel):
    text: str = Field(min_length=1, max_length=10_000)


def _load_public_key() -> str:
    path = os.environ["JWT_PUBLIC_KEY_PATH"]
    return Path(path).read_text(encoding="utf-8")


def _decode_token(token: str) -> dict:
    try:
        return jwt.decode(
            token,
            _load_public_key(),
            algorithms=["RS256"],
            issuer=os.environ["JWT_ISSUER"],
            audience=os.environ["JWT_AUDIENCE"],
        )
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(status_code=401, detail="Token expired") from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(status_code=401, detail="Invalid token") from exc


def get_current_user_id(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security)],
) -> str:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Missing bearer token")
    payload = _decode_token(credentials.credentials)
    sub = payload.get("sub")
    if not sub or not isinstance(sub, str):
        raise HTTPException(status_code=401, detail="Invalid token")
    return sub


def create_app() -> FastAPI:
    log_level = os.environ.get("LOG_LEVEL", "INFO")
    configure_logging(log_level)
    storage.init_db()
    messaging.init_broker()

    app = FastAPI(
        title="api-service",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.include_router(build_health_router(storage.ping, messaging.ping))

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

    @app.post("/api/jobs", status_code=202)
    def create_job(
        body: CreateJobBody,
        user_id: Annotated[str, Depends(get_current_user_id)],
    ) -> JSONResponse:
        job = storage.create_job(user_id, body.text)
        try:
            messaging.publish_job(job.id)
        except PublishError as exc:
            storage.mark_job_failed(job.id, "failed to enqueue job")
            raise HTTPException(status_code=503, detail="Job queue unavailable") from exc
        return JSONResponse(
            {"id": job.id, "status": job.status},
            status_code=202,
        )

    @app.get("/api/jobs/{job_id}")
    def get_job(
        job_id: str,
        user_id: Annotated[str, Depends(get_current_user_id)],
    ) -> JSONResponse:
        job = storage.get_job(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Job not found")
        if job.owner_id != user_id:
            raise HTTPException(status_code=404, detail="Job not found")
        return JSONResponse(job.to_public_dict())

    return app


app = create_app()