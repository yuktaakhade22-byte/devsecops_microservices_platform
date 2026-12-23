# Scripts

All paths are from the repository root. Linux/WSL use `.sh`; Windows Docker-only flows use `.ps1` where listed.

## CI (same as GitHub Actions)

| Script | Role |
|--------|------|
| `ci.sh` | Local full CI: `ci_verify.sh` then `ci_docker.sh` |
| `ci_verify.sh` | pytest, pip-audit, Trivy fs/secret/config, Terraform, Helm lint |
| `ci_docker.sh` | Secrets, Docker stack, `smoke-test.sh` |
| `ci_prepare_secrets.py` | JWT keys, bcrypt hash, GitHub Actions masking |
| `test_smoke_parse.sh` | Self-test for smoke HTTP/JSON helpers |

## Docker (no Compose)

| Script | Role |
|--------|------|
| `docker-up.sh` / `docker-up.ps1` | Build images, start Postgres/RabbitMQ/apps |
| `docker-down.sh` / `docker-down.ps1` | Remove platform containers |
| `smoke-test.sh` | Login → job → `done` |

## Kubernetes / Kind

| Script | Role |
|--------|------|
| `install-tools.sh` | Pin Terraform, Kind, kubectl, Helm (Linux) |
| `helm-deploy.sh` | Load images, Helm install platform charts |
| `prove-security.sh` | NetworkPolicy / RBAC denial checks |

## Setup and evidence

| Script | Role |
|--------|------|
| `generate_keys_and_env.py` | Local `.env` + `keys/` (never commit) |
| `sync-auth-demo-hash.sh` | Align bcrypt hash when `DEMO_PASSWORD=demo` |
| `capture-evidence.sh` | Trivy text reports + `trivy-summary.md` |
| `write_trivy_summary.py` | Used by `capture-evidence.sh` |