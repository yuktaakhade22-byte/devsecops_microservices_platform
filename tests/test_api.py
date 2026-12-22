import jwt
from pathlib import Path

from tests.conftest import OTHER_USER_ID, TEST_USER_ID


def test_create_job_requires_auth(api_client):
    response = api_client.post("/api/jobs", json={"text": "hello"})
    assert response.status_code == 401


def test_expired_token_rejected(api_client, expired_token):
    response = api_client.get(
        "/api/jobs/00000000-0000-0000-0000-000000000001",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Token expired"


def test_invalid_token_rejected(api_client):
    response = api_client.get(
        "/api/jobs/00000000-0000-0000-0000-000000000001",
        headers={"Authorization": "Bearer not-a-jwt"},
    )
    assert response.status_code == 401


def test_invalid_input_empty_text(api_client, auth_header):
    response = api_client.post("/api/jobs", json={"text": ""}, headers=auth_header)
    assert response.status_code == 422


def test_job_owner_isolation(api_client, auth_header, test_env):
    create = api_client.post("/api/jobs", json={"text": "secret"}, headers=auth_header)
    assert create.status_code == 202
    job_id = create.json()["id"]

    private_key = Path(test_env["JWT_PRIVATE_KEY_PATH"]).read_text(encoding="utf-8")
    other_token = jwt.encode(
        {
            "sub": OTHER_USER_ID,
            "iss": test_env["JWT_ISSUER"],
            "aud": test_env["JWT_AUDIENCE"],
            "exp": 2_000_000_000,
        },
        private_key,
        algorithm="RS256",
    )
    other_headers = {"Authorization": f"Bearer {other_token}"}
    get_resp = api_client.get(f"/api/jobs/{job_id}", headers=other_headers)
    assert get_resp.status_code == 404

    own_resp = api_client.get(f"/api/jobs/{job_id}", headers=auth_header)
    assert own_resp.status_code == 200
    assert own_resp.json()["status"] == "pending"