"""Load tasks and update their status using the shared SQLAlchemy model."""

from dataclasses import dataclass
from uuid import UUID

from securetask_common.models import Task

from app.db.session import SessionLocal


@dataclass(frozen=True)
class TaskWorkItem:
    id: UUID
    title: str
    description: str | None


def mark_processing(task_id: UUID) -> TaskWorkItem | None:
    with SessionLocal() as db:
        task = db.get(Task, task_id)
        if task is None or task.status in ("completed", "failed"):
            return None
        task.status = "processing"
        db.commit()
        return TaskWorkItem(id=task.id, title=task.title, description=task.description)


def update_task_status(task_id: UUID, status: str) -> None:
    with SessionLocal() as db:
        task = db.get(Task, task_id)
        if task is None:
            return
        task.status = status
        task.completed = status == "completed"
        db.commit()
