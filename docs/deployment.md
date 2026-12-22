# Local container deployment

The image serves a built-in, reproducible **synthetic-only** sample with
two 24-frame experiments (normal and deliberately strict tracking gates).
It includes the standard-library dashboard/API, not the optional media
toolchain. No credentials or external datasets are required.

Prerequisites: Docker Engine with Docker Compose v2, Internet access on
the initial build for the Python base image, and a free local port 8765.

```sh
docker compose up --build -d
docker compose ps
python scripts/container_smoke.py
docker compose down
```

Visit http://127.0.0.1:8765/ while running. The smoke checks health, both
run records, their frame evidence, dashboard HTML, Host validation and
write rejection. Inspect the runtime controls with
`docker compose exec dashboard id` and `docker compose config`.

The container uses a non-root numeric UID, read-only root filesystem,
dropped capabilities, no-new-privileges, process and memory limits.
Only host loopback is published; the API binds all container interfaces
only with the explicit `--container` switch, and retains exact Host
validation. Do not use that switch directly on a shared host or publish
a port to all interfaces. On a shared Docker network other containers may
reach the API; this is not authentication or a production deployment.
Use only trusted offline data. The base image tag is not digest-pinned.
For regular host execution, omit `--container`; the original loopback
binding is unchanged.
