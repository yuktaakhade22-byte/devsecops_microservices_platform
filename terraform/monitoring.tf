resource "helm_release" "kube_prometheus_stack" {
  name = "kube-prometheus-stack"
  # Vendored chart — WSL often times out on GitHub release-assets / HTTPS helm repo.
  # Refresh: helm pull oci://ghcr.io/prometheus-community/charts/kube-prometheus-stack --version 94.5.0 -d charts/
  chart            = "${path.module}/charts/kube-prometheus-stack-${var.kube_prometheus_stack_version}.tgz"
  namespace        = "monitoring"
  create_namespace = false
  wait             = true
  timeout          = 1200
  cleanup_on_fail  = true
  atomic           = false

  values = [
    file("${path.module}/files/kube-prometheus-stack-values.yaml")
  ]

  depends_on = [
    kubernetes_namespace_v1.ns,
    kubernetes_resource_quota_v1.compute,
    kubernetes_limit_range_v1.defaults,
    null_resource.calico,
  ]
}
