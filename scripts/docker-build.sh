#!/usr/bin/env bash
# Build auth, api, worker images from services/Dockerfile (digest from config/image-digests.env).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
TAG_SUFFIX="${1:-local}"
# shellcheck disable=SC1091
source "$ROOT/config/image-digests.env"

build() {
  local app="$1" port="$2" health_start="$3" name="$4"
  docker build -f services/Dockerfile \
    --build-arg "PYTHON_IMAGE=${PYTHON_IMAGE}" \
    --build-arg "APP=${app}" \
    --build-arg "PORT=${port}" \
    --build-arg "HEALTH_START=${health_start}" \
    -t "platform-${name}:${TAG_SUFFIX}" \
    .
}

build auth-service 8001 10s auth
build api-service 8000 10s api
build worker-service 8002 15s worker