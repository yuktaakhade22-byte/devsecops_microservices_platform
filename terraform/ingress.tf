resource "helm_release" "nginx_ingress" {
  name             = "nginx-ingress"
  repository       = "oci://ghcr.io/nginx/charts"
  chart            = "nginx-ingress"
  version          = var.nginx_ingress_chart_version
  namespace        = "ingress-nginx"
  create_namespace = true
  wait             = true
  timeout          = 600

  # Kind: bind to control-plane hostNetwork so host ports 80/443 reach the controller.
  set = [
    {
      name  = "controller.service.type"
      value = "NodePort"
    },
    {
      name  = "controller.service.httpPort.nodePort"
      value = "30080"
    },
    {
      name  = "controller.service.httpsPort.nodePort"
      value = "30443"
    },
    {
      name  = "controller.hostNetwork"
      value = "true"
    },
    {
      name  = "controller.kind"
      value = "daemonset"
    },
    {
      name  = "controller.nodeSelector.kubernetes\\.io/hostname"
      value = "${var.cluster_name}-control-plane"
    },
    {
      name  = "controller.tolerations[0].key"
      value = "node-role.kubernetes.io/control-plane"
    },
    {
      name  = "controller.tolerations[0].operator"
      value = "Exists"
    },
    {
      name  = "controller.tolerations[0].effect"
      value = "NoSchedule"
    }
  ]

  depends_on = [null_resource.calico]
}
