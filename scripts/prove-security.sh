#!/usr/bin/env bash
# Prove RBAC and NetworkPolicy denials. Requires a live cluster (KUBECONFIG).
set -euo pipefail
: "${KUBECONFIG:?}"

echo "== RBAC: workload SAs must NOT read Secrets (kubelet mounts them) =="
for sa in auth-service api-service worker-service; do
  kubectl auth can-i list secrets -n app --as="system:serviceaccount:app:${sa}" | grep -qx no
  kubectl auth can-i get secret platform-auth -n app --as="system:serviceaccount:app:${sa}" | grep -qx no
  kubectl auth can-i get secret platform-api -n app --as="system:serviceaccount:app:${sa}" | grep -qx no
  kubectl auth can-i get secret platform-jwt -n app --as="system:serviceaccount:app:${sa}" | grep -qx no
done
kubectl auth can-i get secret platform-postgres -n data --as=system:serviceaccount:data:postgresql | grep -qx no
kubectl auth can-i get secret platform-rabbitmq -n data --as=system:serviceaccount:data:rabbitmq | grep -qx no

echo "== RBAC: workload SAs must NOT access kube-system pods =="
kubectl auth can-i get pods -n kube-system --as=system:serviceaccount:app:auth-service | grep -qx no

echo "== RBAC: platform-operator is read-only on pods/logs/deployments, not Secrets =="
kubectl auth can-i get pods -n app --as=system:serviceaccount:app:platform-operator | grep -qx yes
kubectl auth can-i list pods -n app --as=system:serviceaccount:app:platform-operator | grep -qx yes
kubectl auth can-i get pods/log -n app --as=system:serviceaccount:app:platform-operator | grep -qx yes
kubectl auth can-i get deployments.apps -n app --as=system:serviceaccount:app:platform-operator | grep -qx yes
kubectl auth can-i list deployments.apps -n app --as=system:serviceaccount:app:platform-operator | grep -qx yes
kubectl auth can-i get secret platform-auth -n app --as=system:serviceaccount:app:platform-operator | grep -qx no
kubectl auth can-i create pods -n app --as=system:serviceaccount:app:platform-operator | grep -qx no
kubectl auth can-i delete deployments.apps -n app --as=system:serviceaccount:app:platform-operator | grep -qx no

echo "== NetworkPolicy: random pod in app cannot reach postgresql =="
# Expect timeout/failure (non-zero). Use short timeout.
set +e
kubectl -n app delete pod netprobe --ignore-not-found --wait=false >/dev/null 2>&1
kubectl -n app run netprobe --restart=Never --image=busybox:1.36 \
  --overrides='{"spec":{"securityContext":{"runAsNonRoot":true,"runAsUser":65532,"seccompProfile":{"type":"RuntimeDefault"}},"containers":[{"name":"netprobe","image":"busybox:1.36","command":["wget","-T","3","-qO-","postgresql.data.svc.cluster.local:5432"],"securityContext":{"allowPrivilegeEscalation":false,"capabilities":{"drop":["ALL"]},"runAsNonRoot":true,"runAsUser":65532}}]}}' \
  --rm -i --quiet
rc=$?
set -e
if [[ $rc -eq 0 ]]; then
  echo "FAIL: unexpected success reaching postgres from unapproved pod" >&2
  exit 1
fi
echo "blocked as expected (exit ${rc})"

echo "== NetworkPolicy: app must not reach kube-system API from a probe pod =="
set +e
kubectl -n app delete pod netprobe2 --ignore-not-found --wait=false >/dev/null 2>&1
kubectl -n app run netprobe2 --restart=Never --image=busybox:1.36 \
  --overrides='{"spec":{"securityContext":{"runAsNonRoot":true,"runAsUser":65532,"seccompProfile":{"type":"RuntimeDefault"}},"containers":[{"name":"netprobe2","image":"busybox:1.36","command":["wget","-T","3","-qO-","https://kubernetes.default.svc"],"securityContext":{"allowPrivilegeEscalation":false,"capabilities":{"drop":["ALL"]},"runAsNonRoot":true,"runAsUser":65532}}]}}' \
  --rm -i --quiet
rc=$?
set -e
if [[ $rc -eq 0 ]]; then
  echo "FAIL: unexpected success reaching kubernetes API" >&2
  exit 1
fi
echo "blocked as expected (exit ${rc})"

echo "prove-security: OK"
