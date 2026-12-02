"""The engine processes: start one detached, tell its state without trusting what was written, stop it by its pid.

States of a project:
- running   our process is alive and GET /health answers with the instance id given at its start;
- busy      our process is alive and accepts the connection, but does not answer in time (it is filing);
- starting  our process is alive and does not listen yet, within the start delay;
- stopped   no process of ours (one that ended without being stopped from here is said in `note`);
- failed    the last start did not succeed, or the process is alive and the port is not ours; `reason` says why.
"""
from __future__ import annotations

import os
import secrets
import signal
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any, Mapping

import psutil

from archivist.manager.client import EngineClient, EngineError
from archivist.manager.registry import LOOPBACK, ManagerError, Project, Registry, port_is_free

START_TIMEOUT_S = 30.0
STOP_TIMEOUT_S = 20.0
HEALTH_TIMEOUT_S = 1.5
LOG_MAX_BYTES = 1_000_000
ENGINE_MODULE = "archivist.api.server"
# Set by the manager for each engine; whatever the shell held under these names (or their SBGD_ form) is dropped.
OWN_VARIABLES = ("HOST", "PORT", "HOME", "API_TOKEN", "INSTANCE_ID")

# The engines this very process started: kept so that one that ends is reaped and does not linger as a zombie.
_children: dict[int, subprocess.Popen] = {}


def process_mark(pid: int) -> float | None:
    """What tells one process from another that later gets the same pid: its start, in clock ticks since boot
    (field 22 of /proc/<pid>/stat) where that file exists, else the start time psutil computes. The ticks never
    change; the computed time moves when the machine's clock is corrected, which happens under WSL."""
    try:
        with open(f"/proc/{pid}/stat", "rb") as f:
            return float(f.read().rsplit(b")", 1)[1].split()[19])
    except (OSError, IndexError, ValueError):
        pass
    if os.path.isdir("/proc/self"):
        return None  # /proc is there and the pid is not: no such process
    try:
        return psutil.Process(pid).create_time()
    except psutil.Error:
        return None


def alive(pid: int | None, started: float | None) -> bool:
    """Whether `pid` is still the process that was started: a pid alone can have been given to another program."""
    if not pid:
        return False
    child = _children.get(pid)
    if child is not None and child.poll() is not None:
        _children.pop(pid, None)
        return False
    try:
        proc = psutil.Process(pid)
        if proc.status() == psutil.STATUS_ZOMBIE:
            return False
        mark = process_mark(pid)
        return mark is not None and (started is None or abs(mark - started) < 1.0)
    except psutil.Error:
        return False


def memory_bytes(pid: int | None) -> int | None:
    try:
        return psutil.Process(pid).memory_info().rss if pid else None
    except psutil.Error:
        return None


def engine_environment(project: Project, token: str, instance_id: str, environ: Mapping[str, str]) -> dict[str, str]:
    """The environment of one engine: the caller's (the model key, the fake provider, the path), minus the five
    variables the manager decides. The address is always the loopback one."""
    env = {k: v for k, v in environ.items()
           if not any(k == prefix + name for prefix in ("ARCHIVIST_", "SBGD_") for name in OWN_VARIABLES)}
    env.update({"ARCHIVIST_HOME": project.folder, "ARCHIVIST_HOST": LOOPBACK, "ARCHIVIST_PORT": str(project.port),
                "ARCHIVIST_API_TOKEN": token, "ARCHIVIST_INSTANCE_ID": instance_id, "PYTHONUNBUFFERED": "1"})
    return env


def state(registry: Registry, project: Project, timeout: float = HEALTH_TIMEOUT_S) -> dict[str, Any]:
    """The state of one project, checked now: the process by its pid and start time, the port by GET /health."""
    out: dict[str, Any] = {"state": "stopped", "reason": None, "note": None, "pid": None, "uptime_s": None,
                           "memory_bytes": None}
    if not alive(project.pid, project.pid_started):
        if project.pid:  # written as running, and gone: the entry is stale, say it and forget the pid
            note = (f"its engine (pid {project.pid}) is gone and was not stopped from here"
                    + _last_words(registry, project.slug))
            registry.update(project.slug, pid=None, pid_started=None, instance_id=None, started_at=None, last_note=note)
            registry.drop_token(project.slug)
            project.pid, project.last_note = None, note
        out["note"] = project.last_note
        if project.last_error:
            out.update(state="failed", reason=project.last_error)
        elif not port_is_free(project.port):
            out["note"] = (out["note"] + "; " if out["note"] else "") + \
                f"port {project.port} is used by another program: this Brain cannot start until it is free"
        return out
    out.update(pid=project.pid, memory_bytes=memory_bytes(project.pid))
    try:
        health = EngineClient(project.url, None, timeout).health()
    except EngineError as exc:
        if exc.kind == "timeout":
            out.update(state="busy", note="alive, not answering in time: the archivist is probably filing")
        elif exc.kind == "refused" and project.started_at and time.time() - project.started_at < START_TIMEOUT_S:
            out.update(state="starting")
        elif exc.kind == "refused":
            out.update(state="failed", reason=f"the engine (pid {project.pid}) is alive but nothing listens on port {project.port}")
        else:
            out.update(state="failed", reason=f"port {project.port} answers, but not as this Brain's engine: {exc}")
        return out
    if health.get("instance_id") != project.instance_id:
        out.update(state="failed", reason=f"port {project.port} is answered by another Archivist engine, not this Brain's")
        return out
    out.update(state="running", uptime_s=health.get("uptime_s"), version=health.get("version"))
    return out


def start(registry: Registry, project: Project, environ: Mapping[str, str], wait: bool = True) -> dict[str, Any]:
    """Starts the engine of a project as a process of its own, which keeps running when the caller ends. A new
    owner token is made at each start and written where only the user can read it. Returns the state."""
    if alive(project.pid, project.pid_started):
        return state(registry, project)
    if not port_is_free(project.port):
        reason = (f"port {project.port} is used by another program; stop it, or give this Brain another port "
                  f"(archivist projects start {project.slug} --new-port)")
        registry.update(project.slug, last_error=reason)
        raise ManagerError(reason)
    folder = Path(project.folder)
    folder.mkdir(parents=True, exist_ok=True)
    token, instance_id = secrets.token_hex(32), uuid.uuid4().hex
    registry.write_token(project.slug, token)
    log_path = registry.log_file(project.slug)
    _rotate(log_path)
    fd = os.open(log_path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "ab") as log:
        log.write(f"--- start {time.strftime('%Y-%m-%dT%H:%M:%S%z')} port {project.port}\n".encode())
        log.flush()
        proc = subprocess.Popen([sys.executable, "-m", ENGINE_MODULE], cwd=str(folder),
                                env=engine_environment(project, token, instance_id, environ),
                                stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                start_new_session=True)  # its own session: it outlives the panel and its terminal
    _children[proc.pid] = proc
    created = process_mark(proc.pid)
    registry.update(project.slug, pid=proc.pid, pid_started=created, instance_id=instance_id, started_at=time.time(),
                    last_error=None, last_note=None)
    project.pid, project.pid_started, project.instance_id = proc.pid, created, instance_id
    project.started_at, project.last_error = time.time(), None
    if not wait:
        return state(registry, project)
    deadline = time.monotonic() + START_TIMEOUT_S
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            _children.pop(proc.pid, None)
            reason = f"the engine stopped while starting (exit {proc.returncode})" + _last_words(registry, project.slug)
            registry.update(project.slug, pid=None, pid_started=None, instance_id=None, started_at=None, last_error=reason,
                            last_note=None)
            registry.drop_token(project.slug)
            raise ManagerError(reason)
        try:  # asked directly: state() would also tidy the registry, which is this function's job while it starts
            if EngineClient(project.url, None, 1.0).health().get("instance_id") == instance_id:
                return state(registry, project)
        except EngineError as exc:
            if exc.kind == "timeout":
                return state(registry, project)
        time.sleep(0.1)
    reason = f"the engine did not answer on port {project.port} within {START_TIMEOUT_S:.0f} s" + _last_words(registry, project.slug)
    _terminate(proc.pid, created)
    registry.update(project.slug, pid=None, pid_started=None, instance_id=None, started_at=None, last_error=reason)
    registry.drop_token(project.slug)
    raise ManagerError(reason)


def stop(registry: Registry, project: Project) -> dict[str, Any]:
    """Ends the engine of a project: SIGTERM to its pid, a bounded wait, SIGKILL to the same pid as a last resort.
    Returns {"stopped": bool, "forced": bool, "pid"}; a project with no process of ours is left as it is."""
    pid, started = project.pid, project.pid_started
    was_alive = alive(pid, started)
    forced = _terminate(pid, started) if was_alive else False
    registry.update(project.slug, pid=None, pid_started=None, instance_id=None, started_at=None, last_error=None,
                    last_note=None)
    registry.drop_token(project.slug)
    return {"stopped": was_alive, "forced": forced, "pid": pid if was_alive else None}


def _terminate(pid: int | None, started: float | None) -> bool:
    """SIGTERM to this pid only, then SIGKILL if it is still there after the delay. True when it had to be forced."""
    if not alive(pid, started):
        return False
    try:
        os.kill(pid, signal.SIGTERM)
    except OSError:
        return False
    deadline = time.monotonic() + STOP_TIMEOUT_S
    while time.monotonic() < deadline:
        if not alive(pid, started):
            return False
        time.sleep(0.05)
    try:
        os.kill(pid, signal.SIGKILL)
    except OSError:
        return False
    for _ in range(100):
        if not alive(pid, started):
            break
        time.sleep(0.05)
    return True


def _rotate(path: Path) -> None:
    try:
        if path.stat().st_size > LOG_MAX_BYTES:
            os.replace(path, path.with_suffix(".log.1"))
    except OSError:
        pass


def log_tail(registry: Registry, slug: str, lines: int = 20) -> list[str]:
    """The last lines the engine printed since its last start."""
    try:
        with open(registry.log_file(slug), "rb") as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - 16_000))
            text = f.read().decode("utf-8", "replace")
    except OSError:
        return []
    text = text.rsplit("--- start ", 1)[-1]
    return [ln for ln in text.splitlines()[1:] if ln.strip()][-lines:]


def _last_words(registry: Registry, slug: str) -> str:
    """The reason an engine gave on its way out: its own `archivist: ...` lines, else its last line."""
    tail = log_tail(registry, slug)
    own = [ln for ln in tail if ln.startswith("archivist: ")]
    said = "; ".join(ln[len("archivist: "):] for ln in own[-3:]) if own else (tail[-1] if tail else "")
    return f": {said[:400]}" if said else ""
