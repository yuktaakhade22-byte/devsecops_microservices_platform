"""RabbitMQ publisher behavior without requiring a live broker."""

import json
import uuid
from unittest.mock import Mock

from app.messaging.publisher import publish_task


def test_publisher_sends_persistent_task_id_message(monkeypatch):
    task_id = uuid.uuid4()
    connection = Mock()
    connection.is_open = True
    channel = connection.channel.return_value
    channel.basic_publish.return_value = True

    monkeypatch.setattr("app.messaging.publisher.pika.BlockingConnection", lambda params: connection)

    publish_task(task_id)

    channel.queue_declare.assert_called_once_with(queue="securetask.tasks", durable=True)
    channel.confirm_delivery.assert_called_once_with()
    arguments = channel.basic_publish.call_args.kwargs
    assert arguments["routing_key"] == "securetask.tasks"
    assert json.loads(arguments["body"]) == {"task_id": str(task_id)}
    assert arguments["properties"].delivery_mode == 2
    connection.close.assert_called_once_with()
