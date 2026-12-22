"""RabbitMQ job notifications (durable queue + dead-letter queue)."""

from __future__ import annotations

import logging
import os
import threading
import time
from typing import Optional

import pika
from pika.adapters.blocking_connection import BlockingChannel
from pika.exceptions import AMQPConnectionError, AMQPChannelError

logger = logging.getLogger(__name__)

_lock = threading.Lock()
_connection: Optional[pika.BlockingConnection] = None
_channel: Optional[BlockingChannel] = None

PUBLISH_MAX_ATTEMPTS = 3
PUBLISH_RETRY_SECONDS = 0.5


class PublishError(RuntimeError):
    """Raised when a job id could not be published after retries."""


def _jobs_exchange() -> str:
    return os.environ.get("RABBITMQ_JOBS_EXCHANGE", "jobs.exchange")


def _dlx_exchange() -> str:
    return os.environ.get("RABBITMQ_DLX_EXCHANGE", "jobs.dlx")


def _jobs_queue() -> str:
    return os.environ.get("RABBITMQ_JOBS_QUEUE", "jobs.queue")


def _dlq_queue() -> str:
    return os.environ.get("RABBITMQ_JOBS_DLQ", "jobs.dlq")


def _routing_key() -> str:
    return os.environ.get("RABBITMQ_JOBS_ROUTING_KEY", "job")


def _rabbitmq_url() -> str:
    return os.environ["RABBITMQ_URL"]


def _is_memory_broker() -> bool:
    return _rabbitmq_url().startswith("memory://")


def _memory_paths() -> tuple[str, str]:
    """File-backed queue so separate local processes share the same jobs."""
    from pathlib import Path

    raw = _rabbitmq_url().removeprefix("memory://") or "local"
    base = Path(os.environ.get("MEMORY_QUEUE_DIR", "data")) / f"mq-{raw}"
    base.mkdir(parents=True, exist_ok=True)
    return str(base / "jobs.queue"), str(base / "jobs.dlq")


def _memory_init_broker() -> None:
    queue_path, dlq_path = _memory_paths()
    Path = __import__("pathlib").Path
    Path(queue_path).touch(exist_ok=True)
    Path(dlq_path).touch(exist_ok=True)


def _memory_ping() -> bool:
    _memory_init_broker()
    return True


def _append_line(path: str, value: str) -> None:
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(value + "\n")


def _pop_line_locked(path: str) -> str | None:
    from pathlib import Path

    lock_path = path + ".lock"
    Path(lock_path).parent.mkdir(parents=True, exist_ok=True)
    with open(lock_path, "a+", encoding="utf-8") as lock_file:
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(lock_file.fileno(), msvcrt.LK_LOCK, 1)
        try:
            p = Path(path)
            if not p.exists():
                return None
            lines = p.read_text(encoding="utf-8").splitlines()
            if not lines:
                return None
            job_id, rest = lines[0], lines[1:]
            p.write_text("\n".join(rest) + ("\n" if rest else ""), encoding="utf-8")
            return job_id
        finally:
            if os.name == "nt":
                import msvcrt

                lock_file.seek(0)
                msvcrt.locking(lock_file.fileno(), msvcrt.LK_UNLCK, 1)


def _memory_publish_job(job_id: str) -> None:
    queue_path, _dlq = _memory_paths()
    _append_line(queue_path, job_id)


def _memory_consume_one(timeout_seconds: float = 2.0) -> bool:
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        queue_path, dlq_path = _memory_paths()
        job_id = _pop_line_locked(queue_path)
        if job_id is None:
            time.sleep(0.05)
            continue
        from shared import job_processing

        try:
            job_processing.process_job_id(job_id)
        except Exception:
            _append_line(dlq_path, job_id)
            raise
        return True
    return False


def _memory_run_consumer(stop_event: threading.Event, on_reconnect_sleep: float = 2.0) -> None:
    while not stop_event.is_set():
        queue_path, dlq_path = _memory_paths()
        job_id = _pop_line_locked(queue_path)
        if job_id is None:
            time.sleep(0.1)
            continue
        from shared import job_processing

        try:
            job_processing.process_job_id(job_id)
        except Exception:
            logger.exception("Message processing failed job_id=%s", job_id)
            _append_line(dlq_path, job_id)


def _memory_purge_for_tests() -> None:
    from pathlib import Path

    queue_path, dlq_path = _memory_paths()
    Path(queue_path).write_text("", encoding="utf-8")
    Path(dlq_path).write_text("", encoding="utf-8")


def _connect() -> tuple[pika.BlockingConnection, BlockingChannel]:
    params = pika.URLParameters(_rabbitmq_url())
    params.heartbeat = 30
    params.blocked_connection_timeout = 30
    connection = pika.BlockingConnection(params)
    channel = connection.channel()
    _declare_topology(channel)
    return connection, channel


def _declare_topology(channel: BlockingChannel) -> None:
    channel.exchange_declare(_dlx_exchange(), exchange_type="direct", durable=True)
    channel.queue_declare(_dlq_queue(), durable=True)
    channel.queue_bind(_dlq_queue(), _dlx_exchange(), routing_key=_routing_key())

    channel.exchange_declare(_jobs_exchange(), exchange_type="direct", durable=True)
    channel.queue_declare(
        _jobs_queue(),
        durable=True,
        arguments={
            "x-dead-letter-exchange": _dlx_exchange(),
            "x-dead-letter-routing-key": _routing_key(),
        },
    )
    channel.queue_bind(_jobs_queue(), _jobs_exchange(), routing_key=_routing_key())


def _ensure_channel() -> BlockingChannel:
    global _connection, _channel
    with _lock:
        if _channel is not None and _channel.is_open and _connection is not None and _connection.is_open:
            return _channel
        _close_unlocked()
        _connection, _channel = _connect()
        return _channel


def _close_unlocked() -> None:
    global _connection, _channel
    try:
        if _channel is not None and _channel.is_open:
            _channel.close()
    except AMQPChannelError:
        pass
    try:
        if _connection is not None and _connection.is_open:
            _connection.close()
    except AMQPConnectionError:
        pass
    _channel = None
    _connection = None


def close() -> None:
    with _lock:
        _close_unlocked()


def init_broker() -> None:
    if _is_memory_broker():
        _memory_init_broker()
        return
    _ensure_channel()


def ping() -> bool:
    if _is_memory_broker():
        return _memory_ping()
    try:
        channel = _ensure_channel()
        channel.queue_declare(_jobs_queue(), passive=True)
        return True
    except Exception:
        logger.debug("RabbitMQ ping failed", exc_info=True)
        with _lock:
            _close_unlocked()
        return False


def publish_job(job_id: str) -> None:
    if _is_memory_broker():
        _memory_publish_job(job_id)
        return
    body = job_id.encode("utf-8")
    last_error: Exception | None = None
    for attempt in range(1, PUBLISH_MAX_ATTEMPTS + 1):
        try:
            channel = _ensure_channel()
            channel.basic_publish(
                exchange=_jobs_exchange(),
                routing_key=_routing_key(),
                body=body,
                properties=pika.BasicProperties(
                    delivery_mode=2,
                    content_type="text/plain",
                ),
                mandatory=False,
            )
            return
        except Exception as exc:
            last_error = exc
            logger.warning(
                "Publish attempt failed job_id=%s attempt=%s error=%s",
                job_id,
                attempt,
                exc.__class__.__name__,
            )
            with _lock:
                _close_unlocked()
            if attempt < PUBLISH_MAX_ATTEMPTS:
                time.sleep(PUBLISH_RETRY_SECONDS)
    raise PublishError(str(last_error) if last_error else "publish failed")


def consume_one(timeout_seconds: float = 2.0) -> bool:
    """Pull and process a single queue message (used in tests)."""
    if _is_memory_broker():
        return _memory_consume_one(timeout_seconds)
    params = pika.URLParameters(_rabbitmq_url())
    connection = pika.BlockingConnection(params)
    try:
        channel = connection.channel()
        channel.queue_declare(
            _jobs_queue(),
            durable=True,
            passive=True,
        )
        deadline = time.time() + timeout_seconds
        while time.time() < deadline:
            method, _props, body = channel.basic_get(_jobs_queue(), auto_ack=False)
            if method is None:
                time.sleep(0.05)
                continue
            job_id = body.decode("utf-8")
            try:
                from shared import job_processing

                job_processing.process_job_id(job_id)
                channel.basic_ack(method.delivery_tag)
            except Exception:
                channel.basic_nack(method.delivery_tag, requeue=False)
                raise
            return True
        return False
    finally:
        connection.close()


def run_consumer(stop_event: threading.Event, on_reconnect_sleep: float = 2.0) -> None:
    """Blocking consumer loop with reconnect (worker background thread)."""
    if _is_memory_broker():
        _memory_run_consumer(stop_event, on_reconnect_sleep)
        return
    while not stop_event.is_set():
        connection: pika.BlockingConnection | None = None
        try:
            connection = pika.BlockingConnection(pika.URLParameters(_rabbitmq_url()))
            channel = connection.channel()
            _declare_topology(channel)
            channel.basic_qos(prefetch_count=1)

            def _callback(ch: BlockingChannel, method, properties, body: bytes) -> None:
                if stop_event.is_set():
                    ch.basic_nack(method.delivery_tag, requeue=True)
                    return
                job_id = body.decode("utf-8")
                from shared import job_processing

                try:
                    job_processing.process_job_id(job_id)
                    ch.basic_ack(method.delivery_tag)
                except Exception:
                    logger.exception("Message processing failed job_id=%s", job_id)
                    ch.basic_nack(method.delivery_tag, requeue=False)

            channel.basic_consume(_jobs_queue(), _callback, auto_ack=False)
            while not stop_event.is_set() and connection.is_open:
                connection.process_data_events(time_limit=1)
        except AMQPConnectionError:
            logger.warning("RabbitMQ connection lost; reconnecting")
            time.sleep(on_reconnect_sleep)
        except Exception:
            logger.exception("Consumer error; reconnecting")
            time.sleep(on_reconnect_sleep)
        finally:
            if connection is not None and connection.is_open:
                try:
                    connection.close()
                except AMQPConnectionError:
                    pass


def purge_for_tests() -> None:
    if _is_memory_broker():
        _memory_purge_for_tests()
        return
    channel = _ensure_channel()
    channel.queue_purge(_jobs_queue())
    channel.queue_purge(_dlq_queue())