"""Start the asynchronous RabbitMQ task consumer."""

import asyncio
import logging

import aio_pika

from app.consumer import handle_message
from app.core.config import get_settings


async def run_worker() -> None:
    settings = get_settings()
    connection = await aio_pika.connect_robust(settings.rabbitmq_url)

    async with connection:
        channel = await connection.channel()
        await channel.set_qos(prefetch_count=settings.prefetch_count)
        queue = await channel.declare_queue(settings.task_queue, durable=True)
        await queue.consume(handle_message)
        logging.info("worker_started queue=%s", settings.task_queue)
        await asyncio.Future()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run_worker())
