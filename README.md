# DevSecOps Microservices Platform

Three **FastAPI** services with **PostgreSQL** job storage and **RabbitMQ** work queue: authenticate, enqueue text jobs, and process them asynchronously.

## Layout

```
.
├── shared/                       # storage, messaging, health, metrics, logging
├── services/
│   ├── auth-service/             # port 8001 + Dockerfile
│   ├── api-service/              # port 8000 + Dockerfile
│   └── worker-service/           # port 8002 + Dockerfile
├── scripts/generate_keys_and_env.py
├── tests/                        # pytest (starts Postgres + RabbitMQ via testcontainers)
├── docs/scans/                   # pip-audit and Trivy reports
├── requirements.txt
├── requirements-dev.txt
└── .env.example
```

## Prerequisites

- Windows 10/11 (**PowerShell**)
- Python 3.12 recommended
- **Docker Desktop** (running) for tests and container deployment

## Local Python setup

```powershell
cd D:\OneDrive\Desktop\DevSecOps_Microservices_Platform
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:DEMO_PASSWORD = "demo"
python scripts\generate_keys_and_env.py
```

Edit `.env` with your `DATABASE_URL` and `RABBITMQ_URL`, then load env:

```powershell
Get-Content .env | ForEach-Object {
  if ($_ -match '^\s*#' -or $_ -match '^\s*$') { return }
  $name, $value = $_ -split '=', 2
  Set-Item -Path "Env:$name" -Value $value
}
```

Run three terminals with `uvicorn` (same as before, ports 8000/8001/8002). See **Step 5** below for full Docker-based run commands.

## Tests

Requires Docker (testcontainers pull `postgres` and `rabbitmq` images):

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest -q
```

## Security scans

```powershell
pip install -r requirements-dev.txt
New-Item -ItemType Directory -Force -Path docs\scans | Out-Null
pip-audit -r requirements.txt -f json -o docs\scans\pip-audit.json
pip-audit -r requirements.txt -o docs\scans\pip-audit.txt

# Trivy >= 0.58.2 (GHSA-xcq4-m2r3-cmrj, CVE-2024-35192). Prefer local image scans only.
$trivyVersion = "0.59.0"
docker run --rm aquasec/trivy:$trivyVersion version
docker build -f services/api-service/Dockerfile -t platform-api:scan .
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock aquasec/trivy:$trivyVersion image --severity HIGH,CRITICAL --ignore-unfixed --format json -o /dev/stdout platform-api:scan > docs\scans\trivy-api.json
```

## Step 5 — Docker (no Compose)

Build from repo root. Secrets and keys are passed at `docker run` time, not baked into images.

Use `scripts/docker-up.ps1` / `scripts/docker-down.ps1` (Docker CLI only). Passwords come from environment variables.

## Decisions — tool and chart pins (2026-12-22)

Versions chosen as currently supported stables, published **≥ 2 weeks** before this date, checked on official release pages. Kind node image is digest-pinned from the kind v0.33.0 notes. Helm provider 3.x uses nested `kubernetes = { ... }` and `set = [ { ... } ]`. See `scripts/install-tools.sh` and `terraform/`.

## Decisions — CI (2026-12-22)

`.github/workflows/ci.yml` uses `contents: read`, actions pinned to commit SHAs, Trivy **0.77.0** by digest (config/secret/image), Docker CLI smoke test with ephemeral secrets (`::add-mask::`), and Trivy image reports uploaded even when the scan step fails.

## Decisions — Phase 4 Observability (2026-12-22)

- **kube-prometheus-stack 94.5.0** (published ≥2 weeks before this date) via Terraform in `monitoring`.
- ServiceMonitors, Grafana dashboard ConfigMap, PrometheusRules, and monitoring NetworkPolicies in `charts/platform-monitoring`.
- Alerts cover scrape availability, CPU vs limit, and memory vs limit for auth/api/worker.
- `monitoring` namespace uses PSS **privileged** (node-exporter); `app`/`data` stay **restricted**.
- Runbook: `docs/observability.md` (Kind apply not run here — Docker/Kind unavailable on authoring host).

## Decisions — Phase 3 Security (2026-12-22)

- One ServiceAccount per workload; Roles limited to `get` on named Secrets; tokens not auto-mounted.
- Namespaces enforce Pod Security **restricted** (`monitoring` is privileged as of Phase 4).
- Default-deny NetworkPolicies in `app`/`data` with explicit allows for DNS, ingress→auth/api, and app→postgres/rabbitmq.
- Proof commands: `scripts/prove-security.sh` (requires a live cluster).

## Decisions — Phase 2 Helm / Kind (2026-12-22)

- Separate charts under `charts/` for postgresql, rabbitmq, auth/api/worker, and TLS ingress (`/auth` + `/api` only).
- Secrets are created at deploy time by `scripts/helm-deploy.sh` (never committed).
- Local TLS via cert-manager `ClusterIssuer` `platform-selfsigned` (Terraform `tls.tf`).
- Kind apply requires working Docker Engine; charts are linted in CI regardless.

## Decisions — Phase 1 Docker (2026-12-22)

- Runtime deps only in `requirements.txt`; tests/tools in `requirements-dev.txt` so images stay small.
- App containers: multi-stage, UID 10001, HEALTHCHECK, digest-pinned Python base; run with `--read-only`, `--cap-drop ALL`, `no-new-privileges`.
- Postgres/RabbitMQ/Trivy digests live in `config/image-digests.env`.
- Linux/WSL entrypoint: `scripts/docker-up.sh` + `scripts/smoke-test.sh`.