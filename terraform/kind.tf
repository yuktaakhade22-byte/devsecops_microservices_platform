resource "kind_cluster" "this" {
  name       = var.cluster_name
  node_image = var.node_image
  # Default CNI is disabled; nodes stay NotReady until Calico is applied.
  wait_for_ready = false

  kind_config {
    kind        = "Cluster"
    api_version = "kind.x-k8s.io/v1alpha4"

    networking {
      disable_default_cni = true
      pod_subnet          = "192.168.0.0/16"
    }

    node {
      role = "control-plane"
      extra_port_mappings {
        container_port = 80
        host_port      = 80
        protocol       = "TCP"
      }
      extra_port_mappings {
        container_port = 443
        host_port      = 443
        protocol       = "TCP"
      }
    }

    # 1 control-plane + 1 worker — sized for ~6 GiB WSL / 8 GiB host RAM
    node { role = "worker" }
  }
}
