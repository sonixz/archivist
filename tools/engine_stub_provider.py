"""An engine for the tests and the trials of the model key: the real engine, with the provider replaced.

    STUB_PROVIDER_URL=http://127.0.0.1:<port> python -m tools.engine_stub_provider

What is replaced, before the engine's own code is loaded:
- the address the key is checked at (`key_routes.MODELS_URL`) and the provider's address (`llm.API`) point at the
  stub on this computer (`tools/stub_provider.py`): this engine cannot reach the real provider at all;
- `llm.make_client`: with a key, the stand-in model (`FakeChat`) instead of the provider's client; without a key,
  no model, exactly as the engine does.

Everything else is the engine as it ships: the key routes, the private file the key is kept in, the filing of what
waited in the Inbox once a key is saved. So a Brain started this way has no model until a key is saved, and files
with the stand-in afterwards, without one byte leaving the machine.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    url = os.environ.get("STUB_PROVIDER_URL", "")
    if not url.startswith("http://127.0.0.1:"):
        print("archivist: STUB_PROVIDER_URL must be the local stub's address (http://127.0.0.1:<port>)", file=sys.stderr)
        return 2
    from archivist.assistant import llm

    real = llm.make_client

    def make_client(key: str | None):
        if not key:
            raise PermissionError("no OpenAI key configured")
        return llm.FakeChat()

    llm.API = url + "/v1"
    llm.make_client = make_client
    from archivist.api import key_routes
    from archivist.api.server import main as serve

    key_routes.MODELS_URL = url + "/v1/models/"
    for module in list(sys.modules.values()):  # modules that took the function by name before it was replaced
        if getattr(module, "make_client", None) is real:
            module.make_client = make_client
    return serve([])


if __name__ == "__main__":
    sys.exit(main())
