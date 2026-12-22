# ClusterIssuer via kubectl — kubernetes_manifest needs a live REST client at plan
# time (fails on a fresh machine before the Kind cluster exists).
resource "null_resource" "selfsigned_issuer" {
  triggers = {
    cert_manager = helm_release.cert_manager.id
    issuer       = "platform-selfsigned"
  }

  provisioner "local-exec" {
    interpreter = ["/bin/bash", "-c"]
    environment = {
      KUBECONFIG = kind_cluster.this.kubeconfig_path
    }
    command = <<-EOT
      set -euo pipefail
      kubectl -n cert-manager wait --for=condition=Available deploy/cert-manager --timeout=300s
      kubectl -n cert-manager wait --for=condition=Available deploy/cert-manager-webhook --timeout=300s
      kubectl -n cert-manager wait --for=condition=Available deploy/cert-manager-cainjector --timeout=300s
      cat <<'EOF' | kubectl apply -f -
      apiVersion: cert-manager.io/v1
      kind: ClusterIssuer
      metadata:
        name: platform-selfsigned
      spec:
        selfSigned: {}
      EOF
      kubectl wait --for=condition=Ready clusterissuer/platform-selfsigned --timeout=120s
    EOT
  }

  depends_on = [helm_release.cert_manager]
}
