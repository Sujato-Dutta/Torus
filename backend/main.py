"""HTTP composition root. Run with: python -m uvicorn backend.main:app."""

import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import models
from .adapters import PROVIDERS
from .db import Database
from .service import Service
from .control import Control
from .runtime import Runtime
from .workspace import Workspace
from .routes import register_routes


def create_app(data_dir: Path | None = None, owner_token: str | None = None, *, enable_runtime: bool = True):
    directory = data_dir or Path(os.environ.get("TORUS_DATA_DIR", ".data"))
    service = Service(Database(directory / "torus.sqlite3"))
    runtime = Runtime(service)
    control = Control(service.database)
    workspace = Workspace(service.database)

    @asynccontextmanager
    async def lifespan(app):
        directory.mkdir(parents=True, exist_ok=True)
        service.database.initialize()
        token = owner_token or os.environ.get("TORUS_OWNER_TOKEN")
        if not token:
            token_file = directory / "owner.token"
            if not token_file.exists():
                # Restrictive mode on POSIX; on Windows the enclosing directory ACL applies.
                fd = os.open(token_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(fd, "w") as stream:
                    stream.write(secrets.token_urlsafe(36))
            token = token_file.read_text().strip()
        if len(token) < 32:
            raise RuntimeError("TORUS_OWNER_TOKEN must be at least 32 characters")
        app.state.owner_token = token
        if enable_runtime:
            runtime.start()
        try:
            yield
        finally:
            if enable_runtime:
                runtime.close()

    app = FastAPI(title="Torus Project API", version="0.2.0", lifespan=lifespan,
                  docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None)
    app.state.service = service
    app.state.runtime = runtime
    # Local workstation deployment only. Add explicit trusted hosts before remote hosting.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])
    bearer = HTTPBearer(auto_error=False)

    def actor(request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
        if not credentials:
            raise HTTPException(401, "An owner or scoped agent bearer token is required")
        return service.authenticate(credentials.credentials, request.app.state.owner_token)

    @app.middleware("http")
    async def security_headers(request, call_next):
        # Reject cross-origin writes. The UI and API use the same origin via Vite proxy.
        origin = request.headers.get("origin")
        if origin and origin.rstrip("/") not in ("http://127.0.0.1:5173", "http://localhost:5173",
                                                   "http://127.0.0.1:8000", "http://localhost:8000"):
            return JSONResponse({"detail": "Origin is not allowed"}, status_code=403)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")
        if request.url.path == "/api/docs":
            # FastAPI's Swagger UI loads its pinned assets from this CDN and initializes inline.
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; script-src 'self' https://cdn.jsdelivr.net 'unsafe-inline'; "
                "style-src 'self' https://cdn.jsdelivr.net 'unsafe-inline'; img-src 'self' data:; "
                "connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")
        return response

    @app.get("/api/health")
    def health():
        return {"status": "degraded" if runtime.last_scheduler_error else "ok", "version": "0.2.0",
                "runtime_enabled": enable_runtime, "scheduler_error": runtime.last_scheduler_error or None}

    @app.get("/api/me")
    def me(a=Depends(actor)):
        return a

    @app.get("/api/providers")
    def providers(a=Depends(actor)):
        return PROVIDERS

    @app.get("/api/projects")
    def projects(a=Depends(actor)):
        return service.projects(a)

    @app.post("/api/projects", status_code=201)
    def create_project(data: models.ProjectCreate, a=Depends(actor)):
        return service.create_project(a, data.model_dump())

    @app.get("/api/projects/{pid}")
    def snapshot(pid: str, a=Depends(actor)):
        return service.snapshot(a, pid)

    @app.get("/api/projects/{pid}/audit")
    def audit(pid: str, a=Depends(actor)):
        return JSONResponse(service.snapshot(a, pid), headers={"Content-Disposition": 'attachment; filename="torus-audit.json"'})

    @app.post("/api/projects/{pid}/agents", status_code=201)
    def agent_create(pid: str, data: models.AgentCreate, a=Depends(actor)):
        return service.create_agent(a, pid, data.model_dump())

    @app.post("/api/projects/{pid}/agents/{aid}/revoke")
    def agent_revoke(pid: str, aid: str, a=Depends(actor)):
        return service.revoke_agent(a, pid, aid)

    @app.get("/api/projects/{pid}/tasks")
    def tasks(pid: str, a=Depends(actor)):
        return service.list_tasks(a, pid)

    @app.post("/api/projects/{pid}/tasks", status_code=201)
    def task_create(pid: str, data: models.TaskCreate, a=Depends(actor)):
        return service.create_task(a, pid, data.model_dump(mode="json"))

    @app.post("/api/projects/{pid}/tasks/{tid}/lease")
    def lease(pid: str, tid: str, data: models.LeaseRequest, a=Depends(actor)):
        return service.lease(a, pid, tid, data.model_dump())

    @app.post("/api/projects/{pid}/tasks/{tid}/transition")
    def transition(pid: str, tid: str, data: models.Transition, a=Depends(actor)):
        return service.transition(a, pid, tid, data.model_dump())

    @app.post("/api/projects/{pid}/tasks/{tid}/evidence", status_code=201)
    def evidence(pid: str, tid: str, data: models.EvidenceCreate, a=Depends(actor)):
        return service.add_evidence(a, pid, tid, data.model_dump())

    @app.post("/api/projects/{pid}/artifacts/{aid}/review")
    def evidence_review(pid: str, aid: str, data: models.EvidenceReview, a=Depends(actor)):
        return service.review_evidence(a, pid, aid, data.model_dump())

    @app.post("/api/projects/{pid}/claims", status_code=201)
    def claim(pid: str, data: models.ClaimCreate, a=Depends(actor)):
        return service.create_claim(a, pid, data.model_dump())

    @app.post("/api/projects/{pid}/claims/{cid}/review")
    def claim_review(pid: str, cid: str, data: models.ClaimReview, a=Depends(actor)):
        return service.review_claim(a, pid, cid, data.model_dump())

    @app.post("/api/projects/{pid}/passports")
    def passport(pid: str, data: models.PassportRequest, a=Depends(actor)):
        return service.passport(a, pid, data.model_dump())

    @app.post("/api/projects/{pid}/tasks/{tid}/handoffs", status_code=201)
    def handoff(pid: str, tid: str, data: models.HandoffCreate, a=Depends(actor)):
        return service.create_handoff(a, pid, tid, data.model_dump())

    @app.get("/api/projects/{pid}/handoffs")
    def handoffs(pid: str, a=Depends(actor)):
        return service.handoffs(a, pid)

    @app.post("/api/projects/{pid}/handoffs/{hid}/accept")
    def accept(pid: str, hid: str, a=Depends(actor)):
        return service.accept_handoff(a, pid, hid)

    @app.post("/api/projects/{pid}/tasks/{tid}/spend")
    def spend(pid: str, tid: str, data: models.SpendCreate, a=Depends(actor)):
        return service.spend(a, pid, tid, data.model_dump())

    @app.post("/api/projects/{pid}/memory-check")
    def memory_check(pid: str, a=Depends(actor)):
        return service.memory_check(a, pid)

    register_routes(app, actor, service, control, workspace, runtime)

    dist = Path(__file__).resolve().parents[1] / "frontend" / "dist"
    if dist.is_dir():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

        @app.get("/")
        def index():
            return FileResponse(dist / "index.html")

        @app.get("/torus.svg")
        def icon():
            return FileResponse(dist / "torus.svg")

    return app


app = create_app()
