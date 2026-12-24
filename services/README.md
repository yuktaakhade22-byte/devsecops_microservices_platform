# Application services

| Directory | Port | Image tag |
|-----------|------|-----------|
| `auth-service/` | 8001 | `platform-auth:*` |
| `api-service/` | 8000 | `platform-api:*` |
| `worker-service/` | 8002 | `platform-worker:*` |

Each folder has only `main.py`. Shared code lives in `shared/`. Build all images with:

```bash
./scripts/docker-build.sh        # tags :local
./scripts/docker-build.sh scan   # tags :scan (Trivy evidence)
```

Uses one `services/Dockerfile`; the Python base is digest-pinned in `config/image-digests.env`.