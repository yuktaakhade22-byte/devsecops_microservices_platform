"""Registration, login, and current-user API."""

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.user import User

EMAIL = "ada@example.com"
PASSWORD = "Correct-Horse-Battery-1"


def _register(client, email=EMAIL, password=PASSWORD):
    return client.post("/auth/register", json={"email": email, "password": password})


def test_register_returns_profile_without_secrets(client):
    response = _register(client)
    assert response.status_code == 201
    body = response.json()
    assert body["email"] == EMAIL
    assert body["is_active"] is True
    assert "password" not in body
    assert "password_hash" not in body
    assert "id" in body


def test_register_normalizes_email_and_rejects_duplicates(client):
    assert _register(client, email="Ada@Example.com").status_code == 201
    duplicate = _register(client, email="ada@example.com")
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"] == "Email is already registered"


def test_register_rejects_weak_passwords(client):
    response = _register(client, password="password123")
    assert response.status_code == 422


def test_login_returns_bearer_token(client):
    _register(client)
    response = client.post("/auth/login", json={"email": EMAIL, "password": PASSWORD})
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 900
    assert body["access_token"]
    assert PASSWORD not in response.text


def test_login_failures_use_the_same_response(client):
    _register(client)
    unknown = client.post(
        "/auth/login",
        json={"email": "missing@example.com", "password": PASSWORD},
    )
    wrong = client.post(
        "/auth/login",
        json={"email": EMAIL, "password": "Wrong-Password-1"},
    )
    assert unknown.status_code == 401
    assert unknown.json() == wrong.json()
    assert unknown.json()["detail"] == "Invalid email or password"


def test_unknown_login_still_runs_password_verification(client, monkeypatch):
    calls = {"count": 0}
    real = __import__("app.api.routes.auth", fromlist=["verify_password"]).verify_password

    def wrapped(password: str, password_hash: str) -> bool:
        calls["count"] += 1
        return real(password, password_hash)

    monkeypatch.setattr("app.api.routes.auth.verify_password", wrapped)
    response = client.post(
        "/auth/login",
        json={"email": "missing@example.com", "password": PASSWORD},
    )
    assert response.status_code == 401
    assert calls["count"] == 1


def test_me_requires_and_accepts_access_token(client):
    _register(client)
    missing = client.get("/auth/me")
    assert missing.status_code == 401

    token = client.post("/auth/login", json={"email": EMAIL, "password": PASSWORD}).json()["access_token"]
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == EMAIL

    tampered = token[:-1] + ("a" if token[-1] != "a" else "b")
    rejected = client.get("/auth/me", headers={"Authorization": f"Bearer {tampered}"})
    assert rejected.status_code == 401
    assert rejected.json()["detail"] == "Invalid token"


def test_inactive_user_cannot_use_an_existing_token(client):
    _register(client)
    token = client.post("/auth/login", json={"email": EMAIL, "password": PASSWORD}).json()["access_token"]

    db = SessionLocal()
    try:
        user = db.scalar(select(User).where(User.email == EMAIL))
        assert user is not None
        user.is_active = False
        db.commit()
    finally:
        db.close()

    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    login = client.post("/auth/login", json={"email": EMAIL, "password": PASSWORD})
    assert me.status_code == 401
    assert login.status_code == 401


def test_register_log_does_not_include_the_password(client, caplog):
    import logging

    caplog.set_level(logging.INFO)
    _register(client)
    messages = [record.getMessage() for record in caplog.records]
    assert "user_registered" in messages
    assert all(PASSWORD not in record.getMessage() for record in caplog.records)
