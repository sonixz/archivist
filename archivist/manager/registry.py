"""The manager home on disk: the list of projects and the private files that go with it. Stdlib only.

    <home>/manager/projects.json        the registry (0600)
    <home>/manager/tokens/<slug>.token  the owner token of a running engine (0600 in a 0700 folder)
    <home>/manager/logs/<slug>.log      what the engine of that project printed
    <home>/manager/panel.json           what the panel remembers from one opening to the next (the theme)
    <home>/brains/<slug>/               the data folder of a Brain created here
    <home>/data/second_brain.sqlite3    a single Brain from before the manager: adopted in place, never moved

The home is the engine's data home: ARCHIVIST_HOME, else $XDG_DATA_HOME/archivist, else ~/.local/share/archivist.
"""
from __future__ import annotations

import json
import os
import re
import socket
import tempfile
import unicodedata
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterator

try:  # a lock between a panel and a command that change the registry at the same moment
    import fcntl
except ImportError:  # not on this platform: the last writer wins
    fcntl = None  # type: ignore[assignment]

FIRST_PORT = 8765   # the engine's own default; each new project takes the next free one from here
PORT_SPAN = 400
LOOPBACK = "127.0.0.1"  # the only address an engine started here binds; there is no setting for it


class ManagerError(Exception):
    """Something the person can read and act on: one sentence, no traceback needed."""


@dataclass
class Project:
    slug: str
    name: str
    folder: str                     # the Brain's data folder (the engine's ARCHIVIST_HOME)
    port: int
    created_at: str
    adopted: bool = False           # an existing Brain taken where it was
    pid: int | None = None          # the engine process, when the manager started one
    pid_started: float | None = None  # that process's start mark (engines.process_mark): a pid alone can be reused
    instance_id: str | None = None  # what GET /health must answer for this to be our engine
    started_at: float | None = None
    last_error: str | None = None   # why the last start failed
    last_note: str | None = None    # what was found out about a stale entry (an engine gone on its own)
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def url(self) -> str:
        return f"http://{LOOPBACK}:{self.port}"

    @property
    def mcp_url(self) -> str:
        return self.url + "/mcp"


def slugify(name: str) -> str:
    """A folder-safe name: lowercase ASCII letters, digits and dashes."""
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")[:40].strip("-")


def port_is_free(port: int) -> bool:
    """Whether nothing listens on 127.0.0.1:<port> right now."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((LOOPBACK, port))
        except OSError:
            return False
    return True


class Registry:
    def __init__(self, home: Path) -> None:
        self.home = Path(home)
        self.dir = self.home / "manager"
        self.file = self.dir / "projects.json"
        self.tokens = self.dir / "tokens"
        self.logs = self.dir / "logs"
        self.brains = self.home / "brains"

    # ------------------------------------------------------------------ folders
    def prepare(self) -> None:
        """Makes the manager's folders, private to the user. An existing home keeps its own mode."""
        if not self.home.exists():
            self.home.mkdir(parents=True, mode=0o700)
        for d in (self.dir, self.tokens, self.logs):
            d.mkdir(exist_ok=True, mode=0o700)
            if os.name == "posix":
                os.chmod(d, 0o700)
        self.brains.mkdir(exist_ok=True, mode=0o700)

    # ------------------------------------------------------------------ the list
    def load(self) -> list[Project]:
        try:
            raw = json.loads(self.file.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return []
        except (OSError, ValueError) as exc:
            raise ManagerError(f"the list of projects cannot be read ({self.file}): {exc}") from exc
        known = set(Project.__dataclass_fields__)
        out = []
        for p in raw.get("projects", []):
            fields = {k: v for k, v in p.items() if k in known}
            fields.setdefault("extra", {}).update({k: v for k, v in p.items() if k not in known})
            out.append(Project(**fields))
        return out

    def save(self, projects: list[Project]) -> None:
        self.prepare()
        rows = []
        for p in projects:
            row = asdict(p)
            row.update(row.pop("extra") or {})
            rows.append(row)
        _write_private(self.file, json.dumps({"version": 1, "projects": rows}, indent=2, ensure_ascii=False) + "\n")

    @contextmanager
    def changing(self) -> Iterator[list[Project]]:
        """Read, change, write, under a lock: `with registry.changing() as projects: ...`."""
        self.prepare()
        lock = open(self.dir / ".lock", "a+")
        try:
            if fcntl is not None:
                fcntl.flock(lock, fcntl.LOCK_EX)
            projects = self.load()
            yield projects
            self.save(projects)
        finally:
            lock.close()

    def update(self, slug: str, **values: Any) -> Project | None:
        with self.changing() as projects:
            for p in projects:
                if p.slug == slug:
                    for k, v in values.items():
                        setattr(p, k, v)
                    return p
        return None

    def free_port(self, projects: list[Project]) -> int:
        taken = {p.port for p in projects}
        for port in range(FIRST_PORT, FIRST_PORT + PORT_SPAN):
            if port not in taken and port_is_free(port):
                return port
        raise ManagerError(f"no free port from {FIRST_PORT} to {FIRST_PORT + PORT_SPAN - 1} on {LOOPBACK}")

    # ------------------------------------------------------------------ private files
    def token_file(self, slug: str) -> Path:
        return self.tokens / f"{slug}.token"

    def log_file(self, slug: str) -> Path:
        return self.logs / f"{slug}.log"

    def write_token(self, slug: str, token: str) -> None:
        self.prepare()
        _write_private(self.token_file(slug), token)

    def read_token(self, slug: str) -> str | None:
        try:
            return self.token_file(slug).read_text(encoding="utf-8").strip() or None
        except OSError:
            return None

    def drop_token(self, slug: str) -> None:
        self.token_file(slug).unlink(missing_ok=True)

    # ------------------------------------------------------------------ what the panel remembers
    def preferences(self) -> dict[str, Any]:
        """Reading creates nothing; a file that cannot be read is no preference at all."""
        try:
            out = json.loads((self.dir / "panel.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return out if isinstance(out, dict) else {}

    def set_preference(self, name: str, value: Any) -> None:
        self.prepare()
        _write_private(self.dir / "panel.json", json.dumps({**self.preferences(), name: value}, indent=2) + "\n")


def _write_private(path: Path, text: str) -> None:
    """Writes a file only the user can read (0600), in one step: a reader sees the old content or the new."""
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=path.name + ".")  # mkstemp makes it 0600
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
