output "cluster_name" {
  value = kind_cluster.this.name
}

output "kubeconfig_path" {
  value = kind_cluster.this.kubeconfig_path
}

output "namespaces" {
  value = keys(kubernetes_namespace_v1.ns)
}