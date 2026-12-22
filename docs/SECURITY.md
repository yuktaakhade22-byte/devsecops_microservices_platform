# Security

## Phase 3 controls

| Control | Where |
|---------|--------|
| ServiceAccount per workload | each chart `templates/rbac.yaml` |
| Least-privilege Role (named secrets get only) | same |
| `automountServiceAccountToken: false` | Deployments / StatefulSets |
| Restricted Pod Security (`app`/`data`); privileged (`monitoring`) | `terraform/namespaces.tf` |
| Non-root, drop ALL caps, no privilege escalation, seccomp RuntimeDefault | chart values + pod/container securityContext |
| Read-only root filesystem | app services (`true`); Postgres/RabbitMQ `false` (data dirs) |
| Default-deny NetworkPolicies + allow DNS / ingress / data paths | `charts/platform-security` |
| Metrics scrape allow from `monitoring` + monitoring default-deny | `charts/platform-monitoring` |

## Prove denials

With a live Kind cluster and apps deployed:

```bash
export KUBECONFIG="$(terraform -chdir=terraform output -raw kubeconfig_path)"
chmod +x scripts/prove-security.sh
./scripts/prove-security.sh
```

**Not executed in this Phase 3 session** — Docker/Kind unavailable on the authoring host. Commands above are the intended proof.

## Findings / residual risk

- Image Trivy may still report base OS CVEs; track in `docs/scans/`.
- Self-signed TLS is for local Kind only; production should use public or private CA.
- Secrets are Kubernetes Secrets (etcd encryption at rest depends on cluster config — see production notes in later docs phases).
