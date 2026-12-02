"""`python -m archivist.manager`: the same as the `archivist` command."""
import sys

from archivist.manager.cli import main

if __name__ == "__main__":
    sys.exit(main())
