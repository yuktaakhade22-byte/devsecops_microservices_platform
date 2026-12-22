# Phase 1 — scan findings (local)

Date: 2026-12-22

## pip-audit (`requirements.txt` runtime)

**Ran 2026-12-22:** `pip-audit -r requirements.txt` → **No known vulnerabilities found** (exit 0). Reports: `pip-audit.txt`, `pip-audit.json`.

Earlier runs had reported transitive **starlette** advisories requiring 1.x (incompatible with FastAPI 0.168.x). Current advisory data for the pinned runtime set reports clean; re-check on every CI run.

## Trivy 0.77.0 (HIGH, CRITICAL, including unfixed)

- Tool image: `aquasec/trivy@sha256:2549d88efbca87517ad102cbd43e741624b5ecd04cb86fa17798774f5a80844c`
- Image scans run from `docker save` tars (no Docker socket mount into Trivy).
- **Not run locally this Phase 1 session:** Docker Engine did not respond (no WSL2 Ubuntu distro; Docker Desktop hung). CI is configured to scan and upload artifacts even on failure.

## Fixes applied in Phase 1

- Split runtime vs test dependencies (smaller images).
- Multi-stage Dockerfiles: non-root UID 10001, HEALTHCHECK, digest-pinned base.
- App containers started with `--read-only`, `--cap-drop ALL`, `no-new-privileges`, tmpfs `/tmp`.
- CI: tests, pip-audit, secret scan, terraform fmt/validate, helm lint hook, config scan, smoke test, image Trivy.
