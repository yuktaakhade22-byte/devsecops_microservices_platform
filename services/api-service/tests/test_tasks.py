"""Task CRUD and user ownership tests."""

import uuid


def test_task_crud(client, token_factory):
    headers = token_factory()
    created = client.post(
        "/tasks",
        json={"title": "Write API tests", "description": "Cover task endpoints"},
        headers=headers,
    )
    assert created.status_code == 201
    task = created.json()
    assert task["title"] == "Write API tests"
    assert task["completed"] is False
    assert task["status"] == "pending"
    assert task["user_id"]

    task_id = task["id"]
    assert client.get("/tasks", headers=headers).json()[0]["id"] == task_id
    assert client.get(f"/tasks/{task_id}", headers=headers).status_code == 200

    updated = client.patch(
        f"/tasks/{task_id}",
        json={"completed": True, "title": "Finish API tests"},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "Finish API tests"
    assert updated.json()["completed"] is True
    assert updated.json()["status"] == "completed"

    assert client.delete(f"/tasks/{task_id}", headers=headers).status_code == 204
    assert client.get(f"/tasks/{task_id}", headers=headers).status_code == 404


def test_users_can_only_access_their_own_tasks(client, token_factory):
    owner_id = uuid.uuid4()
    owner_headers = token_factory(owner_id)
    other_headers = token_factory()
    created = client.post("/tasks", json={"title": "Private task"}, headers=owner_headers)
    task_id = created.json()["id"]

    assert created.json()["user_id"] == str(owner_id)
    assert client.get("/tasks", headers=other_headers).json() == []
    assert client.get(f"/tasks/{task_id}", headers=other_headers).status_code == 404
    assert client.patch(
        f"/tasks/{task_id}",
        json={"title": "Changed by another user"},
        headers=other_headers,
    ).status_code == 404
    assert client.delete(f"/tasks/{task_id}", headers=other_headers).status_code == 404


def test_task_routes_require_a_valid_access_token(client, token_factory):
    assert client.get("/tasks").status_code == 401

    invalid_headers = {"Authorization": "Bearer invalid-token"}
    assert client.get("/tasks", headers=invalid_headers).status_code == 401

    refresh_token_headers = token_factory(type="refresh")
    assert client.get("/tasks", headers=refresh_token_headers).status_code == 401


def test_create_task_publishes_its_id(client, token_factory, monkeypatch):
    published = []
    monkeypatch.setattr("app.api.routes.tasks.publish_task", published.append)

    response = client.post(
        "/tasks",
        json={"title": "Send to worker"},
        headers=token_factory(),
    )

    assert response.status_code == 201
    assert published == [uuid.UUID(response.json()["id"])]


def test_task_is_marked_failed_when_publish_fails(client, token_factory, monkeypatch):
    from app.messaging.publisher import TaskPublishError

    def fail_publish(task_id):
        raise TaskPublishError("broker unavailable")

    monkeypatch.setattr("app.api.routes.tasks.publish_task", fail_publish)
    headers = token_factory()
    response = client.post(
        "/tasks",
        json={"title": "Queue failure"},
        headers=headers,
    )

    assert response.status_code == 503
    assert "could not be queued" in response.json()["detail"]
    tasks = client.get("/tasks", headers=headers).json()
    assert len(tasks) == 1
    assert tasks[0]["status"] == "failed"
