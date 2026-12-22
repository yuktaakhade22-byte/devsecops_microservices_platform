"""Health, readiness, metrics, and response-header behavior."""

import re

_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,128}$")


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["cache-control"] == "no-store"
    assert "default-src 'none'" in response.headers["content-security-policy"]


def test_ready(client):
    response = client.get("/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "up"}


def test_ready_reports_database_outage_without_leaking_the_error(client, monkeypatch):
    def fail() -> None:
        raise RuntimeError("password=super-secret host=10.0.0.8")

    monkeypatch.setattr("app.api.routes.health.check_database", fail)
    response = client.get("/ready")
    assert response.status_code == 503
    assert response.json() == {"status": "not_ready", "database": "down"}
    assert "super-secret" not in response.text


def test_request_id_is_echoed_when_safe(client):
    response = client.get("/health", headers={"X-Request-ID": "trace-123"})
    assert response.headers["x-request-id"] == "trace-123"


def test_request_id_with_newline_is_replaced(client):
    response = client.get("/health", headers={"X-Request-ID": "bad\ninjected"})
    request_id = response.headers["x-request-id"]
    assert "\n" not in request_id
    assert request_id != "bad\ninjected"
    assert _REQUEST_ID.fullmatch(request_id)


def test_metrics_record_failed_logins(client):
    client.post(
        "/auth/login",
        json={"email": "missing@example.com", "password": "Wrong-Password-1"},
    )
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "text/plain" in response.headers["content-type"]
    assert 'auth_login_attempts_total{result="failure"}' in response.text
