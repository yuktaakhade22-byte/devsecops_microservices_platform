#!/usr/bin/env bash
set -euo pipefail
for c in platform-auth platform-api platform-worker platform-postgres platform-rabbit; do
  docker rm -f "$c" >/dev/null 2>&1 || true
done
docker network rm platform-net >/dev/null 2>&1 || true
echo "removed containers; volume platform-pgdata kept"
