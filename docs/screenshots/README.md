# Platform evidence (PNG)

Assessment and ops evidence captured from a running Kind cluster. Regenerate by running the commands in [SECURITY.md](../SECURITY.md) (screenshots checklist), then save PNGs here with the same names.

| PNG | Checklist item |
|-----|----------------|
| `01-kind-nodes.png` | Kind nodes Ready |
| `02-namespaces-pss.png` | Namespaces + PSS labels |
| `03-app-pods-deployments.png` | App pods Running |
| `04-networkpolicies.png` | NetworkPolicies |
| `05-security-contexts.png` | Security contexts |
| `06-rbac.png` | RBAC / ServiceAccounts |
| `07-prove-security.png` | `prove-security.sh` denials |
| `08-health-checks.png` | Service health |
| `09-ingress-tls.png` | Ingress TLS paths |
| `10-prometheus-targets.png` | Prometheus targets UP |
| `11-grafana-metrics-proxy.png` | App metrics / dashboard query |
| `12-prometheus-alerts.png` | Alert rules |
| `13-smoke-test.png` | End-to-end smoke |
| `14-trivy-api-high-critical.png` | Trivy api (see `docs/scans/trivy-api.txt`) |
| `15-trivy-auth-high-critical.png` | Trivy auth |
| `16-trivy-worker-high-critical.png` | Trivy worker |

Trivy tables: `bash scripts/capture-evidence.sh` (WSL). Smoke: port-forward auth/api, then `scripts/smoke-test.sh` with `DEMO_PASSWORD` set in `.env` (not committed).