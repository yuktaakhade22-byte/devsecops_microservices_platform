import time

from shared import storage


def test_job_reaches_done(api_client, auth_header, worker_module):
    create = api_client.post("/api/jobs", json={"text": "hello"}, headers=auth_header)
    assert create.status_code == 202
    job_id = create.json()["id"]

    processed = worker_module.process_job_once()
    assert processed is True

    job = storage.get_job(job_id)
    assert job is not None
    assert job.status == "done"
    assert job.result_text == "HELLO"

    get_resp = api_client.get(f"/api/jobs/{job_id}", headers=auth_header)
    assert get_resp.status_code == 200
    body = get_resp.json()
    assert body["status"] == "done"
    assert body["result"] == "HELLO"


def test_worker_background_loop(api_client, auth_header, worker_client):
    create = api_client.post("/api/jobs", json={"text": "async"}, headers=auth_header)
    job_id = create.json()["id"]

    # worker TestClient starts lifespan / background loop
    deadline = time.time() + 3
    status = "pending"
    while time.time() < deadline:
        resp = api_client.get(f"/api/jobs/{job_id}", headers=auth_header)
        status = resp.json()["status"]
        if status == "done":
            break
        time.sleep(0.05)

    assert status == "done"
    assert api_client.get(f"/api/jobs/{job_id}", headers=auth_header).json()["result"] == "ASYNC"