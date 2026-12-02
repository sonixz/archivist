"""The control panel in the terminal. The only part of Archivist that imports the interface library (Textual):
it is loaded when the panel opens, never by the engine, the API or the plain commands."""
from __future__ import annotations

from archivist.manager.core import Manager


def run(manager: Manager) -> int:
    from archivist.manager.panel.app import Panel

    Panel(manager).run()
    return 0
