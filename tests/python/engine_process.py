"""A really started engine for the tests: `python -m archivist` as its own process, on a free local port.

Nothing here imports the engine's routes: the tests talk to the process over HTTP with the standard library, the
way an MCP client and the owner's tools do.
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
OWNER_TOKEN = "test-owner-token-0123456789abcdef"
START_TIMEOUT_S = 30.0
STOP_TIMEOUT_S = 15.0


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def base_env(home: Path) -> dict[str, str]:
    """A clean environment: no model key, no variable of the developer's shell, the checkout on the path."""
    return {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(home), "PYTHONPATH": str(REPO),
            "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUNBUFFERED": "1"}


class Engine:
    """One engine process on its own data folder. `fake_model=True` sets ARCHIVIST_ASSISTANT_PROVIDER=fake; without
    it the engine has no model at all (no key is ever given)."""

    def __init__(self, home: Path, fake_model: bool = True, token: str = OWNER_TOKEN,
                 extra_env: dict[str, str] | None = None) -> None:
        self.home, self.fake_model, self.token = Path(home), fake_model, token
        self.extra_env = dict(extra_env or {})  # e.g. ARCHIVIST_FAKE_TITLES=rename
        self.port = 0
        self.proc: subprocess.Popen | None = None
        self.log_path = self.home.parent / (self.home.name + ".log")

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def start(self) -> "Engine":
        self.port = free_port()
        env = base_env(self.home.parent)
        env.update({"ARCHIVIST_HOME": str(self.home), "ARCHIVIST_PORT": str(self.port),
                    "ARCHIVIST_API_TOKEN": self.token, "ARCHIVIST_BACKUPS": "off"})
        if self.fake_model:
            env["ARCHIVIST_ASSISTANT_PROVIDER"] = "fake"
        env.update(self.extra_env)
        with open(self.log_path, "ab") as log:
            self.proc = subprocess.Popen([sys.executable, "-m", "archivist"], cwd=str(self.home.parent), env=env,
                                         stdout=log, stderr=subprocess.STDOUT)
        deadline = time.monotonic() + START_TIMEOUT_S
        while time.monotonic() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError(f"the engine stopped while starting (exit {self.proc.returncode}):\n{self.log()}")
            try:
                with urllib.request.urlopen(self.url + "/health", timeout=2) as resp:
                    if resp.status == 200:
                        return self
            except OSError:
                time.sleep(0.1)
        self.stop()
        raise RuntimeError(f"the engine did not answer /health within {START_TIMEOUT_S:.0f} s:\n{self.log()}")

    def stop(self) -> int | None:
        if self.proc is None:
            return None
        if self.proc.poll() is None:
            self.proc.terminate()  # SIGTERM to this pid only
            try:
                self.proc.wait(STOP_TIMEOUT_S)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(STOP_TIMEOUT_S)
        code, self.proc = self.proc.returncode, None
        return code

    def log(self) -> str:
        try:
            return self.log_path.read_text(encoding="utf-8", errors="replace")[-4000:]
        except OSError:
            return ""

    # ------------------------------------------------------------------ HTTP
    def request(self, method: str, path: str, body: Any = None, token: str | None = None,
                headers: dict[str, str] | None = None) -> tuple[int, Any, dict[str, str]]:
        """(status, parsed JSON or text, headers). `token` is sent as a bearer token when given."""
        data = None if body is None else json.dumps(body).encode("utf-8")
        h = {"Accept": "application/json, text/event-stream"}
        if data is not None:
            h["Content-Type"] = "application/json"
        if token is not None:
            h["Authorization"] = f"Bearer {token}"
        h.update(headers or {})
        req = urllib.request.Request(self.url + path, data=data, method=method, headers=h)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                status, raw, got = resp.status, resp.read(), dict(resp.headers.items())
        except urllib.error.HTTPError as exc:
            status, raw, got = exc.code, exc.read(), dict(exc.headers.items())
        try:
            parsed: Any = json.loads(raw) if raw else None
        except ValueError:
            parsed = raw.decode("utf-8", "replace")
        return status, parsed, got

    def owner(self, method: str, path: str, body: Any = None) -> Any:
        """A management call with the owner's token; anything but a 2xx fails the test."""
        status, parsed, _ = self.request(method, path, body, token=self.token)
        if not 200 <= status < 300:
            raise AssertionError(f"{method} {path} answered {status}: {parsed}")
        return parsed

    def new_client(self, name: str, level: str = "read", direct: bool = False) -> dict[str, Any]:
        client = self.owner("POST", "/mcp/clients", {"name": name, "level": level})
        if direct:
            self.owner("POST", f"/mcp/clients/{client['id']}/level", {"level": level, "direct": True})
        return client

    def rpc(self, token: str | None, method: str, params: dict[str, Any] | None = None, mid: int = 1
            ) -> tuple[int, Any, dict[str, str]]:
        msg: dict[str, Any] = {"jsonrpc": "2.0", "id": mid, "method": method}
        if params is not None:
            msg["params"] = params
        return self.request("POST", "/mcp", msg, token=token)

    def tool(self, token: str, name: str, **arguments: Any) -> dict[str, Any]:
        """Calls a tool and returns {"isError", "data"} (the tool's JSON text, parsed), or {"error"} for a
        JSON-RPC error."""
        status, parsed, _ = self.rpc(token, "tools/call", {"name": name, "arguments": arguments})
        if status != 200:
            raise AssertionError(f"tools/call {name} answered HTTP {status}: {parsed}")
        if "error" in parsed:
            return {"error": parsed["error"]}
        result = parsed["result"]
        text = result["content"][0]["text"]
        try:
            data = json.loads(text)
        except ValueError:
            data = text
        return {"isError": result["isError"], "data": data}


class EngineCase:
    """Mixin for unittest classes: one engine for the whole class, on a throwaway folder."""

    FAKE_MODEL = True
    EXTRA_ENV: dict[str, str] = {}
    engine: Engine
    _tmp: tempfile.TemporaryDirectory

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory(prefix="archivist-test-")
        cls.engine = Engine(Path(cls._tmp.name) / "brain", fake_model=cls.FAKE_MODEL, extra_env=cls.EXTRA_ENV).start()

    @classmethod
    def tearDownClass(cls) -> None:
        try:
            cls.engine.stop()
        finally:
            cls._tmp.cleanup()
