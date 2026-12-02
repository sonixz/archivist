# Extraction inventory: keep, cut, split

What the engine of Second Brain GD is made of, file by file, and what happens to each file when
the engine becomes Archivist. This is the frame of the extraction: Loop 001 follows it, and every
departure from it is written in that loop's report.

- **Source:** `second-brain-gd`, `main` at `49fdae7` (2026-11-15), MIT, read on 2026-11-30.
- **How it was read:** three read-only passes over `engine/`, the tests, the CI and the
  architecture documents; the claims that decide the plan were then checked by hand
  (the archivist's imports, the binding, the token at start, the test count). Nothing was run and
  nothing was written in the source.
- **Not read line by line:** `engine/mcp/client.py` (908 lines) and `engine/api/brain_routes.py`
  (439 lines) were read in outline and by their key functions.

## The verdict in one page

The engine is 19,378 lines of Python in eleven packages, with five direct dependencies and 356
tests that run offline with fakes. About three fifths of it is the knowledge engine; the rest serves
the desktop app (the installer, the voice, the agent room, the browser extension, the chat with
its interface tools).

| Share | Lines (about) | What |
|---|---|---|
| Kept as it is | 7,000 | the store, the archivist, the MCP server and its proposals, backups, packs, imports |
| Kept after a split | 5,200 | the model client, the assistant's core, the API app and its start, the key store, paths |
| Left out of the first extraction | 7,600 | installer, voice, agent room, browser extension, chat, missions, the engine as an MCP client, billing, showcase, PDF printing |

Lines are those of the files before any split, the twenty SQL files of the schema included.

Four facts decide how the extraction is done:

1. **The archivist cannot run without the assistant.** `brain/archivist.py` takes the journal,
   the snapshot, the usage record and the model call with fallback from `assistant/core.py`
   (1,384 lines, most of them the chat). That file is split first: its engine half is kept, its
   chat half is left out.
2. **The key store lives in the voice package.** `voice/secrets.py` holds every secret of the
   engine. It moves to the top of the package; the Windows credential store goes, the private
   file and the environment stay.
3. **The start is tied to the installer.** `api/server.py` and `backups.py` import helpers from
   `installer/`, and the entry point is the contract with the Godot app. Two small helpers move;
   a new entry point reads its configuration from the environment.
4. **The engine is local by construction, and says so.** It binds 127.0.0.1, refuses every other
   peer on `/mcp`, and one bearer token gives the owner's full rights over routes that read and
   write server paths. Extraction keeps it local. Making it safe on a network is a later loop of
   its own, listed at the end of this page.

## What each verdict means

- **KEEP**: copied as it is; only the package name in its imports changes.
- **SPLIT**: copied, then the named parts are removed. The parts kept are not rewritten.
- **OUT**: not copied in the first extraction. It stays in `second-brain-gd` and can come back
  in a later loop; nothing here says it has no value.

## Store and archivist

| File | Lines | Verdict | Note |
|---|---|---|---|
| `__init__.py` | 13 | KEEP | version and Python range (3.12 to 3.13) |
| `database/__init__.py` | 187 | KEEP | connect, migrate, settings, events |
| `database/migrations/0001…0020.sql` | 443 | KEEP, byte for byte | checksums are recorded in each database; a changed file refuses to open an existing Brain |
| `brain/__init__.py` | 307 | KEEP | notes, places, links, tags, word search, graph |
| `brain/archivist.py` | 318 | KEEP | files one item: one model call, place, themes, links, receipt |
| `brain/meaning.py` | 359 | KEEP | vectors, related notes, search by meaning, the worker |
| `brain/timeline.py` | 184 | KEEP | journal, restore points, rewind by author |
| `brain/types.py` | 301 | KEEP | typed items |
| `brain/connect.py` | 103 | KEEP | path between two items |
| `brain/structure.py` | 249 | KEEP | projects, areas, tasks |
| `brain/table.py` | 286 | KEEP | rows and views of a type; the grocery list comes with it for now |
| `brain/packs.py` | 442 | KEEP | export and import a part of a Brain |
| `brain/seed.py` | 101 | SPLIT | starter notes rewritten (they describe the desktop app); the showcase branch goes |
| `brain/mentions.py` | 142 | OUT | serves the chat |
| `brain/showcase.py` | 530 | OUT | scripted demo for the website's screenshots |
| `brain/export_doc.py` | 275 | OUT | a PDF printed by Microsoft Edge |
| `backups.py` | 559 | KEEP | verified snapshots, rotation, restore, export; its two helpers move out of `installer/` |
| `appstate.py` | 72 | KEEP | brain id, last backup |
| `paths.py` | 98 | SPLIT | the virtual environment, the lock file and the Windows and macOS branches go; migrations become package data |
| `events.py` | 74 | SPLIT | `utc_now` stays; the event writer the Godot app tails goes |
| `monitoring/metrics.py` | 105 | SPLIT | process, memory and storage sizes stay; the virtual environment entry goes |
| `bootstrap.py` | 59 | OUT | the start contract with the Godot app |
| `procutil.py` | 58 | OUT | Windows process helpers, used by the installer only |
| `missions.py` | 769 | OUT | background jobs of the chat agents |
| `billing.py` | 247 | OUT | reads the provider's invoices with an admin key |

## MCP

| File | Lines | Verdict | Note |
|---|---|---|---|
| `mcp/server.py` | 473 | KEEP | the MCP server: JSON-RPC, clients and tokens, the tools, the activity |
| `mcp/proposals.py` | 306 | KEEP | checks, stores, applies and rejects proposals |
| `mcp/relay.py` | 104 | SPLIT | the stdio bridge to the local HTTP endpoint; its address and token come from the environment |
| `mcp/client.py` | 908 | OUT | the engine as a client of other MCP servers, for its chat agents |
| `mcp/oauth.py` | 290 | OUT | sign-in as a client towards those servers. There is no OAuth server for incoming clients anywhere |
| `mcp/local.py` | 181 | OUT | starts local MCP programs |
| `mcp/catalog.py` | 70 | OUT | searches the public MCP registry |

## Model client and assistant

| File | Lines | Verdict | Note |
|---|---|---|---|
| `assistant/llm.py` | 551 | SPLIT | the one model client (text, vectors, vision, transcription) and its fake; speech, showcase and record and replay go |
| `assistant/core.py` | 1,384 | SPLIT | kept: defaults, settings, language, journal, snapshot, usage record, undo, classify, model call with fallback. Left out: the chat and its tool loop, the interface tools, briefing, weekly review, speech |
| `assistant/actions.py` | 276 | KEEP | move, link, unlink, trash, all journaled; `propose_change` needs it |
| `assistant/routes.py` | 189 | SPLIT | classify, undo, actions and settings stay |
| `assistant/agents.py` | 465 | OUT | chat agent profiles |
| `assistant/web.py` | 117 | OUT | web search for the chat |
| `assistant/recording.py` | 205 | OUT | records real answers for the website's guides; three call sites to remove |

## Sources

| File | Lines | Verdict | Note |
|---|---|---|---|
| `sources/core.py` | 486 | KEEP | the intake pipeline and the search in chunks |
| `sources/extract.py` | 211 | SPLIT | HTML, DOCX, text, PDF, guarded fetch; the record and replay hook goes |
| `sources/originals.py` | 95 | KEEP | kept copies of files, by content hash |
| `sources/recipe.py` | 295 | KEEP | `brain/table.py` and `brain/types.py` import it |
| `sources/progress.py` | 58 | KEEP | job progress |
| `sources/render.py` | 84 | KEEP | PDF pages to images |
| `sources/ocr.py` | 158 | SPLIT | Tesseract and the fake stay; the Windows path and its script go |
| `sources/images.py` | 333 | SPLIT | pictures of a web page; the record and replay hook goes |
| `sources/folder_import.py` | 753 | KEEP | Markdown, Obsidian and Logseq folders, without a model |
| `sources/zip_import.py` | 178 | KEEP | safe unzip, then the folder import |
| `sources/routes.py` | 222 | SPLIT | the viewer and audio routes go |
| `sources/audio.py` | 406 | OUT | voice memos; comes back as soon as it is wanted, it only needs transcription |

## API and start

| File | Lines | Verdict | Note |
|---|---|---|---|
| `api/app.py` | 190 | SPLIT | the voice, agent room, browser, billing, mission and installer mounts go |
| `api/server.py` | 120 | SPLIT | host, port, data folder and token from the environment; the parent watchdog and the installer import go |
| `api/mcp_routes.py` | 404 | SPLIT | `POST /mcp` and the management of clients and proposals stay; outbound servers go |
| `api/brain_routes.py` | 439 | SPLIT | the Edge export goes; the import by server path is reviewed |
| `api/backup_routes.py` | 94 | KEEP | |
| `api/pack_routes.py` | 105 | KEEP | |
| `api/capture_routes.py` | 130 | OUT | a bookmarklet with its key in the address; to redo as an authenticated call |
| `api/billing_routes.py` | 71 | OUT | |
| `api/mission_routes.py` | 108 | OUT | |
| `voice/secrets.py` | 198 | SPLIT, moved | the key store of the whole engine; the Windows credential store goes |
| `voice/routes.py` | 275 | SPLIT, moved | the key routes stay, under another name |
| `installer/state.py` | 47 | SPLIT, moved | `atomic_write_json` and `load_config` stay |

## Desktop only

| Package | Lines | Verdict | Note |
|---|---|---|---|
| `installer/steps.py`, `installer/cli.py` | 681 | OUT | virtual environment, pip, start; replaced by `pip install` and one command |
| `voice/live.py`, `voice/realtime.py` | 709 | OUT | speech relays; `websockets` goes with them |
| `agents/` | 702 | OUT | the agent room and its downloaded program |
| `browser/` | 468 | OUT | the browser extension's backend |

## How the engine works today

### Data

- One folder holds everything: `data/second_brain.sqlite3` (SQLite in WAL mode), `originals/`
  by content hash, `backups/`, `secrets/`, `runtime/`, and two small files (`app_state.json`,
  `config.json`). The server takes the folder by `--data-dir`.
- Vectors are float32, normalised, kept as blobs in two tables. Similarity is a dot product in
  plain Python over every vector: there is no index. A proposal's title is checked against every
  title. Both are fine for one Brain and will be measured in Loop 002.
- The schema is twenty numbered SQL files, forward only, each with a recorded checksum.

### From a proposal to a filed item

1. An MCP client calls `propose_item` with a title, a content of at most 20,000 characters and a
   reason. Sixty proposals a minute and five hundred a day per client, counted in memory.
2. A duplicate title is refused; the proposal is stored as `pending`.
3. A client marked `direct` is applied at once. Any other waits for the owner's approval.
4. Applying makes a restore point, creates the note in the Inbox, journals it under the author
   `mcp:<client>`, then asks the archivist to file it.
5. The archivist makes one model call per item. Under a confidence of 0.6, or without a place,
   the item stays in the Inbox with a question. Otherwise it is placed, linked and given a
   receipt.
6. Without a model key the item is still created and stays in the Inbox; search by words works.

Usage of each filing is one row in the events table, with tokens and an estimated cost.

### MCP

- Streamable HTTP at `POST /mcp`, answers in JSON, no event stream. Protocol versions
  `2025-06-18`, `2025-03-26` and `2024-11-05`. Tools only.
- Twelve tools read (`overview`, `search`, `get_item`, `list_places`, `list_items`, `neighbours`,
  `path`, `recent`, `inbox`, `item_types`, `table`, `my_proposals`); two write, and only through
  a proposal (`propose_item`, `propose_change`).
- A client has a token shown once and kept as a SHA-256 hash, a level (`read`, `propose_items`,
  `propose_changes`) and a `direct` flag. Revoking is immediate.
- The activity of calls is the last fifty, in memory, lost at restart. What lasts: the
  proposals, the journal of actions by author, and a call count per client.

### Models

One client, `assistant/llm.py`, for one provider. Callers read the key from the key store and
pass it in. A fake client, chosen by an environment variable, serves the tests: none of them
needs a key or the network.

### Tests and CI

- 356 tests under `tests/python/`, run with `python -m unittest discover -s tests/python -t .`
  on Linux and Windows with Python 3.12 and 3.13. Dependencies are installed from a lock file
  with hashes.
- Tests that go with what is left out: `test_bootstrap`, `test_package`, `test_agents`,
  `test_browser`, `test_live`, `test_sparring`, `test_recording`, `test_docs`,
  `test_howto_page`, `test_i18n`, `test_billing`, `test_missions`, `test_mentions`,
  `test_mcp_client`, `test_mcp_oauth`, `test_mcp_local`, `test_audio`, and the Edge test of
  `test_export`.
- **A gap to close in Loop 001:** no Python test calls `POST /mcp` over HTTP. The refusal of a
  wrong token, of a revoked token and of a foreign peer is tested only from the Godot side. The
  extraction adds these tests, since it removes the Godot side.

## Risks of the extraction

| Risk | Where | What Loop 001 does |
|---|---|---|
| Hidden cycles between packages, held apart by imports inside functions | brain and sources, brain and assistant | keep the lazy imports as they are; no reordering |
| A split of `assistant/core.py` that changes behaviour | the journal, undo and classify | cut by whole functions, never inside one; the kept tests of the archivist, the timeline and the proposals must pass unchanged |
| Paths relative to the source checkout | `paths.py`, migrations | migrations shipped as package data; a test opens a fresh Brain from an installed package |
| Names baked into formats | `SBGD_*` variables, `second_brain.sqlite3`, the backup and pack format ids, the key store's service name | file names and format ids stay, so an existing Brain opens; variables get an `ARCHIVIST_*` name with the old one still read |
| French text in the engine's output | the archivist's prompt, several receipts, the restore point's name | kept as it is in Loop 001 and listed; the language of receipts is a product decision |
| State held in the process | rate limits, the filing queue, caches | kept; it means one process per Brain, which is the design |
| A kept test that silently depends on a part left out | 30 test files use the seed | each removed test is named in the report with its reason; the count before and after is reported |

## What extraction does not do: the network

Kept local in Loop 001 and Loop 002. Before the engine is reachable from a network, each of these
is a known hole, to be closed in the hardening loop:

| Where | Why it is unsafe on a network |
|---|---|
| everything | plain HTTP; one bearer token carries the owner's full rights; no limit on failed attempts |
| `POST /mcp` | refuses every peer that is not local, so a proxy on the same machine makes every caller local |
| `POST /mcp` | tokens are unsalted hashes without expiry and are also written in clear to a file for the relay; no limit on the size of a request or on reads; `search` can spend the model key |
| a client's `direct` flag | removes the owner's approval for that client |
| `/data/import`, backup settings, `/packs/import`, folder import | read or write any path of the server |
| restore, start fresh | destructive, behind a fixed word in the request |
| `/system/shutdown`, `/system/status`, `/health` | stops the service; shows paths; `/health` answers without a token |
| the activity of calls | in memory only: no durable audit of who called what |

The source's own notice says it: the present token « is not security ». Archivist's README says
the same until the loop that changes it.

## Left to the owner

1. **What comes back first among what is left out.** The chat with the archivist, voice memos,
   the capture of a page, missions, the engine as a client of other MCP servers: each can return
   in a loop of its own.
2. **How Second Brain GD becomes a client.** The desktop app uses the voice, the agent room, the
   browser extension and the installer, which stay in its repository. Whether they sit on top of
   Archivist as a layer or call it over HTTP is the subject of the loop that adapts the app.
3. **The language of the archivist.** Its prompt and its receipts are in French today.
4. **The licence.** MIT is assumed, as the source; the source's copyright line is kept.
