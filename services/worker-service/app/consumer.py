"""RabbitMQ message handling and task status transitions."""

import asyncio
import json
import logging
from uuid import UUID

from aio_pika.abc import AbstractIncomingMessage

from app.processor import process_task
from app.tasks import TaskWorkItem, mark_processing, update_task_status

logger = logging.getLogger(__name__)


def _read_task_id(body: bytes) -> UUID:
    payload = json.loads(body)
    if not isinstance(payload, dict) or not isinstance(payload.get("task_id"), str):
        raise ValueError("Message must contain a task_id")
    return UUID(payload["task_id"])


async def handle_message(message: AbstractIncomingMessage) -> None:
    try:
        task_id = _read_task_id(message.body)
    except (UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError):
        logger.warning("discarding_invalid_task_message")
        await message.reject(requeue=False)
        return

    try:
        task: TaskWorkItem | None = await asyncio.to_thread(mark_processing, task_id)
        if task is None:
            await message.ack()
            return

        try:
            await process_task(task)
        except Exception:
            await asyncio.to_thread(update_task_status, task_id, "failed")
            logger.exception("task_processing_failed", extra={"task_id": str(task_id)})
            await message.ack()
            return

        await asyncio.to_thread(update_task_status, task_id, "completed")
    except Exception:
        logger.exception("task_message_handling_failed", extra={"task_id": str(task_id)})
        await message.nack(requeue=True)
        return

    await message.ack()
