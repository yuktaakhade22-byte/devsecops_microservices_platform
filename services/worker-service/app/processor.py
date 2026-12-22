"""Asynchronous task work hook."""

import asyncio

from app.tasks import TaskWorkItem


async def process_task(task: TaskWorkItem) -> None:
    """Validate a queued task before marking it complete.

    Task-specific business work can be added here when its behavior is defined.
    """
    await asyncio.sleep(0)
    if not task.title.strip():
        raise ValueError("Task title cannot be blank")
