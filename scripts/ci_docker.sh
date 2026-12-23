
#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

export TRIVY_IMAGE="${TRIVY_IMAGE:?TRIVY_IMAGE is required}"

# Install required utilities if missing
if ! command -v jq >/dev/null || ! command -v curl >/dev/null; then
  sudo apt-get update -qq
  sudo apt-get install -y -qq jq curl
fi

# Generate CI credentials
export POSTGRES_PASSWORD="${CI_POSTGRES_PASSWORD:-$(openssl rand -hex 32)}"
export RABBITMQ_PASSWORD="${CI_RABBITMQ_PASSWORD:-$(openssl rand -hex 32)}"
export DEMO_PASSWORD="${CI_DEMO_PASSWORD:-$(openssl rand -hex 24)}"

python scripts/ci_prepare_secrets.py
export AUTH_DEMO_PASSWORD_HASH="$(cat keys/.ci_auth_hash)"

chmod +x scripts/docker-up.sh scripts/docker-down.sh scripts/smoke-test.sh

# Collect diagnostics BEFORE removing containers
cleanup() {
  status=$?
  trap - EXIT

  if [ "$status" -ne 0 ]; then
    echo "========== CI Docker failure diagnostics =========="

    echo "========== Container status =========="
    docker ps -a --no-trunc || true

    echo "========== Container logs =========="
    for id in $(docker ps -aq); do
      echo "Logs for container: $id"
      docker logs --tail=150 "$id" 2>&1 || true
    done

    echo "========== Docker images =========="
    docker images || true

    echo "========== Docker Compose logs =========="
    docker compose logs --no-color --tail=150 2>&1 || true

    echo "========== Docker inspection =========="
    for id in $(docker ps -aq); do
      docker inspect "$id" || true
    done
  fi

  echo "========== Cleaning up containers =========="
  ./scripts/docker-down.sh || true

  exit "$status"
}

trap cleanup EXIT

echo "========== Starting application containers =========="
./scripts/docker-up.sh

echo "========== Running smoke tests =========="
./scripts/smoke-test.sh

echo "========== Scanning Docker images =========="
for img in platform-auth:local platform-api:local platform-worker:local; do
  echo "Scanning image: $img"

  docker run --rm \
    -v /var/run/docker.sock:/var/run/docker.sock \
    "$TRIVY_IMAGE" image \
    --severity HIGH,CRITICAL \
    --ignore-unfixed \
    --image-src docker \
    --exit-code 1 \
    "$img"
done

echo "========== Docker smoke tests and image scans passed =========="
