"""Process entry point for the local API: `archivist serve`, `python -m archivist` or `python -m archivist.api.server`
(the manager starts each Brain's engine with the last one).

Configuration comes from the environment only (archivist.config; the variables are in .env.example). A missing or
invalid value stops the start with one line that names the variable.

Lifecycle:
- reads the configuration, makes the data folder, applies the pending migrations;
- binds a loopback address only (127.0.0.1 by default);
- writes runtime/server.json once listening;
- stops on POST /system/shutdown or on SIGTERM/SIGINT;
- removes runtime/server.json and records 'stopped' on the way out.
"""
from __future__ import annotations

import json
import os
import signal
import sys

import uvicorn

from archivist import VERSION, config, database, keystore
from archivist.api.app import create_app
from archivist.events import utc_now
from archivist.state import atomic_write_json
from archivist.paths import Layout


def _record(layout: Layout, stage: str, event_status: str, message: str, service: dict | None = None) -> None:
    try:
        with database.session(layout.database) as conn:
            database.record_event(conn, {"timestamp": utc_now(), "run_id": None, "component": "api",
                                         "stage": stage, "status": event_status, "message": message})
            if service:
                database.upsert_service_status(conn, "api", **service)
    except Exception as exc:  # never crash the server because history failed
        print(f"[server] could not record event: {exc}", file=sys.stderr, flush=True)


def prepare(layout: Layout) -> dict:
    """What the desktop app's installer did before starting the server: the folders (the runtime one private), the
    pending migrations, the date of the first start."""
    for d in layout.directories():
        d.mkdir(parents=True, exist_ok=True)
    if os.name == "posix":
        os.chmod(layout.runtime, 0o700)
    result = database.migrate(layout.database)
    with database.session(layout.database) as conn:
        if database.get_setting(conn, "installed_at") is None:
            database.set_setting(conn, "installed_at", utc_now())
    return result


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    if argv:
        print("archivist serve takes no argument: the engine is configured by ARCHIVIST_* environment variables "
              "(see .env.example)", file=sys.stderr)
        return 2
    try:
        cfg = config.load()
    except config.ConfigError as exc:
        for problem in exc.problems:
            print(f"archivist: {problem}", file=sys.stderr)
        return 2
    token = cfg.token
    args = cfg  # the names the body below was written with: args.port, args.instance_id
    layout = Layout(cfg.home)
    try:
        migrated = prepare(layout)
    except (OSError, database.MigrationError) as exc:
        print(f"archivist: cannot open the data folder {layout.root} (ARCHIVIST_HOME): {exc}", file=sys.stderr)
        return 3
    print(f"archivist {VERSION}: data folder {layout.root}, schema version {migrated['schema_version']}, "
          f"listening on http://{_netloc(cfg.host, cfg.port)}, model key: {keystore.words(layout)}", file=sys.stderr, flush=True)
    server_box: dict[str, uvicorn.Server] = {}
    stop_reason = {"why": "signal"}

    def request_shutdown(why: str = "shutdown request") -> None:
        stop_reason["why"] = why
        srv = server_box.get("srv")
        if srv is not None:
            srv.should_exit = True

    def on_started() -> None:
        atomic_write_json(layout.server_file, {
            "pid": os.getpid(), "port": args.port, "instance_id": args.instance_id,
            "started_at": utc_now(),
        })
        _record(layout, "start", "ok", f"API started on {_netloc(cfg.host, args.port)} (pid {os.getpid()})",
                service={"status": "running", "pid": os.getpid(), "port": args.port, "started_at": utc_now(),
                         "message": None})

    app = create_app(layout, token, args.instance_id, args.port, request_shutdown=request_shutdown,
                     on_started=on_started, host=cfg.host)

    server = uvicorn.Server(uvicorn.Config(app, host=cfg.host, port=args.port, log_level="info", access_log=False,
                                           lifespan="on", timeout_graceful_shutdown=3))
    server_box["srv"] = server

    # uvicorn shuts down on SIGTERM, then raises the signal again with the handler it found here. Python's default
    # one ends the process at once, before the `finally` below: server.json stayed behind and the service was
    # still recorded as running. With this handler the second SIGTERM becomes a normal exit.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    try:
        server.run()
    finally:
        _record(layout, "stop", "ok", f"API stopped ({stop_reason['why']})",
                service={"status": "stopped", "last_check_at": utc_now(), "message": stop_reason["why"]})
        try:
            info = json.loads(layout.server_file.read_text(encoding="utf-8"))
            if info.get("pid") == os.getpid():
                layout.server_file.unlink()
        except (OSError, ValueError):
            pass
        try:
            if layout.token_file.read_text(encoding="utf-8").strip() == token:
                layout.token_file.unlink()  # the token dies with the server
        except OSError:
            pass
    return 0


def _netloc(host: str, port: int) -> str:
    return f"[{host}]:{port}" if ":" in host else f"{host}:{port}"


if __name__ == "__main__":
    sys.exit(main())
