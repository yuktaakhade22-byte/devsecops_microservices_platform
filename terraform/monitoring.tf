resource "helm_release" "kube_prometheus_stack" {
  name             = "kube-prometheus-stack"
  repository       = "https://prometheus-community.github.io/helm-charts"
  chart            = "kube-prometheus-stack"
  version          = var.kube_prometheus_stack_version
  namespace        = "monitoring"
  create_namespace = false
  wait             = true
  timeout          = 900

  values = [
    file("${path.module}/files/kube-prometheus-stack-values.yaml")
  ]

  depends_on = [
    kubernetes_namespace_v1.ns,
    null_resource.calico,
  ]
}
