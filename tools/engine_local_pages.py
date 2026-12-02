"""An engine for the tests and the trials of the capture of a web address: the real engine, which may fetch ONE
local address more, the test server's.

    LOCAL_PAGES_URL=http://127.0.0.1:<port> python -m tools.engine_local_pages

The engine as it ships refuses every local or private address, and this file does not change that for anyone: it
is not part of the package and nothing in `archivist/` starts it. What it replaces, before the engine's routes are
loaded: `extract.from_url_raw` lets the check pass for an address that starts with LOCAL_PAGES_URL exactly (this
scheme, 127.0.0.1, this port) and for no other; every other address goes through the engine's own check. The
model is whatever the environment says (the stand-in, in the tests).
"""
from __future__ import annotations

import os
import re
import sys
import threading
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    base = os.environ.get("LOCAL_PAGES_URL", "")
    if not re.fullmatch(r"http://127\.0\.0\.1:\d{2,5}", base):
        print("archivist: LOCAL_PAGES_URL must be the local test server's address (http://127.0.0.1:<port>)", file=sys.stderr)
        return 2
    from archivist.sources import extract

    check, fetch = extract._public_host, extract.from_url_raw
    this_call = threading.local()

    def public_host(host: str) -> bool:
        return bool(getattr(this_call, "is_the_test_server", False)) or check(host)

    def from_url_raw(url: str, timeout: float = 20.0):
        parts = urllib.parse.urlparse(url.strip())
        this_call.is_the_test_server = f"{parts.scheme}://{parts.netloc}" == base
        try:
            return fetch(url, timeout)
        finally:
            this_call.is_the_test_server = False

    extract._public_host = public_host
    extract.from_url_raw = from_url_raw
    from archivist.api.server import main as serve

    return serve([])


if __name__ == "__main__":
    sys.exit(main())
