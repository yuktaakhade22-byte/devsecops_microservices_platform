"""Liveness and readiness probes."""

import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.db.session import check_database

logger = logging.getLogger(__name__)
router = APIRouter()


class HealthResponse(BaseModel):
    status: str


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Liveness: the process can serve requests. This does not check PostgreSQL."""
    return HealthResponse(status="ok")


@router.get("/ready")
def ready() -> JSONResponse:
    """Readiness: the service can reach its database."""
    try:
        check_database()
    except Exception:
        logger.exception("readiness_check_failed")
        return JSONResponse(status_code=503, content={"status": "not_ready", "database": "down"})
    return JSONResponse(status_code=200, content={"status": "ready", "database": "up"})
