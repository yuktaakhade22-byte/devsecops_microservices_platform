from __future__ import annotations

import logging
import os
import sys
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import Response

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared import messaging, storage  # noqa: E402
from shared.health import build_health_router  # noqa: E402
from shared.logging_setup import configure_logging  # noqa: E402
from shared.metrics import HTTP_LATENCY, HTTP_REQUESTS, metrics_response  # noqa: E402

logger = logging.getLogger(__name__)

_consumer_thread: threading.Thread | None = None
_stop_event: threading.Event | None = None


def process_job_once() -> bool:
    """Consume and process one queued job (used in tests)."""
    return messaging.consume_one(timeout_seconds=2.0)


def create_app() -> FastAPI:
    log_level = os.environ.get("LOG_LEVEL", "INFO")
    configure_logging(log_level)
    storage.init_db()
    messaging.init_broker()

    stop_event = threading.Event()

    @asynccontextmanager
    async def lifespan(app: FastAPI):  # noqa: ARG001
        global _consumer_thread, _stop_event
        _stop_event = stop_event
        _consumer_thread = threading.Thread(
            target=messaging.run_consumer,
            args=(stop_event,),
            kwargs={"on_reconnect_sleep": float(os.environ.get("RABBITMQ_RECONNECT_SECONDS", "2"))},
            name="rabbitmq-consumer",
            daemon=True,
        )
        _consumer_thread.start()
        yield
        stop_event.set()
        if _consumer_thread is not None:
            _consumer_thread.join(timeout=5)

    app = FastAPI(
        title="worker-service",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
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

    return app


app = create_app()