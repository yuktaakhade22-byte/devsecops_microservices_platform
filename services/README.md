# Application services

| Folder | Port | Dockerfile |
|--------|------|------------|
| `auth-service/` | 8001 | multi-stage: install deps → copy app as user `10001` |
| `api-service/` | 8000 | same pattern |
| `worker-service/` | 8002 | same pattern |

Build from repo root:

```bash
./scripts/docker-build.sh
```

Each Dockerfile uses two stages (`deps` + runtime) and one `PYTHON_IMAGE` arg (default digest in `config/image-digests.env`).