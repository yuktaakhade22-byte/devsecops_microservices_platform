#!/usr/bin/env bash
# Build all app images (multi-stage Dockerfiles under services/*-service/).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
TAG="${1:-local}"
# shellcheck disable=SC1091
source "$ROOT/config/image-digests.env"
BUILD_ARG=(--build-arg "PYTHON_IMAGE=${PYTHON_IMAGE}")

docker build -f services/auth-service/Dockerfile "${BUILD_ARG[@]}" -t "platform-auth:${TAG}" .
docker build -f services/api-service/Dockerfile "${BUILD_ARG[@]}" -t "platform-api:${TAG}" .
docker build -f services/worker-service/Dockerfile "${BUILD_ARG[@]}" -t "platform-worker:${TAG}" .