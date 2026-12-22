"""Test configuration with an in-memory SQLite database."""

import os

os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"
os.environ["JWT_SECRET_KEY"] = "unit-test-signing-key-not-for-production"
os.environ["RABBITMQ_URL"] = "amqp://guest:guest@localhost:5672/"

import pytest
from fastapi.testclient import TestClient

from app.db.base import Base
from app.db.session import engine
from app.main import app


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr("app.api.routes.tasks.publish_task", lambda task_id: None)
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as test_client:
        yield test_client
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def token_factory():
    import time
    import uuid

    import jwt

    def create_token(user_id=None, **overrides):
        subject = str(user_id or uuid.uuid4())
        now = int(time.time())
        claims = {
            "sub": subject,
            "iss": "auth-service",
            "aud": "devsecops-platform",
            "type": "access",
            "iat": now,
            "exp": now + 900,
        }
        claims.update(overrides)
        token = jwt.encode(
            claims,
            os.environ["JWT_SECRET_KEY"],
            algorithm="HS256",
        )
        return {"Authorization": f"Bearer {token}"}

    return create_token
