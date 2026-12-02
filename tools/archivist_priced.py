#!/usr/bin/env python3
"""The `archivist` command for the trials of the costs: the same command, the same panel, but every engine it
starts is `tools/engine_priced.py`, whose stand-in model is priced as the provider's models are. With the real
command and the stand-in model every estimate is zero.

    ARCHIVIST_ASSISTANT_PROVIDER=fake python tools/archivist_priced.py costs demo

With LOCAL_PAGES_URL set (`python -m tools.local_pages PORT`), these engines may also fetch that local test server.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))


def main() -> int:
    from archivist.manager import cli, engines

    if os.environ.get("ARCHIVIST_ASSISTANT_PROVIDER") != "fake":
        print("archivist_priced: set ARCHIVIST_ASSISTANT_PROVIDER=fake (only the stand-in model is priced here)",
              file=sys.stderr)
        return 2
    os.environ["PYTHONPATH"] = str(REPO)  # the engines are started from the Brain's folder
    engines.ENGINE_MODULE = "tools.engine_priced"
    return cli.main(sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
