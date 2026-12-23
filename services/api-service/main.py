from __future__ import annotations

import os
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from shared.bootstrap import install_repo_root

install_repo_root(__file__)

from shared import messaging, storage  # noqa: E402
from shared.health import build_health_router  # noqa: E402
from shared.jwt_util import decode_rs256_token  # noqa: E402
from shared.logging_setup import configure_logging  # noqa: E402
from shared.messaging import PublishError  # noqa: E402
from shared.metrics import wire_prometheus  # noqa: E402

security = HTTPBearer(auto_error=False)


class CreateJobBody(BaseModel):
    text: str = Field(min_length=1, max_length=10_000)


def get_current_user_id(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security)],
) -> str:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Missing bearer token")
    payload = decode_rs256_token(credentials.credentials)
    sub = payload.get("sub")
    if not sub or not isinstance(sub, str):
        raise HTTPException(status_code=401, detail="Invalid token")
    return sub


def create_app() -> FastAPI:
    configure_logging(os.environ.get("LOG_LEVEL", "INFO"))
    storage.init_db()
    messaging.init_broker()

    app = FastAPI(
        title="api-service",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.include_router(build_health_router(storage.ping, messaging.ping))
    wire_prometheus(app)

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
        if job is None or job.owner_id != user_id:
            raise HTTPException(status_code=404, detail="Job not found")
        return JSONResponse(job.to_public_dict())

    return app


app = create_app()