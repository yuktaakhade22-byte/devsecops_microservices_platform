# DevSecOps Microservices Platform

Local Kind-based platform: three FastAPI services (auth, API, worker), PostgreSQL, RabbitMQ, TLS ingress, NetworkPolicies, and Prometheus/Grafana — with CI that tests, lints Helm, and scans deps/secrets/images/config.

## Architecture

```
                     TLS (cert-manager self-signed)
                              |
                    F5 NGINX Ingress (/auth, /api)
                              |
              +---------------+---------------+
              |                               |
        auth-service :8001              api-service :8000
              |                               |
              +--------→ PostgreSQL ←---------+
                                              |
                                         RabbitMQ
                                              |
                                       worker-service :8002

  monitoring: kube-prometheus-stack + ServiceMonitors → /metrics
```

| Namespace   | Workloads                                      | PSS          |
|-------------|------------------------------------------------|--------------|
| `app`       | auth, api, worker, ingress routes              | restricted   |
| `data`      | PostgreSQL, RabbitMQ                           | restricted   |
| `monitoring`| Prometheus, Grafana, Alertmanager, exporters   | privileged   |

Flow: client logs in at `/auth/login` → JWT (RS256) → `POST /api/jobs` → queue → worker uppercases text → status `done`.

## Layout

```
.
├── services/          # auth, api, worker — main.py + simple multi-stage Dockerfile each
├── shared/            # Python library (storage, messaging, JWT, health, metrics)
├── charts/            # Helm charts → charts/README.md
├── terraform/         # Kind cluster, ingress, cert-manager, monitoring (vendored chart .tgz)
├── scripts/           # CI, docker-build, smoke, Kind — scripts/README.md
├── tests/             # pytest
├── config/            # image-digests.env (pinned bases)
├── docs/              # index → docs/README.md (security, observability, scans, screenshots)
├── .github/workflows/ # ci.yml
├── requirements.txt   # runtime deps (images)
└── requirements-dev.txt
```

**Not in git (local only):** `.env`, `keys/`, `data/`, `.venv/`, `terraform/.terraform/`, `*.tfstate`, regenerated scan JSON under `docs/scans/`.

## Prerequisites

- **WSL2 Ubuntu 24.04** + **Docker Engine** (preferred for Kind)
- Python **3.12**
- Tools (pinned): Terraform **1.17.3**, Kind **0.33.0**, kubectl **1.37.3**, Helm **3.22.2** — `scripts/install-tools.sh`

## Setup

### Python (Windows or Linux)

```powershell
cd D:\OneDrive\Desktop\DevSecOps_Microservices_Platform
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
$env:DEMO_PASSWORD = "demo"
python scripts\generate_keys_and_env.py
```

Copy `.env.example` → `.env` if needed; fill `DATABASE_URL` / `RABBITMQ_URL`. Never commit `.env`, `keys/`, or kubeconfig.

### Cluster tools (Ubuntu 24.04)

```bash
chmod +x scripts/install-tools.sh
./scripts/install-tools.sh
```

## Deployment

### Docker CLI only (no Compose)

```powershell
# PowerShell — requires Docker
$env:POSTGRES_PASSWORD = "..."
$env:RABBITMQ_PASSWORD = "..."
$env:DEMO_PASSWORD = "..."
.\scripts\docker-up.ps1
.\scripts\docker-down.ps1
```

Linux/WSL: `scripts/docker-up.sh` / `docker-down.sh`. Digests: `config/image-digests.env`.

### Kind + Helm

```bash
cd terraform
terraform init
terraform apply   # Kind 1 CP + 1 worker, Calico, cert-manager, NGINX, namespaces, kube-prometheus-stack

export KUBECONFIG="$(terraform output -raw kubeconfig_path)"
cd ..

# Build + load images, then:
export POSTGRES_PASSWORD=... RABBITMQ_PASSWORD=... AUTH_DEMO_PASSWORD_HASH=...
./scripts/helm-deploy.sh
```

Ingress host: `platform.local` (add to `/etc/hosts` → Kind control-plane IP). Paths: `/auth`, `/api` only.

Grafana/Prometheus port-forward: see `docs/observability.md`.

## Usage

Smoke path (login → job → done):

```bash
export DEMO_PASSWORD=...
./scripts/smoke-test.sh
# or against ingress:
# AUTH_URL=https://platform.local API_URL=https://platform.local ./scripts/smoke-test.sh
```

Manual:

```bash
TOKEN=$(curl -fsS -X POST "$AUTH_URL/auth/login" \
  -H 'Content-Type: application/json' \
  -d "{\"username\":\"demo\",\"password\":\"$DEMO_PASSWORD\"}" | jq -r .access_token)

curl -fsS -X POST "$API_URL/api/jobs" \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"text":"hello"}'
```

Health: `/health/live`, `/health/ready`. Metrics: `/metrics`. OpenAPI docs are disabled.

## Testing

```powershell
.\.venv\Scripts\Activate.ps1
pytest -q
```

With Docker, tests use testcontainers (Postgres + RabbitMQ). Without Docker, fixtures may fall back to SQLite / file queue for local runs only.

### CI (GitHub Actions)

GitHub Actions runs thin `ci.yml` → **`scripts/ci.sh`** (same checks locally): pytest, pip-audit, Trivy secret/config/image, Terraform, Helm lint, Docker smoke. Secrets via optional `CI_*` repo secrets or per-run generation — **`scripts/ci_prepare_secrets.py`** (masked, bcrypt hash heredoc for `GITHUB_ENV`).

### Local scans

```powershell
pip-audit -r requirements.txt -o docs\scans\pip-audit.txt
# Image Trivy when Docker works — see docs/scans/README.md (Trivy 0.77.0 digest in config/image-digests.env)
```

## Security

See **[docs/SECURITY.md](docs/SECURITY.md)** for controls, findings, residual risks, secrets encryption, and screenshots to capture.

Prove NetworkPolicy/RBAC denials (live cluster):

```bash
./scripts/prove-security.sh
```

## Decisions

### Tool and chart pins (2026-12-22)

Supported stables published **≥ 2 weeks** before this date. Kind node image digest-pinned (kind v0.33.0). Helm provider 3.x nested `kubernetes` / `set` blocks. See `scripts/install-tools.sh` and `terraform/variables.tf`.

### Phase 1 — Docker / CI

- Runtime vs dev requirements split; multi-stage non-root (UID 10001) images with HEALTHCHECK.
- Digests in `config/image-digests.env`; run `--read-only`, `--cap-drop ALL`, `no-new-privileges`.
- CI covers tests, deps, secret/image/config scans, helm lint.

### Phase 2 — Cluster / Helm

- Charts for postgresql, rabbitmq, auth/api/worker, TLS ingress (`/auth` + `/api`).
- Secrets created only at deploy time (`scripts/helm-deploy.sh`).
- cert-manager `ClusterIssuer` `platform-selfsigned` via `kubectl` after cert-manager is Ready (not `kubernetes_manifest` — that fails plan on a fresh machine).
- Kind `wait_for_ready=false` with default CNI off; Calico then waits for nodes Ready before Helm releases.
- NGINX Ingress on the control-plane node with a control-plane taint toleration.

### Phase 3 — Security

- Per-workload ServiceAccount with **empty** Role rules and `automountServiceAccountToken: false` (Secrets via kubelet mount only — no API `get`).
- Read-only `platform-operator` Role in `app` (pods, pods/log, deployments).
- PSS restricted on `app`/`data`; default-deny NetworkPolicies + explicit allows.
- Proof script: `scripts/prove-security.sh` — ran on WSL2 Kind (**0 fails / 0 errors**); see `docs/screenshots/07-prove-security.png`. App/CI code changed after that run; re-run on Kind after redeploy to refresh images ([SECURITY.md](docs/SECURITY.md) caveat).

### Phase 4 — Observability

- kube-prometheus-stack **94.5.0**; `charts/platform-monitoring` for ServiceMonitors, dashboard ConfigMap, PrometheusRules, monitoring NPs.
- Alerts: availability, CPU vs limit, memory vs limit. Runbook: `docs/observability.md`.
- `monitoring` PSS **privileged** for node-exporter.
- Low-RAM defaults: Prometheus retention **6h**, no PVC, Kind control-plane scrapes disabled, reloader resources set; monitoring quota **2 CPU / 2 GiB** requests (sidecars + LimitRange).
- Grafana datasource sidecar kept explicit (`grafana_datasource=1`); if Platform services panels go blank, reset the Grafana pod (malformed emptyDir SQLite) — see observability runbook.

### Sizing (8 GiB host / ~6 GiB WSL)

- Kind: **1 control-plane + 1 worker**; app/data charts use **replicaCount/replicas: 1**.
- Namespace quotas sized for steady load plus one RollingUpdate surge (`maxUnavailable: 0`, `maxSurge: 1`).
- LimitRange caps containers at 500m CPU / 512Mi memory.

### Phase 5 — Documents

- This README: architecture, setup, deployment, usage, testing, decisions.
- `docs/SECURITY.md`: findings, fixes, remaining risks, secrets at rest / production secret management, screenshot checklist.

## Honest status (authoring host)

| Check                         | Status |
|-------------------------------|--------|
| terraform fmt / validate      | Ran OK (low-RAM / RBAC pass) |
| helm lint (all charts)        | Ran OK (low-RAM / RBAC pass) |
| GitHub Actions CI             | Passing on `main` (verify + Docker smoke + Trivy images) |
| pytest / pip-audit            | CI + local `scripts/ci_verify.sh` |
| Kind cluster (WSL)            | Ran — `prove-security.sh` **0 fails / 0 errors**; PNGs under `docs/screenshots/` (proof vs current `main` images only after redeploy — see SECURITY.md) |
| Trivy (api, auth, worker)     | **0 HIGH/CRITICAL** each — `docs/scans/trivy-summary.md` |
| End-to-end smoke              | Ran on Kind — `DEMO_PASSWORD=demo`, `scripts/smoke-test.sh` (see `scripts/sync-auth-demo-hash.sh` if login 401) |
| Grafana/Prometheus UI         | Cluster had metrics; datasource recovered after malformed SQLite — see `docs/observability.md` |
