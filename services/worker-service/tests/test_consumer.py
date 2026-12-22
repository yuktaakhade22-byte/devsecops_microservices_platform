"""Worker processing and RabbitMQ acknowledgement tests."""

import asyncio
import json

from app.consumer import handle_message
from app.db.session import SessionLocal
from securetask_common.models import Task


class FakeMessage:
    def __init__(self, body):
        self.body = body
        self.acked = False
        self.rejected = None
        self.nacked = None

    async def ack(self):
        self.acked = True

    async def reject(self, requeue=False):
        self.rejected = requeue

    async def nack(self, requeue=False):
        self.nacked = requeue


def _status(task_id):
    with SessionLocal() as db:
        task = db.get(Task, task_id)
        return task.status, task.completed


def test_successful_task_is_completed_and_acknowledged(task_database, create_task):
    task_id = create_task()
    message = FakeMessage(json.dumps({"task_id": str(task_id)}).encode())

    asyncio.run(handle_message(message))

    assert _status(task_id) == ("completed", True)
    assert message.acked is True
    assert message.rejected is None
    assert message.nacked is None


def test_processing_error_marks_failed_and_acknowledges(task_database, create_task, monkeypatch):
    task_id = create_task()

    async def fail_processing(task):
        raise RuntimeError("processing failed")

    monkeypatch.setattr("app.consumer.process_task", fail_processing)
    message = FakeMessage(json.dumps({"task_id": str(task_id)}).encode())

    asyncio.run(handle_message(message))

    assert _status(task_id) == ("failed", False)
    assert message.acked is True


def test_invalid_message_is_rejected_without_requeue(task_database):
    message = FakeMessage(b'{"not_task_id": "invalid"}')

    asyncio.run(handle_message(message))

    assert message.rejected is False
    assert message.acked is False


def test_database_error_requeues_message(task_database, monkeypatch):
    def fail_marking(task_id):
        raise RuntimeError("database unavailable")

    monkeypatch.setattr("app.consumer.mark_processing", fail_marking)
    message = FakeMessage(b'{"task_id": "b7b56757-8f06-4ded-b44a-bf896a7d056a"}')

    asyncio.run(handle_message(message))

    assert message.nacked is True
    assert message.acked is False
