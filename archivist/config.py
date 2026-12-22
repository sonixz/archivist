"""The start configuration: read from the environment only, checked before anything is opened.

Every problem is one line that names its variable; nothing starts while one is left. The variables are listed in
`.env.example` at the root of the repository.
"""
from __future__ import annotations

import ipaddress
import uuid
from dataclasses import dataclass
from pathlib import Path

from archivist import env
from archivist.keystore import KEY_SOURCES
from archivist.paths import default_data_dir

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
MIN_TOKEN_LENGTH = 16  # the same floor as api.app.create_app


class ConfigError(Exception):
    """One line per problem, each naming the variable to fix."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


@dataclass(frozen=True)
class Config:
    host: str
    port: int
    home: Path
    token: str
    instance_id: str


def _is_loopback(host: str) -> bool:
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def load() -> Config:
    """Reads and checks ARCHIVIST_HOST, ARCHIVIST_PORT, ARCHIVIST_HOME, ARCHIVIST_API_TOKEN,
    ARCHIVIST_KEY_SOURCE and ARCHIVIST_INSTANCE_ID (or their SBGD_* names). The token leaves the environment once read."""
    problems: list[str] = []

    host = (env.get("HOST") or DEFAULT_HOST).strip()
    if not _is_loopback(host):
        problems.append(f"{env.name_of('HOST')}={host!r} is not a loopback address: this engine is local only "
                        "(127.0.0.1, ::1 or localhost) and is not yet safe to expose on a network")

    port = DEFAULT_PORT
    raw_port = (env.get("PORT") or "").strip()
    if raw_port:
        if raw_port.isdigit() and 1 <= int(raw_port) <= 65535:
            port = int(raw_port)
        else:
            problems.append(f"{env.name_of('PORT')}={raw_port!r} is not a port: give a number from 1 to 65535")

    home = default_data_dir()
    raw_home = env.get("HOME")
    if raw_home is not None and not raw_home.strip():
        problems.append(f"{env.name_of('HOME')} is empty: give the folder that holds the data, or unset it "
                        f"to use {_default_home_hint()}")
    elif home.exists() and not home.is_dir():
        problems.append(f"{env.name_of('HOME')}={str(home)!r} is not a folder")

    token_name = env.name_of("API_TOKEN")
    token = (env.pop("API_TOKEN") or "").strip()
    if not token:
        problems.append(f"{token_name} is missing: set it to a secret of at least {MIN_TOKEN_LENGTH} characters "
                        "(for example: openssl rand -hex 32)")
    elif len(token) < MIN_TOKEN_LENGTH:
        problems.append(f"{token_name} is too short ({len(token)} characters): give at least {MIN_TOKEN_LENGTH}")

    source = (env.get("KEY_SOURCE") or "any").strip().lower()
    if source not in KEY_SOURCES:
        problems.append(f"{env.name_of('KEY_SOURCE')}={source!r} is not known: brain (only the model key saved in the "
                        "Brain) or any (that one, else OPENAI_API_KEY)")

    instance_id = (env.get("INSTANCE_ID") or "").strip() or uuid.uuid4().hex
    if problems:
        raise ConfigError(problems)
    return Config(host=host, port=port, home=home, token=token, instance_id=instance_id)


def _default_home_hint() -> str:
    return "$XDG_DATA_HOME/archivist (or ~/.local/share/archivist)"
