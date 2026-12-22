"""Prometheus scrape endpoint.

Keep this port reachable only from the metrics collector. It is not authenticated
because scrapers do not hold user tokens. It exposes counters, not secrets.
"""

from fastapi import APIRouter, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

router = APIRouter()


@router.get("/metrics")
def metrics() -> Response:
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
