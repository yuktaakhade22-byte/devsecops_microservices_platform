# Helm charts (platform)

| Chart | Namespace (typical) | Workload |
|-------|---------------------|----------|
| `auth-service` | `app` | JWT login |
| `api-service` | `app` | REST API, job enqueue |
| `worker-service` | `app` | Queue consumer |
| `postgresql` | `data` | Database |
| `rabbitmq` | `data` | Message broker |
| `platform-security` | `app`, `data` | NetworkPolicies, operator RBAC |
| `platform-ingress` | `app` | TLS ingress (`/auth`, `/api`) |
| `platform-monitoring` | `monitoring` | ServiceMonitors, rules, dashboards |

Install order and values: `scripts/helm-deploy.sh`. Lint: `helm lint charts/<name>` (also run in CI).