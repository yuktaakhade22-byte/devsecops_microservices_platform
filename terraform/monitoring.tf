resource "helm_release" "kube_prometheus_stack" {
  name             = "kube-prometheus-stack"
  repository       = "https://prometheus-community.github.io/helm-charts"
  chart            = "kube-prometheus-stack"
  version          = var.kube_prometheus_stack_version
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
