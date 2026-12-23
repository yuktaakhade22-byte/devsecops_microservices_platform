#!/usr/bin/env bash
# Local CI parity with .github/workflows/ci.yml (run from repo root).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

TRIVY_IMAGE="${TRIVY_IMAGE:?}"
HELM_VERSION="${HELM_VERSION:?}"
HELM_SHA256="${HELM_SHA256:?}"

# GitHub Actions: fast sqlite/memory tests; Docker stack is covered by smoke below.
export CI_TEST_FALLBACK="${CI_TEST_FALLBACK:-${GITHUB_ACTIONS:+1}}"
export CI_TEST_FALLBACK="${CI_TEST_FALLBACK:-0}"

python -m pip install -r requirements-dev.txt
pytest -q
pip-audit -r requirements.txt

docker run --rm -v "$PWD:/repo:ro" "$TRIVY_IMAGE" fs --scanners secret --exit-code 1 \
  --skip-dirs .git --skip-dirs .venv --skip-dirs docs/scans --skip-dirs tests /repo
# Config scan (one path per invocation; Trivy rejects multiple targets).
docker run --rm -v "$PWD:/repo:ro" -w /repo "$TRIVY_IMAGE" config \
  --severity HIGH,CRITICAL --exit-code 1 --ignorefile .trivyignore.yaml /repo/charts
for f in terraform/*.tf; do
  docker run --rm -v "$PWD:/repo:ro" -w /repo "$TRIVY_IMAGE" config \
    --severity HIGH,CRITICAL --exit-code 1 --ignorefile .trivyignore.yaml "/repo/$f"
done

terraform -chdir=terraform fmt -check -recursive
terraform -chdir=terraform init -backend=false
terraform -chdir=terraform validate

curl -fsSL "https://get.helm.sh/helm-v${HELM_VERSION}-linux-amd64.tar.gz" -o /tmp/helm.tgz
echo "${HELM_SHA256}  /tmp/helm.tgz" | sha256sum -c -
tar -xzf /tmp/helm.tgz -C /tmp
sudo install -m 0755 /tmp/linux-amd64/helm /usr/local/bin/helm
for chart in charts/*/; do helm lint "$chart"; done

export POSTGRES_PASSWORD="${CI_POSTGRES_PASSWORD:-$(openssl rand -hex 32)}"
export RABBITMQ_PASSWORD="${CI_RABBITMQ_PASSWORD:-$(openssl rand -hex 32)}"
export DEMO_PASSWORD="${CI_DEMO_PASSWORD:-$(openssl rand -hex 24)}"
python scripts/ci_prepare_secrets.py
export AUTH_DEMO_PASSWORD_HASH="$(cat keys/.ci_auth_hash)"

chmod +x scripts/docker-up.sh scripts/docker-down.sh scripts/smoke-test.sh
trap './scripts/docker-down.sh || true' EXIT
./scripts/docker-up.sh
./scripts/smoke-test.sh
for img in platform-auth:local platform-api:local platform-worker:local; do
  docker run --rm -v /var/run/docker.sock:/var/run/docker.sock "$TRIVY_IMAGE" image \
    --severity HIGH,CRITICAL --ignore-unfixed --image-src docker --exit-code 1 "$img"
done