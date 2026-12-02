"""An engine for the tests, the trials and the pictures of the costs: the real engine, whose stand-in model is
priced as the provider's models are.

    ARCHIVIST_ASSISTANT_PROVIDER=fake python -m tools.engine_priced

With the stand-in model alone every estimate is zero (the stand-in is not the provider, so no price is applied),
and a screen full of zeros shows nothing. What this file replaces, before the engine's own code is loaded: the
stand-in says it is a replayed provider (`FakeChat.provider = "replay"`), so its made-up token counts are priced
with the engine's price table. Nothing else changes: no key, no call outside, the same routes. The amounts it
shows are estimates of calls that were never made: they are worth what a picture is worth.

With LOCAL_PAGES_URL set, the engine may also fetch that one local test server (`tools/engine_local_pages.py`).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

ENGINE_MODULE = "tools.engine_priced"


def main() -> int:
    if os.environ.get("ARCHIVIST_ASSISTANT_PROVIDER") != "fake":
        print("archivist: tools.engine_priced only prices the stand-in model (ARCHIVIST_ASSISTANT_PROVIDER=fake)",
              file=sys.stderr)
        return 2
    from archivist.assistant import llm

    llm.FakeChat.provider = "replay"
    if os.environ.get("LOCAL_PAGES_URL"):
        from tools.engine_local_pages import main as serve_with_pages

        return serve_with_pages()
    from archivist.api.server import main as serve

    return serve([])


if __name__ == "__main__":
    sys.exit(main())
