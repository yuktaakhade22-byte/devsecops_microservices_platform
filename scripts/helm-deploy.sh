#!/usr/bin/env bash
# Create deploy-time Secrets and install/upgrade platform Helm charts. No secrets committed.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

: "${POSTGRES_PASSWORD:?}"
: "${RABBITMQ_PASSWORD:?}"
: "${AUTH_DEMO_PASSWORD_HASH:?}"
: "${KUBECONFIG:?}"

KEYS_DIR="${KEYS_DIR:-$ROOT/keys}"
CLUSTER_NAME="${CLUSTER_NAME:-devsecops}"
NS_APP=app
NS_DATA=data

DB_URL="postgresql://platform:${POSTGRES_PASSWORD}@postgresql.${NS_DATA}.svc.cluster.local:5432/platform"
MQ_URL="amqp://platform:${RABBITMQ_PASSWORD}@rabbitmq.${NS_DATA}.svc.cluster.local:5672/"

kubectl get ns "$NS_APP" >/dev/null
kubectl get ns "$NS_DATA" >/dev/null

kubectl -n "$NS_DATA" create secret generic platform-postgres \
  --from-literal=username=platform \
  --from-literal=password="$POSTGRES_PASSWORD" \
  --from-literal=database=platform \
  --dry-run=client -o yaml | kubectl apply -f -

kubectl -n "$NS_DATA" create secret generic platform-rabbitmq \
  --from-literal=username=platform \
  --from-literal=password="$RABBITMQ_PASSWORD" \
  --dry-run=client -o yaml | kubectl apply -f -

kubectl -n "$NS_APP" create secret generic platform-jwt \
  --from-file=jwt_private.pem="${KEYS_DIR}/jwt_private.pem" \
  --from-file=jwt_public.pem="${KEYS_DIR}/jwt_public.pem" \
  --dry-run=client -o yaml | kubectl apply -f -

kubectl -n "$NS_APP" create secret generic platform-auth \
  --from-literal=database-url="$DB_URL" \
  --from-literal=password-hash="$AUTH_DEMO_PASSWORD_HASH" \
  --dry-run=client -o yaml | kubectl apply -f -

kubectl -n "$NS_APP" create secret generic platform-api \
  --from-literal=database-url="$DB_URL" \
  --from-literal=rabbitmq-url="$MQ_URL" \
  --dry-run=client -o yaml | kubectl apply -f -

kubectl -n "$NS_APP" create secret generic platform-worker \
  --from-literal=database-url="$DB_URL" \
  --from-literal=rabbitmq-url="$MQ_URL" \
  --dry-run=client -o yaml | kubectl apply -f -

# Load local images into Kind when present
for img in platform-auth:local platform-api:local platform-worker:local; do
  if docker image inspect "$img" >/dev/null 2>&1; then
    kind load docker-image "$img" --name "$CLUSTER_NAME"
  fi
done

NS_MON=monitoring

# HostNetwork NGINX on the control-plane sources backends from the node's
# InternalIP and Calico tunnel IP — allow only those /32s (not pod CIDRs).
CP_NODE="${CLUSTER_NAME}-control-plane"
CP_INTERNAL_IP="$(kubectl get node "$CP_NODE" -o jsonpath='{.status.addresses[?(@.type=="InternalIP")].address}' 2>/dev/null || true)"
CP_TUNNEL_IP="$(kubectl get node "$CP_NODE" -o jsonpath='{.metadata.annotations.projectcalico\.org/IPv4IPIPTunnelAddr}' 2>/dev/null || true)"
if [[ -z "${CP_TUNNEL_IP}" ]]; then
  CP_TUNNEL_IP="$(kubectl get node "$CP_NODE" -o jsonpath='{.metadata.annotations.projectcalico\.org/IPv4VXLANTunnelAddr}' 2>/dev/null || true)"
fi
INGRESS_CIDRS_JSON='[]'
if command -v jq >/dev/null 2>&1; then
  parts=()
  [[ -n "${CP_INTERNAL_IP}" ]] && parts+=("${CP_INTERNAL_IP}/32")
  [[ -n "${CP_TUNNEL_IP}" ]] && parts+=("${CP_TUNNEL_IP}/32")
  if [[ "${#parts[@]}" -gt 0 ]]; then
    INGRESS_CIDRS_JSON="$(printf '%s\n' "${parts[@]}" | jq -R . | jq -s -c .)"
  fi
else
  echo "warning: jq not found; kindIngressCIDRs will be empty" >&2
fi
if [[ "$INGRESS_CIDRS_JSON" == '[]' ]]; then
  echo "warning: could not resolve control-plane InternalIP/tunnel IP for kindIngressCIDRs" >&2
else
  echo "platform-security kindIngressCIDRs=${INGRESS_CIDRS_JSON}"
fi

helm upgrade --install platform-security charts/platform-security -n "$NS_APP" \
  --set-json "kindIngressCIDRs=${INGRESS_CIDRS_JSON}"
helm upgrade --install postgresql charts/postgresql -n "$NS_DATA"
helm upgrade --install rabbitmq charts/rabbitmq -n "$NS_DATA"
helm upgrade --install auth-service charts/auth-service -n "$NS_APP"
helm upgrade --install api-service charts/api-service -n "$NS_APP"
helm upgrade --install worker-service charts/worker-service -n "$NS_APP"
helm upgrade --install platform-ingress charts/platform-ingress -n "$NS_APP"
# Requires kube-prometheus-stack CRDs (Terraform helm_release in monitoring ns)
helm upgrade --install platform-monitoring charts/platform-monitoring -n "$NS_MON"

echo "helm deploy complete"
