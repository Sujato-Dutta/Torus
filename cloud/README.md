# Local container deployment

Build from the repository root:

```sh
docker build -f cloud/Dockerfile -t torus .
docker volume create torus-data
docker run --name torus --rm -p 127.0.0.1:8000:8000 -v torus-data:/data torus
```

In another terminal, read the generated owner token:

```sh
docker exec torus cat /data/owner.token
```

Open http://127.0.0.1:8000. The image serves the compiled frontend and API from one origin. Dependencies are deliberately unpinned as requested; builds resolve the then-current packages.

This is the application image, separate from the agent runner. It does not receive a Docker daemon socket or host repository mount. For managed runs, the documented setup runs the API directly on the trusted workstation with a local Docker engine. This default application container can serve coordination/MCP clients; managed starts fail closed when no Docker CLI/engine is available.

Build the separate execution image explicitly with `docker build -f cloud/Runner.Dockerfile -t torus-runner:local .`. It supplies Python 3.12, Node 24, Git and pytest. Prepare project-specific dependencies in a reviewed image; runtime containers have no network. See [RUNTIME.md](../docs/RUNTIME.md) for permissions, caps and review behavior.

New record payloads and provider keys are encrypted; protect and separately back up `.data/storage.key` (or the configured external key). Back up the volume using SQLite's backup API while it runs, or stop it before copying the complete volume including WAL files. Legacy rows require the explicit encryption migration. Protect all earlier backups as well.

This release remains for one trusted workstation/owner. Public/team hosting needs user identity, memberships, TLS, rate/request limits, retention controls and enterprise key custody. Both Dockerfiles are implementation artifacts awaiting container build/runtime verification; this pass did not start Docker or provision cloud resources.
