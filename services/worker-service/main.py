from __future__ import annotations

import logging
import os
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI

from shared.bootstrap import install_repo_root

install_repo_root(__file__)

from shared import messaging, storage  # noqa: E402
from shared.health import build_health_router  # noqa: E402
from shared.logging_setup import configure_logging  # noqa: E402
from shared.metrics import wire_prometheus  # noqa: E402

logger = logging.getLogger(__name__)

_consumer_thread: threading.Thread | None = None
_stop_event: threading.Event | None = None


def process_job_once() -> bool:
    """Consume and process one queued job (used in tests)."""
    return messaging.consume_one(timeout_seconds=2.0)


def create_app() -> FastAPI:
    configure_logging(os.environ.get("LOG_LEVEL", "INFO"))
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
    wire_prometheus(app)

    return app


app = create_app()