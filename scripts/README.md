# Scripts

Run from the repository root. See [README.md](../README.md) for setup.

## Daily use

| Script | Purpose |
|--------|---------|
| `ci.sh` | Full local CI (verify + Docker smoke) |
| `docker-build.sh` | Build `platform-{auth,api,worker}` images |
| `docker-up.sh` / `docker-down.sh` | Start/stop Docker stack (Linux/WSL) |
| `docker-up.ps1` / `docker-down.ps1` | Same on Windows |
| `smoke-test.sh` | Login → job → done |
| `generate_keys_and_env.py` | Local `.env` + JWT keys |

## Kind cluster

| Script | Purpose |
|--------|---------|
| `install-tools.sh` | Terraform, Kind, kubectl, Helm (Linux) |
| `helm-deploy.sh` | Helm install after `terraform apply` |
| `prove-security.sh` | NetworkPolicy / RBAC denial checks |
| `sync-auth-demo-hash.sh` | Fix Kind auth secret when `DEMO_PASSWORD=demo` |

## CI (GitHub Actions uses these directly)

| Script | Purpose |
|--------|---------|
| `ci_verify.sh` | Tests, pip-audit, Trivy, Terraform, Helm |
| `ci_docker.sh` | Secrets, `docker-up.sh`, smoke test |
| `ci_prepare_secrets.py` | CI keys and bcrypt hash |

## Evidence (optional)

| Script | Purpose |
|--------|---------|
| `capture-evidence.sh` | Trivy scans → `docs/scans/` |