from __future__ import annotations

import importlib.util
import os
import time
from pathlib import Path
from urllib.parse import quote

import bcrypt
import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from testcontainers.postgres import PostgresContainer
from testcontainers.rabbitmq import RabbitMqContainer

ROOT = Path(__file__).resolve().parents[1]
SERVICES = ROOT / "services"

TEST_PASSWORD = "demo"
TEST_USERNAME = "demo"
TEST_USER_ID = "demo-user-1"
OTHER_USER_ID = "demo-user-2"


def _generate_rsa_pem_files(directory: Path) -> tuple[Path, Path]:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_path = directory / "jwt_private.pem"
    public_path = directory / "jwt_public.pem"
    private_path.write_bytes(
        key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    public_path.write_bytes(
        key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )
    return private_path, public_path


def _load_service_module(folder: str, module_name: str):
    path = SERVICES / folder / "main.py"
    spec = importlib.util.spec_from_file_location(module_name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _docker_available() -> bool:
    try:
        import docker

        docker.from_env().ping()
        return True
    except Exception:
        return False


def _rabbitmq_amqp_url(rabbit: RabbitMqContainer) -> str:
    params = rabbit.get_connection_params()
    credentials = params.credentials
    username = quote(credentials.username, safe="")
    password = quote(credentials.password, safe="")
    vhost = quote(params.virtual_host, safe="")
    return f"amqp://{username}:{password}@{params.host}:{params.port}/{vhost}"


def _postgres_connection_url(postgres: PostgresContainer) -> str:
    url = postgres.get_connection_url()
    return url.replace("postgresql+psycopg2://", "postgresql://", 1)


def _use_testcontainers() -> bool:
    if os.environ.get("CI_TEST_FALLBACK", "").lower() in ("1", "true", "yes"):
        return False
    return _docker_available()


@pytest.fixture(scope="session")
def infra(request, tmp_path_factory):
    if _use_testcontainers():
        postgres = PostgresContainer(
            "postgres@sha256:a57ffd0e539298e6b2e911f39ca6346960ab643ab641953477396810638ff8bb"
        )
        rabbit = RabbitMqContainer(
            "rabbitmq@sha256:cc812525e662c68f142fe53766206191c78a0c19de646d126b18a37dd9cb9d6a"
        )
        postgres.start()
        rabbit.start()
        try:
            yield {
                "database_url": _postgres_connection_url(postgres),
                "rabbitmq_url": _rabbitmq_amqp_url(rabbit),
                "backend": "docker",
            }
        finally:
            rabbit.stop()
            postgres.stop()
        return

    base = tmp_path_factory.mktemp("fallback-infra")
    db_file = base / "tests.db"
    yield {
        "database_url": f"sqlite:///{db_file.as_posix()}",
        "rabbitmq_url": "memory://tests",
        "backend": "fallback",
    }


@pytest.fixture(scope="session")
def test_env(tmp_path_factory, infra) -> dict[str, str]:
    base = tmp_path_factory.mktemp("platform")
    keys_dir = base / "keys"
    keys_dir.mkdir()
    private_path, public_path = _generate_rsa_pem_files(keys_dir)
    password_hash = bcrypt.hashpw(TEST_PASSWORD.encode(), bcrypt.gensalt()).decode()

    env = {
        "DATABASE_URL": infra["database_url"],
        "RABBITMQ_URL": infra["rabbitmq_url"],
        "JWT_ISSUER": "test-issuer",
        "JWT_AUDIENCE": "test-audience",
        "JWT_PRIVATE_KEY_PATH": str(private_path),
        "JWT_PUBLIC_KEY_PATH": str(public_path),
        "JWT_EXPIRE_MINUTES": "15",
        "AUTH_DEMO_USERNAME": TEST_USERNAME,
        "AUTH_DEMO_USER_ID": TEST_USER_ID,
        "AUTH_DEMO_PASSWORD_HASH": password_hash,
        "LOG_LEVEL": "WARNING",
        "RABBITMQ_RECONNECT_SECONDS": "0.5",
    }
    for key, value in env.items():
        os.environ[key] = value

    from shared import messaging, storage

    storage.init_db()
    messaging.init_broker()
    return env


@pytest.fixture(scope="session")
def auth_module(test_env):
    return _load_service_module("auth-service", "auth_service_main")


@pytest.fixture(scope="session")
def api_module(test_env):
    return _load_service_module("api-service", "api_service_main")


@pytest.fixture(scope="session")
def worker_module(test_env):
    return _load_service_module("worker-service", "worker_service_main")


@pytest.fixture
def auth_client(auth_module) -> TestClient:
    return TestClient(auth_module.app)


@pytest.fixture
def api_client(api_module) -> TestClient:
    return TestClient(api_module.app)


@pytest.fixture
def worker_client(worker_module) -> TestClient:
    with TestClient(worker_module.app) as client:
        yield client


@pytest.fixture
def login_token(auth_client: TestClient) -> str:
    response = auth_client.post(
        "/auth/login",
        json={"username": TEST_USERNAME, "password": TEST_PASSWORD},
    )
    assert response.status_code == 200
    return response.json()["access_token"]


@pytest.fixture
def auth_header(login_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {login_token}"}


@pytest.fixture
def expired_token(test_env) -> str:
    private_key = Path(test_env["JWT_PRIVATE_KEY_PATH"]).read_text(encoding="utf-8")
    now = int(time.time())
    payload = {
        "sub": TEST_USER_ID,
        "iss": test_env["JWT_ISSUER"],
        "aud": test_env["JWT_AUDIENCE"],
        "iat": now - 120,
        "exp": now - 60,
    }
    return jwt.encode(payload, private_key, algorithm="RS256")


@pytest.fixture(autouse=True)
def clean_jobs(test_env):
    from shared import messaging, storage

    storage.init_db()
    storage.reset_for_tests()
    messaging.purge_for_tests()
    yield
    storage.reset_for_tests()
    messaging.purge_for_tests()