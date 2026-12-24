# Security scan reports

**Committed evidence:** `pip-audit.txt`, `trivy-{api,auth,worker}.txt`, `trivy-summary.md`. JSON reports are optional and gitignored.

## pip-audit

Run against pinned `requirements.txt`:

```powershell
pip install -r requirements-dev.txt
pip-audit -r requirements.txt -o docs/scans/pip-audit.txt
# Optional local JSON (gitignored): pip-audit -r requirements.txt -f json -o docs/scans/pip-audit.json
```

## Trivy

Use **Trivy 0.59.0 or newer** (fixes [GHSA-xcq4-m2r3-cmrj](https://github.com/aquasecurity/trivy/security/advisories/GHSA-xcq4-m2r3-cmrj) / CVE-2024-35192; openSUSE [openSUSE-SU-2025:0056-1](https://osv.dev/vulnerability/openSUSE-SU-2025:0056-1) documents 0.58.2+).

Scan locally built images with the Docker engine (`--image-src docker`; Trivy 0.77.x rejects `local`):

```powershell
$v = "0.77.0"
docker run --rm aquasec/trivy:$v version
./scripts/docker-build.sh scan
# or single service example:
docker build -f services/Dockerfile --build-arg APP=api-service --build-arg PORT=8000 -t platform-api:scan .
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock aquasec/trivy:$v image --severity HIGH,CRITICAL --ignore-unfixed --image-src docker --format json -o /dev/stdout platform-api:scan > docs/scans/trivy-api.json
```

Repeat for `platform-auth:scan` and `platform-worker:scan` after building those Dockerfiles.

**All three images (WSL):** `bash scripts/capture-evidence.sh` — writes `trivy-{api,auth,worker}.txt` and `trivy-summary.md`. Full JSON reports stay local (`docs/scans/trivy-*.json` is gitignored).