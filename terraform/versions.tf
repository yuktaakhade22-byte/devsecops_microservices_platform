terraform {
  required_version = ">= 1.17.3, < 2.0.0"

  required_providers {
    kind       = { source = "tehcyx/kind", version = "0.13.0" }
    kubernetes = { source = "hashicorp/kubernetes", version = "3.6.0" }
    helm       = { source = "hashicorp/helm", version = "3.3.0" }
    null       = { source = "hashicorp/null", version = "3.3.2" }
  }
}