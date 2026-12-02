#!/usr/bin/env python3
"""The `archivist` command for the trials of the model key: the same command, the same panel, but every engine it
starts is `tools/engine_stub_provider.py`, whose provider is the stub on this computer (`tools/stub_provider.py`).

    python -m tools.stub_provider 8799 some-made-up-key-0123456789 &          # the stub, until it is ended
    STUB_PROVIDER_URL=http://127.0.0.1:8799 python tools/archivist_stub.py key set demo

A Brain started this way has no model until a key the stub accepts is saved, then files with the stand-in model.
No key typed here leaves the machine, and none needs to be real.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))


def main() -> int:
    from archivist.manager import cli, engines

    if not os.environ.get("STUB_PROVIDER_URL", "").startswith("http://127.0.0.1:"):
        print("archivist_stub: set STUB_PROVIDER_URL to the local stub's address (http://127.0.0.1:<port>)", file=sys.stderr)
        return 2
    os.environ.pop("ARCHIVIST_ASSISTANT_PROVIDER", None)  # the engines get their model from a saved key only
    os.environ["PYTHONPATH"] = str(REPO)                  # the engines are started from the Brain's folder
    engines.ENGINE_MODULE = "tools.engine_stub_provider"
    return cli.main(sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
