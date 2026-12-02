"""Small JSON files of the data folder: an atomic write, and config.json. Stdlib only."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from archivist.paths import Layout


def atomic_write_json(path: Path, data: Any, private: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    if private and os.name == "posix":
        os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def load_config(layout: Layout) -> dict[str, Any]:
    defaults = {"port": 8765}
    try:
        data = json.loads(layout.config_file.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            defaults.update(data)
    except (OSError, ValueError):
        pass
    return defaults
