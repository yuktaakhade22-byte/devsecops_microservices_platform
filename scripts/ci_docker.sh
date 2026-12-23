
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

# Generate CI credentials (treat empty secrets as unset so hash and login stay aligned)
if [[ -n "${CI_POSTGRES_PASSWORD:-}" ]]; then
  export POSTGRES_PASSWORD="$CI_POSTGRES_PASSWORD"
else
  export POSTGRES_PASSWORD="$(openssl rand -hex 32)"
fi
if [[ -n "${CI_RABBITMQ_PASSWORD:-}" ]]; then
  export RABBITMQ_PASSWORD="$CI_RABBITMQ_PASSWORD"
else
  export RABBITMQ_PASSWORD="$(openssl rand -hex 32)"
fi
if [[ -n "${CI_DEMO_PASSWORD:-}" ]]; then
  export DEMO_PASSWORD="$CI_DEMO_PASSWORD"
else
  export DEMO_PASSWORD="$(openssl rand -hex 24)"
fi

python scripts/ci_prepare_secrets.py
export AUTH_DEMO_PASSWORD_HASH="$(tr -d '\n' < keys/.ci_auth_hash)"

python -c "import bcrypt; from pathlib import Path; import os; d=os.environ['DEMO_PASSWORD'].encode(); h=Path('keys/.ci_auth_hash').read_text().strip().encode(); raise SystemExit('DEMO_PASSWORD does not match auth hash') if not bcrypt.checkpw(d,h) else None"
echo "verified demo password matches auth container hash"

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

    echo "========== Container exit state =========="
    for id in $(docker ps -aq); do
      docker inspect -f 'name={{.Name}} status={{.State.Status}} exit={{.State.ExitCode}}' "$id" 2>/dev/null || true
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

echo "========== Docker smoke tests passed =========="
