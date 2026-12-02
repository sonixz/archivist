"""The manager: several Brains on one machine, each served by its own engine process.

A project is a name, a data folder under the manager home, a loopback port kept from one start to the next, and an
engine (`python -m archivist.api.server`) the manager starts detached, finds again and stops by its pid. The
manager never opens a Brain's database: everything it shows or changes goes through the engine's HTTP routes, with
an owner token it generates at each start, keeps in a file only the user can read, and never prints.

- `registry`  the home on disk, the list of projects, the token files;
- `engines`   start, state, stop of the engine processes;
- `client`    the engine's HTTP API, with timeouts;
- `core`      `Manager`: what the commands and the panel both call;
- `cli`       the `archivist` command;
- `panel`     the control panel in the terminal (the only part that imports the interface library).

Nothing here is imported by the engine (`archivist.api`, `archivist serve`).
"""
