#!/usr/bin/env python3
"""The `archivist` command for the trials of the capture of a web address: the same command, the same panel, but
every engine it starts is `tools/engine_local_pages.py`, which may fetch the local test server's pages
(`tools/local_pages.py`) and still refuses every other local address.

    python -m tools.local_pages 8799 &                                         # the pages, until it is ended
    LOCAL_PAGES_URL=http://127.0.0.1:8799 python tools/archivist_local_pages.py capture url demo http://127.0.0.1:8799/pruning

With the real command (`archivist capture url`), a local address is refused: that is the engine's rule.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))


def main() -> int:
    from archivist.manager import cli, engines

    if not os.environ.get("LOCAL_PAGES_URL", "").startswith("http://127.0.0.1:"):
        print("archivist_local_pages: set LOCAL_PAGES_URL to the local test server's address (http://127.0.0.1:<port>)",
              file=sys.stderr)
        return 2
    os.environ["PYTHONPATH"] = str(REPO)  # the engines are started from the Brain's folder
    engines.ENGINE_MODULE = "tools.engine_local_pages"
    return cli.main(sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
