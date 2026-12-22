resource "null_resource" "calico" {
  triggers = {
    cluster = kind_cluster.this.name
    version = var.calico_version
  }

  provisioner "local-exec" {
    environment = {
      KUBECONFIG = kind_cluster.this.kubeconfig_path
    }
    command = <<-EOT
      set -euo pipefail
      kubectl apply -f "https://raw.githubusercontent.com/projectcalico/calico/${var.calico_version}/manifests/calico.yaml"
      kubectl -n kube-system wait --for=condition=Available deploy/calico-kube-controllers --timeout=300s
      kubectl wait --for=condition=Ready nodes --all --timeout=300s
    EOT
  }

  depends_on = [kind_cluster.this]
}