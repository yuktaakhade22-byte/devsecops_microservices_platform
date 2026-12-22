# Agent rules — DevSecOps Microservices Platform

Follow these best practices on every change in this repository.

## Versions and images

- Pin versions for tools, providers, and Helm charts.
- Pin container images by digest.

## Secrets and sensitive files

- Never commit secrets, keys, `.env`, kubeconfig, or Terraform state.

## Terraform

- Separate providers, variables, outputs, and main files.
- Commit `.terraform.lock.hcl`.
- Run `terraform fmt` and `terraform validate`.

## Helm

- Use configurable values; no hardcoded secrets.
- Run `helm lint`.

## Containers

- Run as non-root.
- Use a read-only filesystem where practical.
- Drop all capabilities.

## Kubernetes

- Set resource requests and limits.
- Define health probes.
- Use least-privilege RBAC.
- Apply default-deny NetworkPolicies.

## Code and docs

- Keep code short and readable; no unnecessary tools.
- Record each important decision in the README.
- Never claim a test or scan passed unless it was actually run.
