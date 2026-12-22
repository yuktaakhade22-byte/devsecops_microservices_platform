# Security scan reports

## pip-audit

Run against pinned `requirements.txt`:

```powershell
pip install -r requirements-dev.txt
pip-audit -r requirements.txt -o docs/scans/pip-audit.txt
pip-audit -r requirements.txt -f json -o docs/scans/pip-audit.json
```

## Trivy

Use **Trivy 0.59.0 or newer** (fixes [GHSA-xcq4-m2r3-cmrj](https://github.com/aquasecurity/trivy/security/advisories/GHSA-xcq4-m2r3-cmrj) / CVE-2024-35192; openSUSE [openSUSE-SU-2025:0056-1](https://osv.dev/vulnerability/openSUSE-SU-2025:0056-1) documents 0.58.2+).

Scan locally built images only (`--image-src local`) to avoid registry credential risks:

```powershell
$v = "0.59.0"
docker run --rm aquasec/trivy:$v version
docker build -f services/api-service/Dockerfile -t platform-api:scan .
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock aquasec/trivy:$v image --severity HIGH,CRITICAL --ignore-unfixed --image-src local --format json -o /dev/stdout platform-api:scan > docs/scans/trivy-api.json
```

Repeat for `platform-auth:scan` and `platform-worker:scan` after building those Dockerfiles.