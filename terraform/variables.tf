variable "cluster_name" {
  type    = string
  default = "devsecops"
}

# kindest/node from kind v0.33.0 release notes (digest-pinned)
variable "node_image" {
  type    = string
  default = "kindest/node:v1.37.0@sha256:a1ed56cfb0e7b93589bdf97c8cd566405a265939e3620fc4f5de89adff580ae5"
}

variable "calico_version" {
  type    = string
  default = "v3.33.1"
}

variable "cert_manager_version" {
  type    = string
  default = "1.21.3"
}

variable "nginx_ingress_chart_version" {
  type    = string
  default = "2.9.1"
}

# prometheus-community/kube-prometheus-stack — published ≥2 weeks before 2026-12-22
variable "kube_prometheus_stack_version" {
  type    = string
  default = "94.5.0"
}
