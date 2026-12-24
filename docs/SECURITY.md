# Security

## Controls (Phases 1–4)

| Control | Where |
|---------|--------|
| Multi-stage, non-root (UID 10001), HEALTHCHECK images | `services/Dockerfile` + `scripts/docker-build.sh` |
| Read-only root FS, drop ALL caps, no privilege escalation, seccomp RuntimeDefault | chart values + Docker run flags |
| Digest-pinned bases / Trivy / data images | `config/image-digests.env` |
| CI: tests, pip-audit, Trivy secret/config/image, helm lint | `.github/workflows/ci.yml` |
| ServiceAccount per workload; Role with **empty** rules (no Secret API access) | `charts/*/templates/rbac.yaml` |
| `automountServiceAccountToken: false` | ServiceAccounts + Deployments / StatefulSets |
| Read-only operator Role (pods, pods/log, deployments) | `charts/platform-security/templates/operator-rbac.yaml` |
| PSS restricted (`app`/`data`); privileged (`monitoring`) | `terraform/namespaces.tf` |
| Default-deny; auth→Postgres; api/worker→Postgres+RabbitMQ; metrics+worker probes | `charts/platform-security` |
| Monitoring default-deny + Prometheus egress to app | `charts/platform-monitoring` |
| TLS path routing `/auth` + `/api` only (worker not exposed) | `charts/platform-ingress` |
| OpenAPI docs disabled; JWT RS256; bcrypt demo password hash | app code + deploy-time Secrets |
| Deploy-time Secrets only (never committed) | `scripts/helm-deploy.sh` |

## Findings and fixes

### Dependency scan (pip-audit)

| Finding | Fix / status |
|---------|----------------|
| Earlier starlette advisories needing 1.x | Runtime set re-audited 2026-12-22: **clean** (`docs/scans/pip-audit.txt`). Re-check every CI run. |

### Image / filesystem scan (Trivy 0.77.0)

| Finding | Fix / status |
|---------|----------------|
| Local image Trivy (WSL) | **api**, **auth**, **worker** scanned (Trivy 0.77, `--image-src docker`): **0 HIGH/CRITICAL** (ignore-unfixed) — `docs/scans/trivy-summary.md`, `trivy-*.txt`. JSON reports are gitignored; CI scans images every push. |
| Base OS CVEs (possible on slim/alpine) | Prefer digest bumps; track under `docs/scans/`. Do not claim clean without a report. |
| Secret scanner in CI | Blocks on committed secrets (skips `.git`, `.venv`, `docs/scans`, `tests`). |
| Trivy config in CI | Scans `charts/` and `terraform/*.tf` only; **skips** `terraform/charts/` vendored kube-prometheus-stack (KSV-0056). `.trivyignore.yaml` documents KSV-0014 on data charts (Postgres/RabbitMQ need writable data dirs). |

### Config / platform

| Finding | Fix / status |
|---------|----------------|
| Self-signed TLS | Intended for Kind only; production needs public or private CA + ACME/cert-manager Issuer. |
| Demo user / passwords | Generated at deploy; never baked into images or git. |
| Worker has no Ingress | By design — reduces attack surface. |

## Prove denials

On **WSL2** with a live Kind cluster and platform Helm releases deployed, `scripts/prove-security.sh` was run and finished with **0 fails, 0 errors**. Terminal evidence: `docs/screenshots/07-prove-security.png` (see also the Kind/smoke rows in the root [README](../README.md) honest-status table).

**Image / commit caveat:** Application and CI-related code changed on `main` after that cluster session (for example Docker smoke scripts and auth deploy env fixes). Unless you rebuild, reload images, redeploy to Kind, and run the script again, treat this proof as covering the **images that were running at capture time**, not necessarily the current commit. Re-run `prove-security.sh` after material chart, NetworkPolicy, or image changes.

```bash
export KUBECONFIG="$(terraform -chdir=terraform output -raw kubeconfig_path)"
chmod +x scripts/prove-security.sh
./scripts/prove-security.sh
```

## Remaining risks

1. **Kubernetes Secrets in etcd** — not encrypted at rest unless the API server enables encryption (see below). Anyone with etcd or backup access can read Secret plaintext.
2. **Privileged PSS on `monitoring`** — required for node-exporter; compromise of monitoring pods is higher impact than app pods.
3. **NetworkPolicy gaps** — policies allow monitoring → app metrics and ingress → auth/api; mis-labels break allow or over-allow. Re-run `prove-security.sh` after chart changes.
4. **Supply chain** — digests pin images, but rebuilds must re-scan; CI image reports can fail open for upload while still failing the job — check Actions artifacts.
5. **Local Kind is not production HA** — single local cluster, self-signed TLS, no multi-AZ, no managed identity.
6. **JWT private key** — lives in a Kubernetes Secret in `app`; protect kubeconfig and RBAC accordingly.

## Secrets encryption at rest

### Current (Kind / local)

- Secrets are standard Kubernetes `Secret` objects (base64 in etcd, **not** application-level encryption).
- Kind’s default API server typically does **not** enable `EncryptionConfiguration`. Assume Secrets are readable from etcd snapshots unless you add encryption.
- Repo policy: never commit `.env`, `keys/*.pem`, kubeconfig, or Terraform state (see `.gitignore` / `AGENTS.md`).

### Production expectations

Enable API server encryption at rest, for example:

1. Create an `EncryptionConfiguration` that encrypts `secrets` (aescbc or AES-GCM with a KMS provider preferred).
2. Mount it on the API server (`--encryption-provider-config=...`).
3. Run `kube-apiserver` rewrite / `kubectl get secrets --all-namespaces -o json | kubectl replace -f -` style re-encrypt after enablement (follow your distro’s procedure).
4. Prefer a **cloud KMS** or HSM-backed provider so master keys are not only files on disk.
5. Encrypt etcd backups; restrict who can `kubectl get secret` via RBAC (workloads have empty Roles — no Secret API access; bind humans to `platform-operator` or tighter admin roles in prod).

Document the cluster’s encryption status in your runbook before go-live; this Kind lab does **not** claim encryption at rest.

## Production secret management

Do **not** keep long-lived passwords in shell history or git. For production:

| Practice | Guidance |
|----------|----------|
| External secret store | HashiCorp Vault, AWS Secrets Manager, GCP Secret Manager, Azure Key Vault, etc. |
| Delivery to pods | External Secrets Operator / CSI Secrets Store — sync into Kubernetes Secrets or mount volumes; rotate without rebuilding images. |
| Identity | Prefer workload identity / IRSA / ambient credentials over static cloud keys in Secrets. |
| JWT / TLS keys | Generate in the secret store or cert-manager; short-lived certs; rotate signing keys with a documented overlap window. |
| CI | Inject secrets via the CI secret store; mask logs (`::add-mask::` pattern already used in this repo’s smoke job). |
| Local scripts | `helm-deploy.sh` creates Secrets from env vars for Kind only — replace with ESO/Vault in real environments. |

## Screenshots (assessment evidence)

PNG set is committed under `docs/screenshots/` (`docs/screenshots/README.md` maps files to checks). Regenerate after major cluster or UI changes. Do **not** include credentials or tokens visible in UIs when recapturing.

| # | Screenshot | How |
|---|------------|-----|
| 1 | Kind nodes Ready | `kubectl get nodes -o wide` |
| 2 | Namespaces + PSS labels | `kubectl get ns --show-labels` |
| 3 | App pods Running (restricted) | `kubectl -n app get pods,sa` |
| 4 | NetworkPolicies present | `kubectl -n app get networkpolicy` |
| 5 | prove-security denial output | `./scripts/prove-security.sh` terminal |
| 6 | Ingress TLS + paths | `kubectl -n app get ingress` + browser `https://platform.local/auth` (or curl `-vk`) |
| 7 | Smoke test success | `./scripts/smoke-test.sh` → `smoke ok` |
| 8 | Prometheus targets UP | Prometheus UI → Status → Targets (`auth-service`, `api-service`, `worker-service`) |
| 9 | Grafana “Platform services” dashboard | port-forward Grafana; show request rate / latency panels |
| 10 | Firing or pending alert rules | Prometheus → Alerts (`PlatformServiceDown`, CPU, memory) |
| 11 | CI green run | GitHub Actions run showing tests, pip-audit, Trivy, helm lint |
| 12 | Trivy / pip-audit report snippet | Actions artifact or `docs/scans/` after a local scan |

Related runbook: [observability.md](observability.md). Scan reports: [scans/README.md](scans/README.md).
