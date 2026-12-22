"""Publish task IDs to the durable Worker Service queue."""

import json
import logging
from uuid import UUID

import pika

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class TaskPublishError(Exception):
    """Raised when RabbitMQ does not confirm a task message."""


def publish_task(task_id: UUID) -> None:
    settings = get_settings()
    connection = None
    try:
        connection = pika.BlockingConnection(pika.URLParameters(settings.rabbitmq_url))
        channel = connection.channel()
        channel.queue_declare(queue=settings.task_queue, durable=True)
        channel.confirm_delivery()
        confirmed = channel.basic_publish(
            exchange="",
            routing_key=settings.task_queue,
            body=json.dumps({"task_id": str(task_id)}),
            properties=pika.BasicProperties(
                content_type="application/json",
                delivery_mode=2,
            ),
            mandatory=True,
        )
        if not confirmed:
            raise TaskPublishError("RabbitMQ did not confirm the task message")
    except (pika.exceptions.AMQPError, OSError) as exc:
        raise TaskPublishError("Could not publish task message") from exc
    finally:
        if connection is not None and connection.is_open:
            try:
                connection.close()
            except (pika.exceptions.AMQPError, OSError):
                logger.warning("rabbitmq_connection_close_failed")
