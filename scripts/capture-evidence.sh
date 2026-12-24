#!/usr/bin/env bash
# Build app images and run Trivy (WSL + Docker). Writes docs/scans/trivy-* and trivy-summary.md.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCANS="$ROOT/docs/scans"
cd "$ROOT"
# shellcheck disable=SC1091
source "$ROOT/config/image-digests.env"
TRIVY="${TRIVY_IMAGE:?}"

mkdir -p "$SCANS"
chmod +x scripts/docker-build.sh
./scripts/docker-build.sh scan

scan_image() {
  local name="$1" tag="$2"
  echo "=== trivy $tag ==="
  docker run --rm \
    -v /var/run/docker.sock:/var/run/docker.sock \
    -v "$SCANS:/out" \
    "$TRIVY" image \
    --scanners vuln --severity HIGH,CRITICAL --ignore-unfixed --image-src docker \
    --format json -o "/out/trivy-${name}.json" \
    "$tag"
  docker run --rm \
    -v /var/run/docker.sock:/var/run/docker.sock \
    -v "$SCANS:/out" \
    "$TRIVY" image \
    --scanners vuln --severity HIGH,CRITICAL --ignore-unfixed --image-src docker \
    --format table -o "/out/trivy-${name}.txt" \
    "$tag"
}

scan_image api "platform-api:scan"
scan_image auth "platform-auth:scan"
scan_image worker "platform-worker:scan"

python3 - "$SCANS" <<'PY'
import json
import sys
from pathlib import Path

scans = Path(sys.argv[1])
lines = [
    "# Trivy image scan summary",
    "",
    "Scanner: Trivy (digest in `config/image-digests.env`).",
    "Filters: HIGH/CRITICAL, ignore-unfixed, docker engine source.",
    "",
]
for name in ("api", "auth", "worker"):
    path = scans / f"trivy-{name}.json"
    lines.append(f"## platform-{name}:scan")
    if not path.exists():
        lines.append("- **Report missing** — re-run `bash scripts/capture-evidence.sh`.")
        lines.append("")
        continue
    vulns = []
    for r in json.loads(path.read_text(encoding="utf-8")).get("Results") or []:
        vulns.extend(r.get("Vulnerabilities") or [])
    lines.append(f"- HIGH/CRITICAL (ignore-unfixed): **{len(vulns)}**")
    if vulns:
        lines.append("| Severity | ID | Package | Installed | Fixed |")
        lines.append("|---|---|---|---|---|")
        for v in vulns[:60]:
            lines.append(
                f"| {v.get('Severity')} | {v.get('VulnerabilityID')} | {v.get('PkgName')} "
                f"| {v.get('InstalledVersion')} | {v.get('FixedVersion') or '-'} |"
            )
    else:
        lines.append("- No HIGH/CRITICAL findings with current filters.")
    lines.append("")
(scans / "trivy-summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("wrote", scans / "trivy-summary.md")
PY

echo "capture-evidence: done"