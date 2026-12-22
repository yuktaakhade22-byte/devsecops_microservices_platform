# Install Calico, then wait until all nodes are Ready. Helm releases depend on this.
resource "null_resource" "calico" {
  triggers = {
    cluster = kind_cluster.this.name
    version = var.calico_version
  }

  provisioner "local-exec" {
    interpreter = ["/bin/bash", "-c"]
    environment = {
      KUBECONFIG = kind_cluster.this.kubeconfig_path
    }
    command = <<-EOT
      set -euo pipefail
      # API is up before nodes are Ready when wait_for_ready=false
      for i in $(seq 1 60); do
        kubectl get --raw=/readyz >/dev/null 2>&1 && break
        sleep 2
      done
      kubectl get --raw=/readyz >/dev/null
      kubectl apply -f "https://raw.githubusercontent.com/projectcalico/calico/${var.calico_version}/manifests/calico.yaml"
      kubectl -n kube-system wait --for=condition=Available deploy/calico-kube-controllers --timeout=300s
      kubectl wait --for=condition=Ready nodes --all --timeout=300s
    EOT
  }

  depends_on = [kind_cluster.this]
}
