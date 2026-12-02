"""`python -m archivist`: start one engine in the foreground, configured by the environment (archivist.api.server).

The `archivist` command is the manager (archivist.manager.cli): the panel, the plain commands, and `archivist serve`,
which does what this module does."""
from __future__ import annotations

import sys

from archivist.api.server import main

if __name__ == "__main__":
    sys.exit(main())
