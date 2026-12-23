#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
# shellcheck source=scripts/ci.sh
source_env() {
  export TRIVY_IMAGE="${TRIVY_IMAGE:?}"
  export HELM_VERSION="${HELM_VERSION:?}"
  export HELM_SHA256="${HELM_SHA256:?}"
  export CI_TEST_FALLBACK="${CI_TEST_FALLBACK:-${GITHUB_ACTIONS:+1}}"
  export CI_TEST_FALLBACK="${CI_TEST_FALLBACK:-0}"
}
source_env

python -m pip install -r requirements-dev.txt
pytest -q
pip-audit -r requirements.txt

docker run --rm -v "$PWD:/repo:ro" "$TRIVY_IMAGE" fs --scanners secret --exit-code 1 \
  --skip-dirs .git --skip-dirs .venv --skip-dirs docs/scans --skip-dirs tests /repo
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