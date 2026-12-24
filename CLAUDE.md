# Archivist: notes for coding agents

Work in this repository follows [LOOP.md](LOOP.md) (missions in `loops/`, the devlog in `devlog/`).

Archivist is the knowledge engine of Second Brain GD, extracted at that project's commit `49fdae7`: a store, an
archivist that files what agents propose, an MCP server, backups. The frame of the extraction is
`docs/extraction-inventory.md`; the README says what works today, and the reference (commands, panel,
configuration, the engine's API, the MCP tools) is under `docs/` ([docs/README.md](docs/README.md) lists it).

## Commands

```bash
uv sync --locked                                              # install: .venv, pinned and hash-checked
uv run archivist                                              # the control panel (a terminal of 80 x 24 or more)
uv run archivist status                                       # plain commands: status, projects, users, proposals, key, places, items, capture, costs, data, backups (--json)
uv run archivist serve                                        # ONE engine in the foreground (needs ARCHIVIST_API_TOKEN, see .env.example)
uv run python tools/panel_screenshots.py --png                # the panel's pictures (devlog/img), on real engines, stand-in model
uv run ruff check archivist tests tools quality               # lint (errors only)
uv run python tools/check_public.py                           # nothing private in the tracked files (also run by the tests)
uv run python -m unittest discover -s tests/python -t . -v    # tests: offline, no model key
uv lock                                                       # after a change of dependencies in pyproject.toml
```

There is no formatter and no type checker yet: the code came over as it was.

`python -m archivist` still starts one engine (the tests use it); the manager starts each Brain's engine with
`python -m archivist.api.server`.

## Rules of this code

- **Local only.** The engine binds a loopback address and `/mcp` refuses a peer that is not local. Nothing in a
  change may loosen that; making it safe on a network is a loop of its own.
- **The migrations never change.** `archivist/database/migrations/*.sql` are byte for byte the source's, and every
  Brain records their checksums. A change of schema is a new numbered file; `tests/python/test_migrations.py` holds
  the recorded list. Archivist's own start at 0021.
  The source has no 0021: a Brain opened by both would refuse if it ever made one.
- **Names baked into data stay**: `second_brain.sqlite3`, the backup and pack format ids, the journal authors
  (`mcp:<client>`), the settings keys, the MCP server name `second-brain`.
- **Configuration is the environment**: read variables through `archivist.env` (ARCHIVIST_* first, SBGD_* still
  read), check them in `archivist/config.py`, document them in `.env.example` (a test compares the two).
- **Imports inside functions are on purpose** (the packages would otherwise import each other in a circle): keep
  them where they are. `tests/python/test_imports.py` walks every import, lazy ones included.
- **The manager never opens a Brain's database.** `archivist/manager/` reads and changes a Brain through its
  engine's HTTP routes only (`manager/client.py`). A figure the panel needs and no route gives is a new small
  read-only owner route in the engine, with a test.
- **An engine's owner token is never shown.** The manager makes it at each start, keeps it 0600 under
  `<home>/manager/tokens/`, and no function returns it, prints it or logs it. Tests search the screens and the
  outputs for it.
- **A model key is never shown, printed, logged or stored by the manager.** It goes from a masked field (the
  panel) or from standard input or a hidden prompt (`archivist key set`, never an argument) to the Brain's engine,
  which keeps it. Errors repeat only a sentence the engine wrote (`manager/client.py` drops the list a refused body
  is answered with). Tests use made-up keys and the stub provider (`tools/stub_provider.py`,
  `tools/engine_stub_provider.py`, `tests/python/manager_support.py: StubKeyCase`), never the real provider, and
  search screens, outputs and files for the keys.
- **An issuer's token opens two routes.** `POST /mcp/clients` and `DELETE /mcp/clients/{id}` take the owner or
  an issuer (`archivist/api/mcp_routes.py: maker`); every other route takes the owner only, and `/mcp` a client
  only. `tests/python/test_mcp_issuers.py` walks every route of the application with an issuer's token: a new
  route is covered without a line there, and must not be given to `maker` without the owner's word. An issuer's
  bounds never change after it is made; its token and the tokens of the clients it makes are written nowhere.
- **The Library reads.** `Manager.places`, `items`, `item`, `search` and the routes behind them only read; a
  test checks it. Changing an item from the panel is the archivist's door, not a new route.
- **Capture is the owner's act, through the archivist.** `Manager.capture_note`, `capture_file`, `capture_url` and
  `capture_folder` call the engine's intake routes with `capture: true` (the engine then journals the owner as the
  author) and then `POST /assistant/classify`: the manager never writes an item any other way. Their results and
  errors never hold the content. A folder is counted before anything is taken and is never started without a yes.
- **A cost is an estimate, and says so.** Every model call records a usage event where the call is made, once
  (`assistant/core.py: _usage_event`, `embed_recorded`); `assistant/usage.py` sums them in one query per range.
  Wherever an amount shows (the Costs tab, the list of Brains, `archivist costs`), the word « estimate » shows
  with it, and a model with no price is counted apart, never guessed. The monthly ceiling warns; nothing reads it
  to refuse a call. With the stand-in model no price is applied: `tools/engine_priced.py` prices it for the
  tests, the trials and the pictures.
- **No test fetches an address outside.** The engine refuses local addresses and that stays; the tests of the
  capture of a web address use pages served on this computer (`tools/local_pages.py`) and an engine that accepts
  that one address more (`tools/engine_local_pages.py`, `tests/python/manager_support.py: PagesCase`).
- **Restore is tried on throwaway Brains only**, in the temporary homes of the tests.
- **No option for the address.** Every engine the manager starts binds 127.0.0.1; a test fails if a function of
  the manager takes a `host`.
- **Textual stays in `archivist/manager/panel/`.** Nothing else imports `textual` or `rich`, the panel is
  imported inside a function only, and nothing outside `archivist/manager/` imports the manager
  (`tests/python/test_imports.py`). Engine calls of the panel run in worker threads, never on the screen's thread.
- **Tests never use the real home.** A manager in a test gets its home explicitly (`tests/python/manager_support.py`);
  the test run's default home is a throwaway folder (`tests/python/__init__.py`). Engines are stopped by the pid
  the registry holds, never by name.
- **Tests use the fake model** (`ARCHIVIST_ASSISTANT_PROVIDER=fake`, `archivist.assistant.llm.FakeChat`). Never
  look for a real key, never read `.env` files or `<data folder>/secrets/`, never print a token.
- **Nothing private in the files.** The owner's words are not quoted: a decision is written in plain English,
  dated, attributed to the owner. No path of the machine that builds, no key-shaped string, nothing about what is
  built outside this repository. `tools/check_public.py` looks for them and `tests/python/test_public.py` runs it;
  the same test walks the links of the Markdown files at the root and under `docs/`, and of `index.html`.
- **A command or an option that changes is changed in `docs/` too** (`docs/commands.md`, `docs/panel.md`,
  `docs/configuration.md`, `docs/engine-api.md`, `docs/mcp.md`): the README only holds the first visit.
- A test is not removed or weakened because it fails. unittest is the runner.
- English in the repository. The archivist's prompt and receipts are French for now: a product decision, not a bug.
- `../second-brain-gd` (the source) is read only.
