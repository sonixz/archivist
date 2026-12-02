# Contributing

Thank you for looking. Archivist is a small project, built in loops by its owner with coding
agents. This page says how to set it up, what the code holds to, and how a change is proposed.

## Set up

You need Linux, Python 3.12 or 3.13, [uv](https://docs.astral.sh/uv/) and `git`.

```bash
git clone https://github.com/sonixz/archivist.git
cd archivist
uv sync --locked
```

`uv sync --locked` makes `.venv` and installs the pinned packages of `uv.lock`, hash-checked.
To try the product without a model key, start it with the stand-in model the tests use:

```bash
ARCHIVIST_ASSISTANT_PROVIDER=fake ARCHIVIST_HOME=/tmp/archivist-try uv run archivist
```

`ARCHIVIST_HOME` keeps your trials away from a Brain you care about.

## Tests and lint

```bash
uv run ruff check archivist tests tools quality
uv run python -m unittest discover -s tests/python -t . -v
uv run python tools/check_public.py
```

- The suite needs no model key and no network once the packages are installed. It takes about 7
  to 11 minutes.
- Some tests start the engine as a real process on a free local port; the manager's tests start
  engines through the manager, on a throwaway home. No test can reach
  `~/.local/share/archivist`.
- **The panel's tests are sensitive to load.** They press real keys on the real application and
  wait for the screen: on a busy machine one may time out. Run it again alone before concluding
  (`uv run python -m unittest tests.python.test_panel_capture -v`).
- The tests of the model key use made-up keys and a stub of the provider on the same computer;
  the tests of the capture of a web address fetch pages of a server on the same computer. No
  test fetches an address outside.
- One test builds a wheel and installs it into a fresh virtual environment. One test is skipped
  when Tesseract is not installed.
- One file alone: `uv run python -m unittest tests.python.test_public -v`.
- `tools/check_public.py` is also run by the suite (`tests/python/test_public.py`), with a walk
  of the links of the documents.
- There is no formatter and no type checker yet: the code came over as it was. The CI
  (`.github/workflows/ci.yml`) runs the lint and the suite on Python 3.12 and 3.13.

## Rules of the code

[CLAUDE.md](CLAUDE.md) states them in full, for people as for coding agents. The ones a change
most often meets:

- **Local only.** The engine binds a loopback address and `/mcp` refuses a peer that is not
  local. Nothing in a change may loosen that; no function of the manager takes a host. Making
  the engine safe on a network is a loop of its own ([SECURITY.md](SECURITY.md)).
- **The archivist is the only door.** Agents propose; nothing writes an item around the engine's
  routes.
- **The manager never opens a Brain's database.** `archivist/manager/` reads and changes a Brain
  through its engine's HTTP routes only. A figure the panel needs and no route gives is a new
  small read-only owner route in the engine, with a test.
- **Textual only under the panel.** Nothing outside `archivist/manager/panel/` imports `textual`
  or `rich`, and nothing outside `archivist/manager/` imports the manager. A test walks every
  import.
- **The migrations never change.** `archivist/database/migrations/*.sql` are byte for byte the
  source's, and every Brain records their checksums. A change of schema is a new numbered file.
- **No secret is shown.** An owner token and a model key are never shown, printed, logged or
  returned by a function of the manager; tests search the screens and the outputs for them.
- **No secret in the repository**: no key, no token, no `.env`. `.env.example` documents every
  variable, without a value. Tests use made-up keys and the stand-in model, never a real key.
- **Names baked into data stay** (`second_brain.sqlite3`, the format ids, the MCP server name).
- **A test is never removed or weakened because it fails.**
- **Say what was not run.** A change that could not be tried says so.
- English, in plain words. The archivist's prompt and receipts are in French for now: a product
  decision, not a bug.

## How the project works

Work goes in **loops**, as [LOOP.md](LOOP.md) describes: a mission, built, checked in real use,
documented, reported.

- `loops/NNN-mission.md` is the mission of a loop: objective, decisions, scope, acceptance
  criteria. `loops/NNN-report.json` is its report: what was done, each test with its result,
  what was left. See [loops/README.md](loops/README.md).
- `devlog/loop-NNN.html` tells the loop, with pictures of the real panel and transcripts.
- [STATUS.md](STATUS.md) says what is verified; [BACKLOG.md](BACKLOG.md) what is left, in order;
  [VISION.md](VISION.md) changes only when the owner says so.
- A test is `passed` only if it was run and seen to pass. Only the owner accepts a loop.

The documents say only what works today. A change that alters a command, a screen, a variable or
a route changes its page under [docs/](docs/README.md) in the same pull request.

## Proposing a change

1. **Open an issue first** for anything larger than a fix: say what you want to change and why.
   The backlog has an order, and the owner decides it; an issue saves you work that would not
   be merged.
2. **A branch, then a pull request**, with what changed and why in plain words, the commands you
   ran and their last lines, and what you could not try.
3. **The CI is green before the merge.** A change of behaviour comes with a test; a change of
   the panel says in which terminal it was tried.
4. Keep a pull request to one subject. Commits say what changed and why.

A fault that touches security is reported privately: see [SECURITY.md](SECURITY.md).

## What is not accepted yet

- Anything that makes the engine reachable from a network, a container image or a deployment
  guide, before the loop that hardens it.
- A web interface, accounts of people, or anything that is built outside this repository
  ([VISION.md](VISION.md), « What it will never be »).
- A change of a migration, or of a name baked into data.
- A second model provider, a new dependency, or a large reorganisation of the code, without an
  issue agreed first.
- The translation of the archivist's prompt and receipts: it waits for a decision of the owner.

Small fixes are welcome as they are: a wrong sentence in a document, a failing command, a
terminal the panel does not draw well in (say which one).

## Licence

By contributing you agree that your contribution is under the licence of the repository
([LICENSE](LICENSE), MIT).
