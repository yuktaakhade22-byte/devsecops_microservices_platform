# Vendored Helm charts

`kube-prometheus-stack-94.5.0.tgz` is pulled from GHCR OCI so `terraform apply` does not depend on GitHub release-asset downloads (often `context deadline exceeded` from WSL).

Refresh:

```bash
helm pull oci://ghcr.io/prometheus-community/charts/kube-prometheus-stack \
  --version 94.5.0 -d terraform/charts/
```

Do **not** use `--repo https://prometheus-community.github.io/helm-charts` from networks that cannot reach `release-assets.githubusercontent.com`.

CI Trivy **config** scans skip this directory (upstream prometheus-operator ClusterRole triggers KSV-0056). Platform RBAC is in `charts/platform-security` and app charts.
