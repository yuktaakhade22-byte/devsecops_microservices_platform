#!/usr/bin/env bash
# Prove RBAC and NetworkPolicy denials. Requires a live cluster (KUBECONFIG).
# Continues through all checks; exits 1 only if any FAIL or ERROR.
set -uo pipefail

: "${KUBECONFIG:?KUBECONFIG must be set}"

FAILS=0
ERRORS=0

pass() { printf 'PASS  %s (expected=%s actual=%s)\n' "$1" "$2" "$3"; }
fail() { printf 'FAIL  %s (expected=%s actual=%s)\n' "$1" "$2" "$3"; FAILS=$((FAILS + 1)); }
error() { printf 'ERROR %s: %s\n' "$1" "$2"; ERRORS=$((ERRORS + 1)); }

if ! command -v kubectl >/dev/null 2>&1; then
  error "kubectl" "command not found"
  echo "prove-security: ${FAILS} fail(s), ${ERRORS} error(s)"
  exit 1
fi

# kubectl auth can-i prints "yes"/"no" and exits 1 for "no" — do not use set -e around it.
# Named resources must use TYPE/NAME (e.g. secrets/platform-auth), not "get secret NAME".
check_can_i() {
  local desc="$1" expected="$2"
  shift 2
  local out actual err rc=0
  out="$(kubectl auth can-i "$@" 2>&1)" || rc=$?
  actual="$(printf '%s' "$out" | tr -d '\r' | awk '/^(yes|no)$/{print; exit}')"
  if [[ -z "$actual" ]]; then
    err="$(printf '%s' "$out" | tr '\n' ' ' | head -c 200)"
    error "$desc" "kubectl auth can-i returned empty (exit ${rc})${err:+; ${err}}"
    return
  fi
  if [[ "$actual" == "$expected" ]]; then
    pass "$desc" "$expected" "$actual"
  else
    fail "$desc" "$expected" "$actual"
  fi
}

echo "== RBAC: workload SAs must NOT read Secrets (kubelet mounts them) =="
for sa in auth-service api-service worker-service; do
  check_can_i "SA ${sa} list secrets" no list secrets -n app --as="system:serviceaccount:app:${sa}"
  check_can_i "SA ${sa} get secrets/platform-auth" no get secrets/platform-auth -n app --as="system:serviceaccount:app:${sa}"
  check_can_i "SA ${sa} get secrets/platform-api" no get secrets/platform-api -n app --as="system:serviceaccount:app:${sa}"
  check_can_i "SA ${sa} get secrets/platform-jwt" no get secrets/platform-jwt -n app --as="system:serviceaccount:app:${sa}"
done
check_can_i "SA postgresql get secrets/platform-postgres" no get secrets/platform-postgres -n data --as=system:serviceaccount:data:postgresql
check_can_i "SA rabbitmq get secrets/platform-rabbitmq" no get secrets/platform-rabbitmq -n data --as=system:serviceaccount:data:rabbitmq

echo "== RBAC: workload SAs must NOT access kube-system pods =="
check_can_i "SA auth-service get pods in kube-system" no get pods -n kube-system --as=system:serviceaccount:app:auth-service

echo "== RBAC: platform-operator is read-only on pods/logs/deployments, not Secrets =="
check_can_i "operator get pods" yes get pods -n app --as=system:serviceaccount:app:platform-operator
check_can_i "operator list pods" yes list pods -n app --as=system:serviceaccount:app:platform-operator
check_can_i "operator get pods/log" yes get pods/log -n app --as=system:serviceaccount:app:platform-operator
check_can_i "operator get deployments" yes get deployments.apps -n app --as=system:serviceaccount:app:platform-operator
check_can_i "operator list deployments" yes list deployments.apps -n app --as=system:serviceaccount:app:platform-operator
check_can_i "operator get secrets/platform-auth" no get secrets/platform-auth -n app --as=system:serviceaccount:app:platform-operator
check_can_i "operator create pods" no create pods -n app --as=system:serviceaccount:app:platform-operator
check_can_i "operator delete deployments" no delete deployments.apps -n app --as=system:serviceaccount:app:platform-operator

# NetworkPolicy probe: expect connection failure (blocked). Creation/tool failures are ERROR.
run_netprobe() {
  local name="$1" desc="$2" url="$3"
  local out rc=0

  kubectl -n app delete pod "$name" --ignore-not-found --wait=false >/dev/null 2>&1 || true

  rc=0
  out="$(kubectl -n app run "$name" --restart=Never --image=busybox:1.36 \
    --overrides="$(printf '%s' "{\"spec\":{\"securityContext\":{\"runAsNonRoot\":true,\"runAsUser\":65532,\"seccompProfile\":{\"type\":\"RuntimeDefault\"}},\"containers\":[{\"name\":\"$name\",\"image\":\"busybox:1.36\",\"command\":[\"wget\",\"-T\",\"3\",\"-qO-\",\"$url\"],\"securityContext\":{\"allowPrivilegeEscalation\":false,\"capabilities\":{\"drop\":[\"ALL\"]},\"runAsNonRoot\":true,\"runAsUser\":65532}}]}}")" \
    --rm -i --quiet 2>&1)" || rc=$?

  kubectl -n app delete pod "$name" --ignore-not-found --wait=false >/dev/null 2>&1 || true

  if [[ $rc -eq 0 ]]; then
    fail "$desc" "blocked (non-zero)" "reached (exit 0)"
    return
  fi

  # kubectl/API/admission/image failures — not evidence of NetworkPolicy
  if printf '%s' "$out" | grep -Eqi \
    'error when creating|Error from server|Forbidden|Unauthorized|Unable to connect|image pull|ErrImage|Invalid|admission webhook|no matches for kind|NotFound.*(deploy|namespace)|unknown flag'; then
    error "$desc" "probe pod could not run: $(printf '%s' "$out" | tr '\n' ' ' | head -c 200)"
    return
  fi

  pass "$desc" "blocked (non-zero)" "blocked (exit ${rc})"
}

echo "== NetworkPolicy: random pod in app cannot reach postgresql =="
run_netprobe netprobe "netprobe to postgresql:5432" "postgresql.data.svc.cluster.local:5432"

echo "== NetworkPolicy: app must not reach kubernetes API from a probe pod =="
run_netprobe netprobe2 "netprobe to kubernetes.default.svc" "https://kubernetes.default.svc"

echo "prove-security: ${FAILS} fail(s), ${ERRORS} error(s)"
if [[ "$FAILS" -gt 0 || "$ERRORS" -gt 0 ]]; then
  exit 1
fi
echo "prove-security: OK"
exit 0
