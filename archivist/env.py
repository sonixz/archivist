"""Environment variables: every one is ARCHIVIST_<NAME>; the SBGD_<NAME> of Second Brain GD is still read.

Stdlib only. A variable that is set wins even when it is empty; the old name is read only when the new one is not
set at all, so a desktop app that starts this engine with its SBGD_* variables keeps working.
"""
from __future__ import annotations

import os

PREFIX = "ARCHIVIST_"
OLD_PREFIX = "SBGD_"


def name_of(name: str) -> str:
    """The variable that holds `name` right now: the new name, or the old one when only it is set."""
    if PREFIX + name not in os.environ and OLD_PREFIX + name in os.environ:
        return OLD_PREFIX + name
    return PREFIX + name


def get(name: str, default: str | None = None) -> str | None:
    """The value of ARCHIVIST_<name>, else of SBGD_<name>, else `default`."""
    return os.environ.get(name_of(name), default)


def pop(name: str, default: str | None = None) -> str | None:
    """Like get, and both names leave the environment (a secret is not handed down to child processes)."""
    value = get(name, default)
    os.environ.pop(PREFIX + name, None)
    os.environ.pop(OLD_PREFIX + name, None)
    return value
