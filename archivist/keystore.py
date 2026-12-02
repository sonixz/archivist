"""Per-user secrets (API keys).

Order of lookup:
1. a private file in the data folder, readable by the user only (0600 in a 0700 folder);
2. the OPENAI_API_KEY (or OPENAI_ADMIN_KEY) environment variable.

The Windows Credential Manager backend of Second Brain GD is not part of Archivist: `_store()` always answers
None, and the functions below are otherwise as they were.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from archivist.paths import Layout

SERVICE = os.environ.get("SBGD_KEYRING_SERVICE", "SecondBrainGD")
ENV_VARS = {"openai": "OPENAI_API_KEY", "openai_admin": "OPENAI_ADMIN_KEY"}


@dataclass
class SecretInfo:
    configured: bool
    source: str          # "keyring" (the OS store) | "file" | "env" | "none"
    backend: str
    hint: str            # last 4 characters only, e.g. "••••a1b2"


def _store():
    """No OS credential store in Archivist (the Windows one stayed with the desktop app): always None, so the
    private file is used, then the environment."""
    return None


# ---------------------------------------------------------------- private file and environment
def _file(layout: Layout, provider: str) -> Path:
    return layout.root / "secrets" / f"{provider}.key"


def _hint(value: str) -> str:
    return "••••" + value[-4:] if len(value) >= 8 else "••••"


def get(layout: Layout, provider: str) -> tuple[str | None, str]:
    store_ = _store()
    if store_ is not None:
        try:
            value = store_.get(SERVICE, provider)
            if value:
                return value, "keyring"
        except OSError:
            pass
    path = _file(layout, provider)
    if path.exists():
        value = path.read_text(encoding="utf-8").strip()
        if value:
            return value, "file"
    env = os.environ.get(ENV_VARS.get(provider, ""), "").strip()
    if env:
        return env, "env"
    return None, "none"


def info(layout: Layout, provider: str) -> SecretInfo:
    value, source = get(layout, provider)
    store_ = _store()
    return SecretInfo(configured=value is not None, source=source,
                      backend=store_.name if store_ is not None else "private file",
                      hint=_hint(value) if value else "")


def store(layout: Layout, provider: str, value: str) -> str:
    """Saves the secret; returns where it went ("keyring" for the OS store, or "file")."""
    value = value.strip()
    if not value:
        raise ValueError("empty secret")
    store_ = _store()
    if store_ is not None:
        try:
            store_.set(SERVICE, provider, value)
            _file(layout, provider).unlink(missing_ok=True)
            return "keyring"
        except OSError:
            pass
    path = _file(layout, provider)
    path.parent.mkdir(parents=True, exist_ok=True)
    if os.name == "posix":
        os.chmod(path.parent, 0o700)
    tmp = path.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(value)
    os.replace(tmp, path)
    return "file"


def delete(layout: Layout, provider: str) -> None:
    store_ = _store()
    if store_ is not None:
        try:
            store_.delete(SERVICE, provider)
        except OSError:
            pass
    _file(layout, provider).unlink(missing_ok=True)
