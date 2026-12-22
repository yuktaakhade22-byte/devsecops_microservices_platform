#!/usr/bin/env bash
# Install pinned terraform, kind, kubectl, helm on Ubuntu 24.04 (amd64) with SHA-256 checks.
set -euo pipefail

ARCH=amd64
DEST="${INSTALL_DIR:-/usr/local/bin}"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

# Pinned versions (>=2 weeks old as of 2026-12-22) and linux/amd64 SHA-256 from official sums.
TF_VERSION=1.17.3
TF_SHA256=c020da3e2b9e6ab1484119034bfe4233aa2b1669fc10e2455edded020ccd0510

KIND_VERSION=0.33.0
KIND_SHA256=aee6151561422756b764a4ae28e7f44cda5af5a9eead3cc9985112b1de8d8e0d

KUBECTL_VERSION=1.37.3
KUBECTL_SHA256=9a1b55af2795b25dd288dbef62387db9b5530087ab918d28c6ad067f2e3cb07c

HELM_VERSION=3.22.2
HELM_SHA256=ceb5ab7ba9f8e973a79c23fe68b5932dbf4f943cb2de0679aaf54e68794a9ffd

need() { command -v "$1" >/dev/null 2>&1 || { echo "missing dependency: $1" >&2; exit 1; }; }
need curl
need sha256sum
need unzip
need tar
need sudo

verify() {
  local file="$1" expect="$2"
  echo "${expect}  ${file}" | sha256sum -c -
}

install_bin() {
  local src="$1" name="$2"
  chmod +x "$src"
  sudo install -m 0755 "$src" "${DEST}/${name}"
  echo "installed ${name} -> ${DEST}/${name}"
}

echo "==> terraform ${TF_VERSION}"
curl -fsSL "https://releases.hashicorp.com/terraform/${TF_VERSION}/terraform_${TF_VERSION}_linux_${ARCH}.zip" -o "${TMP}/terraform.zip"
verify "${TMP}/terraform.zip" "${TF_SHA256}"
unzip -o -q "${TMP}/terraform.zip" -d "${TMP}"
install_bin "${TMP}/terraform" terraform

echo "==> kind ${KIND_VERSION}"
curl -fsSL "https://kind.sigs.k8s.io/dl/v${KIND_VERSION}/kind-linux-${ARCH}" -o "${TMP}/kind"
verify "${TMP}/kind" "${KIND_SHA256}"
install_bin "${TMP}/kind" kind

echo "==> kubectl ${KUBECTL_VERSION}"
curl -fsSL "https://dl.k8s.io/release/v${KUBECTL_VERSION}/bin/linux/${ARCH}/kubectl" -o "${TMP}/kubectl"
verify "${TMP}/kubectl" "${KUBECTL_SHA256}"
install_bin "${TMP}/kubectl" kubectl

echo "==> helm ${HELM_VERSION}"
curl -fsSL "https://get.helm.sh/helm-v${HELM_VERSION}-linux-${ARCH}.tar.gz" -o "${TMP}/helm.tgz"
verify "${TMP}/helm.tgz" "${HELM_SHA256}"
tar -xzf "${TMP}/helm.tgz" -C "${TMP}"
install_bin "${TMP}/linux-${ARCH}/helm" helm

echo "OK"
terraform version
kind version
kubectl version --client
helm version
