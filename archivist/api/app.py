from __future__ import annotations

import platform
import secrets
import sys
import time
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator, Callable

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from archivist import VERSION, database, env
from archivist.api.brain_routes import make_router
from archivist.api.pack_routes import make_router as make_pack_router
from archivist.brain import meaning
from archivist.brain.seed import seed_for_app
from archivist.assistant.llm import make_client
from archivist import keystore as key_store
from archivist.api.key_routes import make_router as make_key_router
from archivist.assistant.routes import make_router as make_assistant_router
from archivist.sources.routes import make_router as make_sources_router
from archivist.events import utc_now
from archivist.monitoring.metrics import ProcessSampler, StorageScanner, system_snapshot
from archivist.paths import Layout


def create_app(layout: Layout, token: str, instance_id: str, port: int,
               request_shutdown: Callable[[], None] | None = None,
               on_started: Callable[[], None] | None = None, host: str = "127.0.0.1") -> FastAPI:
    if len(token) < 16:
        raise ValueError("API token too short")
    started_monotonic = time.monotonic()
    started_at = utc_now()
    sampler = ProcessSampler()
    storage = StorageScanner(layout)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        with database.session(layout.database) as conn:
            seed_for_app(conn)
            from archivist.mcp import calls
            from archivist.sources import originals

            calls.prune(conn)  # the calls older than what this Brain keeps
            purged = originals.purge_orphans(conn)
            if purged["sources"]:
                database.record_event(conn, {"timestamp": utc_now(), "component": "sources", "stage": "cleanup", "status": "ok",
                                             "message": f"Removed {purged['sources']} document(s) left by deleted items "
                                                        f"({purged['files']} original file(s))", "details": purged})
        worker = meaning.Worker(layout.database, client_or_none)
        worker.start()
        app.state.meaning_worker = worker
        from archivist import backups

        backup_worker = backups.Worker(layout)  # the automatic backup (Loop 29), a minute after start
        if env.get("BACKUPS") != "off":
            backup_worker.start()
        app.state.backup_worker = backup_worker
        file_inbox_soon("start")
        if on_started is not None:
            on_started()
        try:
            yield
        finally:
            worker.stop()
            backup_worker.stop()

    def client_or_none():
        key, _ = key_store.get(layout, "openai")
        try:
            return make_client(key)
        except PermissionError:
            return None

    def file_inbox_soon(why: str) -> None:
        """What was proposed while no model was available is filed once one is: when the engine starts and when a
        key is saved. In a thread (the start never waits for it), a bounded number of items each time
        (proposals.INBOX_PER_START), journaled like any filing."""
        import threading

        from archivist.mcp import proposals

        def go() -> None:
            try:
                llm = client_or_none()
                if llm is None:
                    return
                taken = proposals.file_inbox(layout.database, llm, database.connect)
                if taken:
                    with database.session(layout.database) as conn:
                        left = len(proposals.waiting_in_inbox(conn, 10_000)) - taken
                        database.record_event(conn, {
                            "timestamp": utc_now(), "component": "archivist", "stage": "inbox", "status": "ok",
                            "message": f"Filing {taken} item(s) left in the Inbox ({why})"
                                       + (f"; {left} more wait for the next start" if left > 0 else ""),
                            "details": {"taken": taken, "left": max(0, left), "why": why,
                                        "limit": proposals.INBOX_PER_START}})
            except Exception as exc:  # never a reason to stop the engine
                print(f"[archivist] could not file the Inbox: {exc}", file=sys.stderr, flush=True)
        threading.Thread(target=go, daemon=True, name="archivist-inbox").start()

    app = FastAPI(title="Archivist", version=VERSION, docs_url=None, redoc_url=None,
                  openapi_url=None, lifespan=lifespan)

    @app.exception_handler(RequestValidationError)
    async def refused_body(_request: Request, exc: RequestValidationError) -> JSONResponse:
        """What is wrong and where, without the value: the framework's own answer repeats it, a key or a private
        text included."""
        return JSONResponse(status_code=422, content={"detail": [{k: e[k] for k in ("type", "loc", "msg")} for e in exc.errors()]})

    @app.middleware("http")
    async def poke_meaning(request: Request, call_next):
        response = await call_next(request)
        if request.method in ("POST", "PATCH", "PUT", "DELETE") and response.status_code < 400 and \
                request.url.path.startswith(("/brain", "/assistant", "/sources")):
            meaning.poke()  # new or changed notes get embedded within seconds
        return response

    def require_token(request: Request) -> None:
        header = request.headers.get("authorization", "")
        scheme, _, given = header.partition(" ")
        if scheme.lower() != "bearer" or not secrets.compare_digest(given.strip(), token):
            raise HTTPException(status_code=401, detail="missing or invalid local API token",
                                headers={"WWW-Authenticate": "Bearer"})

    def db_check() -> tuple[str, int]:
        try:
            with database.session(layout.database) as conn:
                conn.execute("SELECT 1").fetchone()
                version = conn.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0] or 0
                database.upsert_service_status(conn, "api", status="running", last_check_at=utc_now())
            return "ok", version
        except Exception:
            return "error", 0

    @app.get("/health")
    def health() -> dict[str, Any]:
        # Public on purpose: tells nothing private, lets the UI detect the service.
        db_status, _ = db_check()
        return {
            "status": "ok" if db_status == "ok" else "degraded",
            "database": db_status,
            "version": VERSION,
            "instance_id": instance_id,
            "uptime_s": round(time.monotonic() - started_monotonic, 1),
            "time": utc_now(),
        }

    @app.get("/system/status", dependencies=[Depends(require_token)])
    def system_status() -> dict[str, Any]:
        db_status, schema_version = db_check()
        with database.session(layout.database) as conn:
            services = database.service_statuses(conn)
            installed_at = database.get_setting(conn, "installed_at")
        return {
            "version": VERSION,
            "time": utc_now(),
            "api": {"host": host, "port": port, "started_at": started_at,
                    "uptime_s": round(time.monotonic() - started_monotonic, 1)},
            "process": sampler.snapshot(),
            "system": system_snapshot(),
            "python": {"version": platform.python_version(), "executable": sys.executable,
                       "prefix": sys.prefix, "base_prefix": sys.base_prefix,
                       "in_venv": sys.prefix != sys.base_prefix, "implementation": sys.implementation.name},
            "platform": {"system": platform.system(), "release": platform.release(), "machine": platform.machine()},
            "database": {"status": db_status, "path": str(layout.database), "schema_version": schema_version,
                         "installed_at": installed_at},
            "services": services,
        }

    @app.get("/system/storage", dependencies=[Depends(require_token)])
    def system_storage() -> dict[str, Any]:
        return storage.scan()

    @app.get("/system/events", dependencies=[Depends(require_token)])
    def system_events(limit: int = Query(50, ge=1, le=500)) -> dict[str, Any]:
        with database.session(layout.database) as conn:
            return {"events": database.recent_events(conn, limit)}

    @app.post("/system/shutdown", dependencies=[Depends(require_token)])
    def shutdown() -> dict[str, Any]:
        if request_shutdown is None:
            raise HTTPException(status_code=501, detail="shutdown not available")
        request_shutdown()
        return {"status": "stopping"}

    app.include_router(make_router(layout, require_token))
    app.include_router(make_key_router(layout, require_token, on_key_saved=lambda: file_inbox_soon("key saved")))
    app.include_router(make_assistant_router(layout, require_token))
    app.include_router(make_sources_router(layout, require_token))
    app.include_router(make_pack_router(layout, require_token, client_or_none))
    from archivist.api.backup_routes import make_router as make_backup_router

    app.include_router(make_backup_router(layout, require_token))
    from archivist.api.mcp_routes import make_router as make_mcp_router

    app.include_router(make_mcp_router(layout, require_token))
    return app
