"""Archivist: a knowledge store with an archivist that files what agents propose, served over MCP.

The engine of Second Brain GD, extracted at 49fdae7. ``archivist.paths``, ``archivist.events``,
``archivist.state``, ``archivist.database``, ``archivist.brain`` and ``archivist.mcp.relay`` use the Python
standard library only; ``archivist.api`` and ``archivist.monitoring`` need the locked dependencies.
"""

VERSION = "0.1.0"

# Supported interpreter range. Tested on 3.12 (Linux).
MIN_PYTHON = (3, 12)
MAX_PYTHON_EXCLUSIVE = (3, 14)
