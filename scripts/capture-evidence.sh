#!/usr/bin/env bash
# Build app images and run local Trivy scans (WSL + Docker). Writes docs/scans/trivy-* and trivy-summary.md.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="${ROOT:-$(cd "$SCRIPT_DIR/.." && pwd)}"
BUILD_ROOT="${BUILD_ROOT:-$ROOT}"
SCANS="$ROOT/docs/scans"
export KUBECONFIG="${KUBECONFIG:-$HOME/platform/terraform/devsecops-config}"

# shellcheck disable=SC1091
source "$ROOT/config/image-digests.env"
TRIVY="${TRIVY_IMAGE:?}"

mkdir -p "$SCANS"
cd "$BUILD_ROOT"

scan() {
  local name="$1" df="$2" tag="$3"
  echo "=== build $tag ==="
  docker build -f "$df" -t "$tag" .
  docker run --rm \
    -v /var/run/docker.sock:/var/run/docker.sock \
    -v "$SCANS:/out" \
    "$TRIVY" image \
    --scanners vuln \
    --severity HIGH,CRITICAL \
    --ignore-unfixed \
    --image-src docker \
    --format json \
    -o "/out/trivy-${name}.json" \
    "$tag"
  docker run --rm \
    -v /var/run/docker.sock:/var/run/docker.sock \
    -v "$SCANS:/out" \
    "$TRIVY" image \
    --scanners vuln \
    --severity HIGH,CRITICAL \
    --ignore-unfixed \
    --image-src docker \
    --format table \
    -o "/out/trivy-${name}.txt" \
    "$tag"
}

scan api services/api-service/Dockerfile platform-api:scan
scan auth services/auth-service/Dockerfile platform-auth:scan
scan worker services/worker-service/Dockerfile platform-worker:scan

rm -f "$SCANS/trivy-skipped.txt"
python3 "$SCRIPT_DIR/write_trivy_summary.py"
echo "capture-evidence: done"