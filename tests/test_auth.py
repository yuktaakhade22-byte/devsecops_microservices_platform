from tests.conftest import TEST_PASSWORD, TEST_USERNAME


def test_login_success(auth_client):
    response = auth_client.post(
        "/auth/login",
        json={"username": TEST_USERNAME, "password": TEST_PASSWORD},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert isinstance(body["access_token"], str)
    assert len(body["access_token"]) > 20


def test_login_failure_wrong_password(auth_client):
    response = auth_client.post(
        "/auth/login",
        json={"username": TEST_USERNAME, "password": "wrong"},
    )
    assert response.status_code == 401


def test_login_failure_unknown_user(auth_client):
    response = auth_client.post(
        "/auth/login",
        json={"username": "nobody", "password": TEST_PASSWORD},
    )
    assert response.status_code == 401


def test_health_endpoints(auth_client):
    assert auth_client.get("/health/live").status_code == 200
    assert auth_client.get("/health/ready").status_code == 200
    assert auth_client.get("/metrics").status_code == 200