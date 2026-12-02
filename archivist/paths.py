"""Data directory layout. Stdlib only.

User data never lives inside the repository. The default location follows the
XDG convention and can be overridden with ``ARCHIVIST_HOME`` (``SBGD_HOME`` is still read).
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from archivist import env

# Archivist's own folder: it never opens the desktop app's folder (second-brain-gd) unless ARCHIVIST_HOME says so.
APP_DIR_LINUX = "archivist"

# The schema travels inside the package (package data), so an installed engine finds it without a checkout.
MIGRATIONS_DIR = Path(__file__).resolve().parent / "database" / "migrations"


def default_data_dir() -> Path:
    override = env.get("HOME")
    if override:
        return Path(override).expanduser().resolve()
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / APP_DIR_LINUX


@dataclass(frozen=True)
class Layout:
    root: Path

    @property
    def data(self) -> Path:
        return self.root / "data"

    @property
    def database(self) -> Path:
        return self.data / "second_brain.sqlite3"

    @property
    def notes(self) -> Path:
        # Reserved for Loop 1+ (knowledge items). Created empty now.
        return self.data / "notes"

    @property
    def logs(self) -> Path:
        return self.root / "logs"

    @property
    def runtime(self) -> Path:
        """Short-lived files: events stream, API token, server pid. Private."""
        return self.root / "runtime"

    @property
    def config_file(self) -> Path:
        return self.root / "config.json"

    @property
    def server_file(self) -> Path:
        return self.runtime / "server.json"

    @property
    def token_file(self) -> Path:
        return self.runtime / "api_token"

    @property
    def originals(self) -> Path:
        return self.root / "originals"

    def directories(self) -> list[Path]:
        return [self.root, self.data, self.notes, self.logs, self.runtime, self.originals]
