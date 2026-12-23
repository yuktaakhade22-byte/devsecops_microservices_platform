#!/usr/bin/env bash
# Full local CI: verify + docker (same as GitHub Actions).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
export TRIVY_IMAGE="${TRIVY_IMAGE:?}"
export HELM_VERSION="${HELM_VERSION:?}"
export HELM_SHA256="${HELM_SHA256:?}"
chmod +x "$ROOT/scripts/ci_verify.sh" "$ROOT/scripts/ci_docker.sh"
"$ROOT/scripts/ci_verify.sh"
"$ROOT/scripts/ci_docker.sh"