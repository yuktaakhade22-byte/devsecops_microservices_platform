#!/usr/bin/env bash
# Build and run platform stack with Docker CLI (Linux/WSL). Secrets from env only.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

: "${POSTGRES_PASSWORD:?}"
: "${RABBITMQ_PASSWORD:?}"
: "${AUTH_DEMO_PASSWORD_HASH:?}"

JWT_ISSUER="${JWT_ISSUER:-devsecops-platform}"
JWT_AUDIENCE="${JWT_AUDIENCE:-devsecops-api}"
AUTH_DEMO_USERNAME="${AUTH_DEMO_USERNAME:-demo}"
AUTH_DEMO_USER_ID="${AUTH_DEMO_USER_ID:-demo-user-1}"
LOG_LEVEL="${LOG_LEVEL:-INFO}"
export JWT_ISSUER JWT_AUDIENCE AUTH_DEMO_USERNAME AUTH_DEMO_USER_ID LOG_LEVEL
export AUTH_DEMO_PASSWORD_HASH POSTGRES_PASSWORD RABBITMQ_PASSWORD
KEYS_DIR="${KEYS_DIR:-$ROOT/keys}"
PRIVATE_KEY="${KEYS_DIR}/jwt_private.pem"
PUBLIC_KEY="${KEYS_DIR}/jwt_public.pem"
[[ -f "$PRIVATE_KEY" && -f "$PUBLIC_KEY" ]] || { echo "missing JWT keys in $KEYS_DIR" >&2; exit 1; }

# Load pinned image digests
# shellcheck disable=SC1091
source "$ROOT/config/image-digests.env"
POSTGRES_IMAGE="${POSTGRES_IMAGE:?}"
RABBITMQ_IMAGE="${RABBITMQ_IMAGE:?}"

SECURE=(--read-only --tmpfs /tmp:rw,noexec,nosuid,size=64m --cap-drop ALL --security-opt no-new-privileges:true)
NETWORK=platform-net
DB_URL="postgresql://platform:${POSTGRES_PASSWORD}@platform-postgres:5432/platform"
MQ_URL="amqp://platform:${RABBITMQ_PASSWORD}@platform-rabbit:5672/"

wait_rabbitmq_ready() {
  local name=platform-rabbit
  local max_attempts="${1:-90}"
  local attempt=1
  while [ "$attempt" -le "$max_attempts" ]; do
    if ! docker inspect -f '{{.State.Running}}' "$name" 2>/dev/null | grep -qx true; then
      echo "RabbitMQ container exited before becoming ready:" >&2
      docker logs --tail=200 "$name" 2>&1 || true
      exit 1
    fi
    if docker exec -u rabbitmq "$name" rabbitmq-diagnostics -q ping >/dev/null 2>&1; then
      return 0
    fi
    sleep 2
    attempt=$((attempt + 1))
  done
  echo "RabbitMQ did not become ready within $((max_attempts * 2))s:" >&2
  docker logs --tail=200 "$name" 2>&1 || true
  exit 1
}

# Build application images
docker build -f services/auth-service/Dockerfile -t platform-auth:local .
docker build -f services/api-service/Dockerfile -t platform-api:local .
docker build -f services/worker-service/Dockerfile -t platform-worker:local .

# Create network and persistent volumes
docker network inspect "$NETWORK" >/dev/null 2>&1 || docker network create "$NETWORK"
docker volume inspect platform-pgdata >/dev/null 2>&1 || docker volume create platform-pgdata
docker volume inspect platform-rabbitdata >/dev/null 2>&1 || docker volume create platform-rabbitdata

# Remove previous containers
for c in platform-auth platform-api platform-worker platform-postgres platform-rabbit; do
  docker rm -f "$c" >/dev/null 2>&1 || true
done

# Start PostgreSQL
docker run -d --name platform-postgres --network "$NETWORK" \
  -e POSTGRES_USER=platform -e POSTGRES_PASSWORD -e POSTGRES_DB=platform \
  -v platform-pgdata:/var/lib/postgresql/data \
  "$POSTGRES_IMAGE"

# Fix RabbitMQ volume ownership and permissions before startup
docker run --rm --user root \
  -v platform-rabbitdata:/var/lib/rabbitmq \
  --entrypoint sh "$RABBITMQ_IMAGE" \
  -c 'chown -R rabbitmq:rabbitmq /var/lib/rabbitmq && chmod 700 /var/lib/rabbitmq; if [ -f /var/lib/rabbitmq/.erlang.cookie ]; then chown rabbitmq:rabbitmq /var/lib/rabbitmq/.erlang.cookie && chmod 400 /var/lib/rabbitmq/.erlang.cookie; fi'

# Start RabbitMQ with persistent storage
docker run -d --name platform-rabbit --network "$NETWORK" \
  -v platform-rabbitdata:/var/lib/rabbitmq \
  -e RABBITMQ_DEFAULT_USER=platform \
  -e RABBITMQ_DEFAULT_PASS="$RABBITMQ_PASSWORD" \
  "$RABBITMQ_IMAGE"

# Wait for PostgreSQL
for _ in $(seq 1 90); do
  docker exec platform-postgres pg_isready -U platform -d platform >/dev/null 2>&1 && break
  sleep 2
done
docker exec platform-postgres pg_isready -U platform -d platform

# Wait for RabbitMQ (exec as rabbitmq so diagnostics match server permissions)
wait_rabbitmq_ready 90

# Start Auth service
docker run -d --name platform-auth --network "$NETWORK" -p 8001:8001 "${SECURE[@]}" \
  -e DATABASE_URL="$DB_URL" -e JWT_ISSUER -e JWT_AUDIENCE \
  -e JWT_PRIVATE_KEY_PATH=/keys/jwt_private.pem -e JWT_PUBLIC_KEY_PATH=/keys/jwt_public.pem \
  -e JWT_EXPIRE_MINUTES=15 -e AUTH_DEMO_USERNAME -e AUTH_DEMO_USER_ID \
  -e AUTH_DEMO_PASSWORD_HASH -e LOG_LEVEL \
  -v "${PRIVATE_KEY}:/keys/jwt_private.pem:ro" -v "${PUBLIC_KEY}:/keys/jwt_public.pem:ro" \
  platform-auth:local

# Start API service
docker run -d --name platform-api --network "$NETWORK" -p 8000:8000 "${SECURE[@]}" \
  -e DATABASE_URL="$DB_URL" -e RABBITMQ_URL="$MQ_URL" \
  -e JWT_ISSUER -e JWT_AUDIENCE -e JWT_PUBLIC_KEY_PATH=/keys/jwt_public.pem -e LOG_LEVEL \
  -v "${PUBLIC_KEY}:/keys/jwt_public.pem:ro" \
  platform-api:local

# Start Worker service
docker run -d --name platform-worker --network "$NETWORK" -p 8002:8002 "${SECURE[@]}" \
  -e DATABASE_URL="$DB_URL" -e RABBITMQ_URL="$MQ_URL" -e RABBITMQ_RECONNECT_SECONDS=2 -e LOG_LEVEL \
  platform-worker:local

# Wait for application readiness
for _ in $(seq 1 90); do
  curl -fsS http://127.0.0.1:8001/health/ready >/dev/null &&
    curl -fsS http://127.0.0.1:8000/health/ready >/dev/null &&
    curl -fsS http://127.0.0.1:8002/health/ready >/dev/null && break
  sleep 2
done

curl -fsS http://127.0.0.1:8001/health/ready >/dev/null
curl -fsS http://127.0.0.1:8000/health/ready >/dev/null
curl -fsS http://127.0.0.1:8002/health/ready >/dev/null

echo "started auth:8001 api:8000 worker:8002"