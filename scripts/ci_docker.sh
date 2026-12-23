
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

# Empty GitHub secrets arrive as ""; generate random values and mask in ci_prepare_secrets.py
resolve_ci_secret() {
  local ci_var="$1" out_var="$2" hex_len="$3"
  local value="${!ci_var-}"
  if [[ -z "$value" ]]; then
    value="$(openssl rand -hex "$hex_len")"
  fi
  export "${out_var}=${value}"
}

resolve_ci_secret CI_POSTGRES_PASSWORD POSTGRES_PASSWORD 32
resolve_ci_secret CI_RABBITMQ_PASSWORD RABBITMQ_PASSWORD 32
resolve_ci_secret CI_DEMO_PASSWORD DEMO_PASSWORD 24

python scripts/ci_prepare_secrets.py
export AUTH_DEMO_PASSWORD_HASH="$(tr -d '\n' < keys/.ci_auth_hash)"
echo "verified demo password matches auth container hash"

chmod +x scripts/docker-up.sh scripts/docker-down.sh scripts/smoke-test.sh

# Collect diagnostics BEFORE removing containers
cleanup() {
  status=$?
  trap - EXIT

  if [ "$status" -ne 0 ]; then
    echo "========== CI Docker failure diagnostics =========="

    echo "========== Container status (platform-*) =========="
    docker ps -a --no-trunc --filter 'name=platform-' || true

    echo "========== Container logs (platform-*) =========="
    for c in platform-auth platform-api platform-worker platform-postgres platform-rabbit; do
      if docker ps -a --format '{{.Names}}' | grep -qx "$c"; then
        echo "Logs for container: ${c}"
        docker logs --tail=150 "$c" 2>&1 || true
      fi
    done

    echo "========== Container exit state (platform-*) =========="
    for c in platform-auth platform-api platform-worker platform-postgres platform-rabbit; do
      docker inspect -f 'name={{.Name}} status={{.State.Status}} exit={{.State.ExitCode}}' "$c" 2>/dev/null || true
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
