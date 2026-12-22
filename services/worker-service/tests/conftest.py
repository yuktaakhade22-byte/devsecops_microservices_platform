"""Worker tests use an in-memory SQLite task database."""

import os

os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"
os.environ["RABBITMQ_URL"] = "amqp://guest:guest@localhost:5672/"

import pytest

from securetask_common.database import Base
from securetask_common.models import Task

from app.db.session import engine


@pytest.fixture
def task_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def create_task():
    from uuid import uuid4

    from app.db.session import SessionLocal

    def create(title="Example task"):
        with SessionLocal() as db:
            task = Task(user_id=uuid4(), title=title, description=None)
            db.add(task)
            db.commit()
            db.refresh(task)
            return task.id

    return create
