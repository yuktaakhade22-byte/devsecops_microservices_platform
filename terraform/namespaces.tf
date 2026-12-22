locals {
  namespaces = ["app", "data", "monitoring"]
  # kube-prometheus-stack (node-exporter, etc.) needs privileged PSS in monitoring.
  pss_level = {
    app        = "restricted"
    data       = "restricted"
    monitoring = "privileged"
  }
  # Quotas fit 1 CP + 1 worker Kind on ~6 GiB WSL, with headroom for
  # RollingUpdate maxUnavailable=0 / maxSurge=1 (one extra app pod briefly).
  quota = {
    app = {
      "requests.cpu"    = "1"
      "requests.memory" = "512Mi"
      "limits.cpu"      = "3"
      "limits.memory"   = "2Gi"
      pods              = "12"
    }
    data = {
      "requests.cpu"    = "500m"
      "requests.memory" = "512Mi"
      "limits.cpu"      = "2"
      "limits.memory"   = "2Gi"
      pods              = "8"
    }
    # kube-prometheus-stack + reloaders/sidecars; LimitRange defaults add up fast
    monitoring = {
      "requests.cpu"    = "2"
      "requests.memory" = "2Gi"
      "limits.cpu"      = "3"
      "limits.memory"   = "3Gi"
      pods              = "40"
    }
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
        cpu    = "100m"
        memory = "128Mi"
      }
      default_request = {
        cpu    = "25m"
        memory = "32Mi"
      }
      max = {
        cpu    = "500m"
        memory = "512Mi"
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
    hard = local.quota[each.key]
  }

  depends_on = [kubernetes_namespace_v1.ns]
}
