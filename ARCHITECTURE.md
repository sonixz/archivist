# Architecture · Archivist

How the engine and its manager are built, as they stand after Loop 005. Every statement here was read in the code
of this repository or seen in a run; what is an assumption says so. The file-by-file origin of
each part is in [docs/extraction-inventory.md](docs/extraction-inventory.md).

## Context

```mermaid
flowchart LR
  owner["Owner, in a terminal"]
  agent["Agent with an MCP client"]
  launcher["Program that starts agents (optional)"]
  relay["stdio relay"]
  subgraph machine["One machine, loopback only"]
    manager["Manager: panel and plain commands"]
    engine["Archivist engine: one process per Brain"]
    folder[("Data folder of that Brain: SQLite, originals, backups")]
  end
  model["Model provider (optional)"]
  owner --> manager
  manager -- "management API, owner token" --> engine
  agent -- "POST /mcp, client token" --> engine
  launcher -- "make a client, revoke its own: issuer token" --> engine
  launcher -. "hands each agent its client token" .-> agent
  agent -. "a client that only starts a command" .-> relay
  relay -- "POST /mcp" --> engine
  engine --> folder
  engine -- "HTTPS, the owner's key" --> model
```

*Scope: who talks to the engine and what it talks to. Last reviewed: 2026-12-24.*

Everything inside the box runs on one machine and listens on a loopback address only: that box is
the trust boundary today. Three kinds of callers reach an engine, with three kinds of tokens: the
manager, which holds the owner token of each engine it started and opens the management routes
with it; each agent, whose token carries a level; and, since Loop 014, a program that starts
agents, to which the owner gave an issuer: a token that opens two routes only, to make a client
for an agent and to revoke a client it made, up to a level, a trust and a number the owner fixed
(`archivist/mcp/issuers.py`, two tables of migration 0022). The program is drawn outside the box
because it is not part of this repository; it runs on the same machine, since an issuer is
refused from any other address. The owner can still call the management API
directly (`archivist serve`, then curl). The only
call that leaves the machine goes to the model provider, with the owner's key, to file an item or
compute a vector; without a key the engine makes no outside call. Left out: the fetch of a web
page when the owner imports one, which also leaves the machine.

## Parts

```mermaid
flowchart TB
  subgraph api["archivist.api"]
    server["server: start, configuration"]
    routes["routes: /mcp, /brain, /data, /packs, /sources, /assistant, /keys, /system"]
  end
  subgraph mcp["archivist.mcp"]
    mcpserver["server: JSON-RPC, clients, tools"]
    proposals["proposals: check, store, apply, reject"]
  end
  subgraph brain["archivist.brain"]
    store["store: items, places, links, search"]
    archivist["archivist: files one item"]
    meaning["meaning: vectors, related items"]
    timeline["timeline: journal, restore points, rewind"]
  end
  assistant["archivist.assistant: model client, journal, undo, actions"]
  sources["archivist.sources: intake, extraction, originals"]
  backups["archivist.backups"]
  db[("archivist.database: SQLite, 20 migrations")]
  routes --> mcpserver --> proposals --> archivist
  routes --> store
  routes --> backups
  routes --> sources
  archivist --> assistant
  timeline --> assistant
  archivist --> store
  meaning --> assistant
  store --> db
  proposals --> db
  backups --> db
  sources --> store
```

*Scope: the packages and who calls whom. Last reviewed: 2026-11-30.*

| Part | Role |
|---|---|
| `archivist.api` | The FastAPI application and the start command. `config.py` checks every environment variable before the server starts. |
| `archivist.mcp` | The MCP server (`server.py`), the proposals (`proposals.py`), the journal of calls (`calls.py`) and the stdio relay (`relay.py`). |
| `archivist.brain` | The store, the archivist, vectors, the timeline, typed items, tables, packs. |
| `archivist.assistant` | The one model client (`llm.py`, with its fake), and the engine half of the source's assistant: settings, journal, snapshot, undo, classify, the model call with fallback (`core.py`), and the journaled actions (`actions.py`). |
| `archivist.sources` | Intake of pages, documents and folders; kept originals by content hash. |
| `archivist.backups` | Snapshots checked after they are made, rotation, restore, export. |
| `archivist.keystore` | The model key: a private file of the data folder, or the environment. |
| `archivist.database` | Connection, the migrations (package data; twenty of the source, then ours), settings, events. |

The arrows hide one thing on purpose: several packages import each other inside functions
(brain and sources, brain and assistant). At the top of the files that would be a circle; the
imports stay where the source put them, and a test walks every one of them.

## The manager

```mermaid
flowchart TB
  panel["Panel (Textual): Brains, Environment, tabs of one Brain"]
  cli["Plain commands: status, projects, users, proposals, key, items, backups, capture, costs, ask, chat"]
  subgraph core["archivist.manager, no screen"]
    registry["Registry: projects.json, lock"]
    process["Processes: start, stop, state"]
    client["HTTP client of the engine's routes"]
  end
  tokens[("Owner tokens, one file per running engine")]
  e1["Engine of Brain A, 127.0.0.1:8765"]
  e2["Engine of Brain B, 127.0.0.1:8766"]
  d1[("brains/a")]
  d2[("brains/b")]
  panel --> core
  cli --> core
  process --> tokens
  process -- "starts, detached" --> e1
  process -- "starts, detached" --> e2
  client -- "HTTP, owner token" --> e1
  client -- "HTTP, owner token" --> e2
  e1 --> d1
  e2 --> d2
```

*Scope: the manager and the engines it starts, on one machine. Last reviewed: 2026-12-01.*

The manager is a second program in the same package, and the engine does not know it exists:
nothing outside `archivist/manager/` imports it, and Textual is imported only under
`archivist/manager/panel/`, inside a function (a test walks the imports; another starts the
commands with the library made impossible to import). The panel and the plain commands are two
faces of the same functions, so what one does the other does.

A project is a line of `projects.json`: a name, a folder under the manager's home, a port. Starting
it launches `archivist.api.server` as a detached process with its data folder, its port from 8765
upward, the address 127.0.0.1 and a new owner token, which is written to a file readable by the
user only and removed at the stop. The manager never opens a Brain's database: everything it shows
or changes goes through the engine's HTTP routes. The state of a Brain is read, not stored: the
process is recognised by its pid and its start ticks in `/proc`, then asked for `/health`;
a process that is alive and does not answer in time is « busy ».

The model key of a Brain goes from the keyboard (a masked field, or standard input for the
command) to that engine's `/keys/openai` route, which asks the provider and keeps the key in a
private file of the Brain's folder. The manager never stores it and never opens that file. The
Library and Data tabs only read, through `/brain/places`, `/brain/items`, `/brain/search`,
`/system/storage` and `/backups`; a restore is the engine's, which keeps a copy of the present
content first.

A capture by the owner (a note, a file, a folder, a web address) is two calls to that Brain's
engine: the intake route (`/brain/notes`, `/sources/file`, `/sources/url`) with `capture` set,
which makes the item in the Inbox and writes « created » by `owner` in the journal, then
`/assistant/classify`, where the archivist files it. A folder is walked by the manager and given
file by file; the engine's vault import is not used, because it goes around the archivist. With
no model the item waits in the Inbox and is filed when a key is saved. The path of a file is read
by the engine, which runs as the same user on the same machine.

Engines outlive the panel on purpose: agents keep reaching their Brains. Left out of the diagram:
the adoption of a Brain that existed before the manager, whose folder is the home itself.

## From a proposal to a filed item

```mermaid
sequenceDiagram
  participant A as Agent
  participant M as MCP server
  participant P as Proposals
  participant O as Owner
  participant R as Archivist
  participant L as Model
  A->>M: tools/call propose_item
  M->>P: check level, rate, title, size
  P-->>A: receipt, status pending
  O->>P: approve
  P->>R: restore point, item in the Inbox, journal
  R->>L: one call for the place, themes and links
  L-->>R: a proposal with a confidence
  R-->>P: filed, or kept in the Inbox with a question
  A->>M: tools/call my_proposals
  M-->>A: receipt, status applied
```

*Scope: one proposed item from a client that is not trusted. Last reviewed: 2026-11-30.*

The agent gets its first answer before anything is written to the store: a proposal is a row
waiting for a decision. A client the owner marked `direct` skips the owner's step and nothing
else. The archivist makes exactly one model call per item; under a confidence of 0.6, or with no
model at all, the item stays in the Inbox and the receipt says why. A duplicate is refused twice over: when it is proposed and again when it is approved, by the
item's title and by the title it was first proposed under. An item left in the Inbox for lack of a
model is filed when one arrives, at the start or when a key is saved, twenty-five at a time. Left out: `propose_change`
(move, link, unlink, set fields, trash), which goes through the same checks and the same journal.

## Constraints and trade-offs

- **One user of the machine runs everything.** The manager's engines are separate processes and
  folders, not isolated from each other: same user, same files within reach. Separation worth the
  name belongs to the hardening work.
- **The manager was tried on Linux only.** It recognises an engine by `/proc` where that exists
  and falls back to the start time the system reports elsewhere; that path never ran.
- **One process, one Brain.** Rate limits (sixty proposals a minute, five hundred a day per
  client), the filing queue and some caches live in the process. Two processes on one data folder
  would not share them.
- **SQLite and plain files.** One folder holds everything, which is what makes backup, export and
  self-hosting simple. Search by meaning compares every vector in plain Python: there is no index.
  How far that goes was not measured.
- **Loopback only.** The start refuses any other address, and `/mcp` refuses a peer that is not
  local. Behind a proxy on the same machine every caller would look local, which is why the
  README forbids it.
- **Compatibility with the source.** The twenty migrations are byte for byte the source's (their
  checksums are recorded in every Brain and in a test), and the names baked into data stay:
  `second_brain.sqlite3`, the backup and pack format ids, the MCP server name `second-brain`.
  Environment variables are `ARCHIVIST_*`, with the source's `SBGD_*` still read.
- **A question is one search and one model call.** `archivist/assistant/conversation.py` reads
  (items by words and by meaning, passages of documents, the items of the previous answer),
  closes its connection, calls the model chosen for filing with the rules alone in the system
  message and the passages as data after the question, then writes the usage events. It has no
  tool and writes nothing else; the thread is sent by the client each time, so the engine keeps
  no conversation. In the panel the question runs in a thread of its own, so leaving the screen
  does not lose the answer.
- **Costs are an estimate made by the engine.** Each model call that gets an answer writes one
  usage event (kind, model, tokens read and written) in the database; the price comes from a
  table in `archivist/assistant/llm.py`, read on a date the engine returns with the figures.
  `GET /assistant/costs` sums a range of days in one query, in whole millionths of a dollar. The
  manager only shows what the engine returns; it never opens a database. The monthly ceiling is
  one setting per Brain, read by the screens to warn; no call is refused because of it. A usage
  event is written after the model's answer, never before, so that no write lock is held during
  a call.
- **What lasts and what does not.** Proposals, receipts and the journal of changes by author are
  in the database. So is the journal of MCP calls since Loop 009 (`mcp_calls`, migration 0021): one
  row per call, written in the call's own transaction, with who, which tool, how long and how it
  ended, never what was asked or answered; kept 90 days unless the owner sets another number. Who
  is connected and which calls are under way stay in memory.

## Known weaknesses

Kept as found, and listed so that nobody is surprised:

- One owner token carries full rights, including routes that read and write paths of the machine
  (import, backup settings, packs) and routes that destroy (restore, start fresh).
- Client tokens are unsalted SHA-256 hashes without expiry; a copy in clear sits in the data
  folder for the relay, readable by the user only.
- An issuer's token is kept the same way (a hash, no expiry) and is a bearer token: whoever reads
  it makes clients within its bounds until the owner revokes it.
- `GET /health` answers without a token and writes the service status to the database; the panel
  calls it every two seconds for each running Brain.
- The owner token of an engine started by the manager is in that process's environment, which the
  same user can read in `/proc`.
- A trusted client's proposal is filed inside its request: the model call runs on the server's
  event loop, with a write transaction open, and the engine answers nobody meanwhile.
- The conversation trusts the model to answer only from the passages and to treat them as data;
  nothing checks an answer against its sources. It cannot act, which bounds what a bad answer does.
- The price table is a constant in the code with the date it was read; an old table gives a wrong
  estimate silently. Usage events do not name the client that caused them.
- The fetch of a web address refuses a local or private host, but checks the first host only: a
  redirect is followed unchecked. A path given to the intake routes is read with the user's
  rights, wherever it is.
- Search by meaning and related ideas compare every vector in plain Python: fine at a thousand
  items, slow at ten thousand with real vectors (`docs/scale.md`).

The full list of what must be closed before any exposure on a network is at the end of the
inventory.
