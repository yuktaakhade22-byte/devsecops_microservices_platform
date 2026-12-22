"""Summarize docs/scans/trivy-{api,auth,worker}.json into trivy-summary.md."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCANS = ROOT / "docs" / "scans"


def count_vulns(data: dict) -> list[dict]:
    vulns: list[dict] = []
    for r in data.get("Results") or []:
        for v in r.get("Vulnerabilities") or []:
            vulns.append(v)
    return vulns


def main() -> None:
    lines = [
        "# Trivy image scan summary",
        "",
        "Scanner: Trivy 0.77.0 (digest-pinned in `config/image-digests.env`).",
        "Filters: `--severity HIGH,CRITICAL`, `--ignore-unfixed`, `--image-src docker`, `--scanners vuln`.",
        "",
    ]
    for name in ("api", "auth", "worker"):
        p = SCANS / f"trivy-{name}.json"
        lines.append(f"## platform-{name}:scan")
        if not p.exists():
            lines.append("- **Report missing** — re-run `bash scripts/capture-evidence.sh` in WSL.")
            lines.append("")
            continue
        vulns = count_vulns(json.loads(p.read_text(encoding="utf-8")))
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
    (SCANS / "trivy-summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    skipped = SCANS / "trivy-skipped.txt"
    if skipped.exists() and all((SCANS / f"trivy-{n}.json").exists() for n in ("api", "auth", "worker")):
        skipped.unlink()
    print("wrote", SCANS / "trivy-summary.md")


if __name__ == "__main__":
    main()