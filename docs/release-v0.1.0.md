# Release notes: v0.1.0

For the owner: the text of the first release, to paste on GitHub the day the repository is
opened (the steps are in [going-public.md](going-public.md)). Marked as a pre-release.

---

**Archivist 0.1.0: the first public version. Local only.**

Archivist is a knowledge store for coding agents, with an archivist. Agents connect over MCP,
read what the store holds and propose items; they never write directly. The archivist files each
proposal (a place, themes, links) and answers with a receipt. You run it from a control panel in
the terminal. Everything lives in one folder on your machine, in SQLite.

### What works

- The store, and an MCP server over HTTP: twelve tools that read, two that propose; one token
  and one level per client (`read`, `propose_items`, `propose_changes`).
- The archivist: one model call per item, with your own model key; without a key, items wait
  in the Inbox and are filed when one arrives.
- A control panel in the terminal (`archivist`) and the same actions as plain commands with
  `--json`: projects, one Brain per project, users, proposals to approve, the model key, the
  Library, backups.
- Capture by the owner: a note, a file, a folder or a web address, filed at once.
- A journal of every change by author, restore points, backups that are checked.

### What to know before you try

- **It is local only.** The engine listens on 127.0.0.1 and refuses anything else. It is not
  hardened for a network: do not put it behind a proxy or a tunnel. See `SECURITY.md`.
- It was tried on Linux, in one kind of terminal. Windows and macOS were not tried.
- It files with one model provider. The archivist's prompt and receipts are in French for now.
- Brains on one machine are separate folders and processes, not isolated from each other.

### Start

```bash
git clone https://github.com/sonixz/archivist
cd archivist
uv sync --locked
uv run archivist
```

Python 3.12 or 3.13 and [uv](https://docs.astral.sh/uv/). The README takes it from there.

398 tests run offline, without a model key. What was verified and what was not, loop by loop, is
in `STATUS.md`.
