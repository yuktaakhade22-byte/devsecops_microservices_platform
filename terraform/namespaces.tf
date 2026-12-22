locals {
  namespaces = ["app", "data", "monitoring"]
  # kube-prometheus-stack (node-exporter, etc.) needs privileged PSS in monitoring.
  pss_level = {
    app        = "restricted"
    data       = "restricted"
    monitoring = "privileged"
  }
}

resource "kubernetes_namespace_v1" "ns" {
  for_each = toset(local.namespaces)
  metadata {
    name = each.key
    labels = {
      "pod-security.kubernetes.io/enforce" = local.pss_level[each.key]
      "pod-security.kubernetes.io/audit"   = local.pss_level[each.key]
      "pod-security.kubernetes.io/warn"    = local.pss_level[each.key]
    }
  }
  depends_on = [null_resource.calico]
}

resource "kubernetes_limit_range_v1" "defaults" {
  for_each = toset(local.namespaces)

  metadata {
    name      = "defaults"
    namespace = each.key
  }

  spec {
    limit {
      type = "Container"
      default = {
        cpu    = "200m"
        memory = "256Mi"
      }
      default_request = {
        cpu    = "50m"
        memory = "64Mi"
      }
      max = {
        cpu    = "1"
        memory = "1Gi"
      }
    }
  }

  depends_on = [kubernetes_namespace_v1.ns]
}

resource "kubernetes_resource_quota_v1" "compute" {
  for_each = toset(local.namespaces)

  metadata {
    name      = "compute"
    namespace = each.key
  }

  spec {
    hard = {
      "requests.cpu"    = "4"
      "requests.memory" = "8Gi"
      "limits.cpu"      = "8"
      "limits.memory"   = "16Gi"
      pods              = "40"
    }
  }

  depends_on = [kubernetes_namespace_v1.ns]
}