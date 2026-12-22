#!/usr/bin/env bash
# Sync Kind platform-auth secret password-hash from repo .env (WSL/kubectl only).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export KUBECONFIG="${KUBECONFIG:-$HOME/platform/terraform/devsecops-config}"
ENV_FILE="${ENV_FILE:-$ROOT/.env}"

python3 - "$ENV_FILE" <<'PY'
import base64
import json
import subprocess
import sys
from pathlib import Path

env_path = Path(sys.argv[1])
hashv = next(
    line.split("=", 1)[1].strip()
    for line in env_path.read_text(encoding="utf-8").splitlines()
    if line.startswith("AUTH_DEMO_PASSWORD_HASH=")
)
out = subprocess.check_output(["kubectl", "-n", "app", "get", "secret", "platform-auth", "-o", "json"])
db = base64.b64decode(json.loads(out)["data"]["database-url"]).decode()
yaml = subprocess.check_output(
    [
        "kubectl",
        "-n",
        "app",
        "create",
        "secret",
        "generic",
        "platform-auth",
        f"--from-literal=database-url={db}",
        f"--from-literal=password-hash={hashv}",
        "--dry-run=client",
        "-o",
        "yaml",
    ],
    text=True,
)
subprocess.run(["kubectl", "apply", "-f", "-"], input=yaml, text=True, check=True)
print("platform-auth secret updated")
PY

kubectl -n app rollout restart deployment/auth-service
kubectl -n app rollout status deployment/auth-service --timeout=120s