# The engine's HTTP API

Reference: one engine started by hand, its owner token, and its routes by group. Everything the
panel and the plain commands do goes through this API. The routes were read from the code
(`archivist/api/`, `archivist/assistant/routes.py`, `archivist/sources/routes.py`); the engine
publishes no OpenAPI document. A first run by hand is recorded in
[first-run-transcript.md](first-run-transcript.md).

**Local only.** The engine binds a loopback address and speaks plain HTTP. One owner token gives
full rights, including routes that read and write paths of the machine and routes that replace
the whole content. Do not expose it: see [SECURITY.md](../SECURITY.md).

## One engine by hand

You need `curl` and `openssl`.

```bash
export ARCHIVIST_API_TOKEN="$(openssl rand -hex 32)"
uv run archivist serve &
curl -s --retry 10 --retry-connrefused -X POST http://127.0.0.1:8765/mcp/clients -H "Authorization: Bearer $ARCHIVIST_API_TOKEN" -H "Content-Type: application/json" -d '{"name": "my agent", "level": "propose_items"}'
```

1. `ARCHIVIST_API_TOKEN` is the **owner's** token, the one the management routes ask for. With
   `serve` it is required: without it the start stops with one line that names the variable.
2. `uv run archivist serve` creates the data folder (`~/.local/share/archivist` unless
   `ARCHIVIST_HOME` says otherwise), applies the schema and listens on `http://127.0.0.1:8765`.
   **This data folder is the manager's home**: a Brain served this way is the one the panel
   offers to adopt. Do not run `serve` on a folder while the manager runs an engine on it.
3. The last command creates an MCP client. Its answer holds the client's `id` and its `token`
   (`sbmcp_…`), **shown once**. The database keeps only its hash; a copy for the stdio relay is
   written to `<data folder>/mcp/<id>.token`, readable by you only, and removed when the client
   is revoked.

Stop the engine with `kill <pid>` (the pid is in `<data folder>/runtime/server.json` while it
runs) or `POST /system/shutdown` with the owner's token.

A proposal from a client waits for the owner, unless the client is marked `direct` (« trusted »
in the panel):

```bash
curl -s http://127.0.0.1:8765/mcp/proposals -H "Authorization: Bearer $ARCHIVIST_API_TOKEN"
curl -s -X POST http://127.0.0.1:8765/mcp/proposals/<proposal id>/approve -H "Authorization: Bearer $ARCHIVIST_API_TOKEN"
curl -s -X POST http://127.0.0.1:8765/mcp/clients/<client id>/level -H "Authorization: Bearer $ARCHIVIST_API_TOKEN" -H "Content-Type: application/json" -d '{"level": "propose_items", "direct": true}'
curl -s -X DELETE http://127.0.0.1:8765/mcp/clients/<client id> -H "Authorization: Bearer $ARCHIVIST_API_TOKEN"
```

The last one revokes the client: its token is refused at once.

## Who may call what

| Caller | Header | Routes |
|---|---|---|
| anyone on this computer | none | `GET /health` |
| an MCP client | `Authorization: Bearer <client token>` | `POST /mcp` only, and only from a local address |
| an issuer | `Authorization: Bearer <issuer token>` | `POST /mcp/clients` and `DELETE /mcp/clients/{id}` only, within its bounds, and only from a local address: see [Issuers](#issuers) |
| the owner | `Authorization: Bearer <owner token>` | everything else |

A missing or wrong owner token gets 401. An issuer's token is a wrong token on every route but its two. A body or a parameter the engine refuses gets 422 with what is
wrong and where (`type`, `loc`, `msg`, or one sentence), never the refused value.

## Routes

Bodies are JSON. Where this page gives no body, read the handler: most of the `/brain` routes
came over from the desktop app as they were, and the manager uses only a few of them.

### System

| Route | |
|---|---|
| `GET /health` | no token; the state of the service and of the database, the version, the instance id, the uptime. It also writes the service status to the database |
| `GET /system/status` | the address and port, the process (memory), the system, Python and its virtual environment, the database's path and schema version |
| `GET /system/storage` | the size of what the data folder holds |
| `GET /system/events?limit=` | the engine's recent events |
| `POST /system/shutdown` | stops the engine |

### MCP, clients and proposals

| Route | |
|---|---|
| `POST /mcp` | the MCP endpoint, with a client's token: see [mcp.md](mcp.md). `GET /mcp` answers 405 (no event stream), `DELETE /mcp` 204 |
| `GET /mcp/status` | the clients, their activity, and how many proposals wait |
| `GET /mcp/calls?limit=&before=&since=&until=&client=&tool=&outcome=` | the journal of the clients' calls, one page, newest first: see [below](#the-journal-of-calls) |
| `GET /mcp/calls/stats?days=N&until=YYYY-MM-DD` | its figures over a range of days: total, by client, by tool, by day, by hour |
| `GET /mcp/calls/keep` | how many days of calls this Brain keeps (`keep_days`, 90 at first) and since when the journal is complete (`complete_since`) |
| `PUT /mcp/calls/keep` | body `keep_days` (1 to 3650). Lowering it deletes at once what is older; `deleted` says how many |
| `GET /mcp/clients` | the clients: id, name, level, direct, calls, last seen, revoked or not, and which issuer made each (`issuer_id`, `issuer`; null: the owner) |
| `POST /mcp/clients` | a new client; body `name`, `level` (`read` by default). The answer holds the token, once. Also open to an [issuer](#issuers) |
| `POST /mcp/clients/{id}/level` | body `level`, and `direct` (true: its proposals are filed without approval) |
| `DELETE /mcp/clients/{id}` | revokes the client. Also open to an [issuer](#issuers), for a client it made |
| `GET /mcp/issuers` | the issuers that are not revoked: id, name, `level`, `direct`, `max_live`, and what each did (`made`, `live`, `refused`, `last_refusal`, `last_used`). Never a token |
| `POST /mcp/issuers` | a new issuer; body `name`, `level` (`propose_items` by default), `direct` (false by default), `max_live` (20 by default, 1 to 500). The answer holds the token, once |
| `DELETE /mcp/issuers/{id}?accesses=revoke\|keep` | revokes the issuer, and the live clients it made with it (`revoke`, the default) or not (`keep`). The answer lists them: `accesses_revoked`, `accesses_kept` |
| `GET /mcp/proposals?status=` | proposals; `pending` by default, `all` for every status |
| `POST /mcp/proposals/{id}/approve`, `…/reject` | decides one proposal; the id `all` decides every pending one |
| `GET /mcp/filing` | the archivist filing approved items in the background: how many, how far |

### Issuers

An issuer is a token for a program that starts agents and gives each one its own client. It can do two things: make
a client, and revoke a client it made. The owner fixes its bounds when he makes it, and they never change:

| Bound | Body field | What it means |
|---|---|---|
| the level | `level` | the widest level of a client it may make. A client asked narrower is made as asked; one asked wider is refused (403), not narrowed |
| the trust | `direct` | every client it makes takes it. A `direct` in the program's request is not read |
| the limit | `max_live` | how many of its clients may be live at once. One more is refused (429) until one is revoked |

```bash
# the owner, once: the answer holds the issuer's token (sbiss_...), shown this one time
curl -s -X POST http://127.0.0.1:8765/mcp/issuers -H "Authorization: Bearer $ARCHIVIST_API_TOKEN" -H "Content-Type: application/json" -d '{"name": "agent launcher", "level": "propose_items"}'

# the program, for each agent: the same two requests the owner would send, with the issuer's token
curl -s -X POST http://127.0.0.1:8765/mcp/clients -H "Authorization: Bearer $ISSUER_TOKEN" -H "Content-Type: application/json" -d '{"name": "launcher · session 1", "level": "propose_items"}'
curl -s -X DELETE http://127.0.0.1:8765/mcp/clients/<client id> -H "Authorization: Bearer $ISSUER_TOKEN"
```

What an issuer's request gets:

| Request | Answer |
|---|---|
| `POST /mcp/clients`, a level within its own | 200: `id`, `name`, `level`, `token`… as for the owner, without `token_file`: the token of a client an issuer made is written nowhere |
| …a level wider than its own | 403, with a sentence that names its level |
| …a level that does not exist | 422 (the owner token gets a `read` client there, as before) |
| …one more than its limit | 429 |
| `DELETE /mcp/clients/{id}`, a client it made | 200 `{"revoked": id}`, also when asked twice |
| …any other id | 404, the same whether a client has this id or not |
| any other route, `/mcp` included | what a wrong token gets there |
| any request from an address that is not local | 403 |

A refusal is counted on the issuer (`refused`, `last_refusal`), so the owner sees a program that asks for more than
it was given. Revoking an issuer refuses its token at once. An issuer cannot list anything, its own clients
included: the program keeps the ids it was given.

### The journal of calls

One row per `tools/call`, in the Brain's database, written when the call ends. It survives a restart.

A call has `id`, `at` (when it ended, UTC), `client` (its name that day), `client_id`, `tool`, `ms`,
`size` (bytes of the tool's answer), `ok`, `outcome` and `reason`. The outcomes: `ok`; `refused`, the
engine said no (the client's level, an unknown tool, a wrong argument, a proposal the door refuses, a
revoked token); `failed`, the tool broke.

- **Pages.** `limit` is 50 at first, 500 at most. `next` is what to give as `before` for the page after,
  and is null on the last one: calls that arrive meanwhile never shift the pages. `total` counts what the
  filters match, `kept` the whole journal. `active` lists the calls under way.
- **Dates.** `since` and `until` are UTC days (`2026-12-22`, both included) or instants with their offset
  (`2026-12-22T00:00:00-05:00`; as an `until`, not included), so that a caller can ask for a day of its own clock.
- **Filters.** `client` is an id or a name, `tool` a name, `outcome` one of the three.
- **Figures.** `days` is 1 to 366 (30 at first), ending today or on `until`, UTC. Each line has `calls`, `ok`,
  `refused`, `failed`, `ms`, `size` and `avg_ms` (null with no call). `by_day` and `by_hour` have every day and
  every hour, one with no call as zeros; `by_hour` stops at the hour under way and is null when the range is
  longer than 31 days. The parts add up to `total`. A zero before `complete_since` means not kept, not « no call ».
- **How long.** Today and the `keep_days` days before it. What is older is never shown; it is deleted at the
  engine's start, at the first call of a new day and when the number is lowered.
- **What it does not hold:** the arguments of a call and what it answered. `reason` is the sentence the client
  got, which can repeat the name of an item, a place or a tool. The protocol's other messages (`initialize`,
  `tools/list`) are not calls. A token that was never issued leaves nothing; a revoked client's request leaves
  one refused row.
- **With the backups.** The journal is in the database: a backup holds it, a restore brings back the journal of
  that day, and « start fresh » empties it.

What it costs at size is in [scale.md](scale.md#the-journal-of-calls).

### The model key

| Route | |
|---|---|
| `GET /keys/openai` | whether a key is set (`configured`) and where it comes from (`source`: `file`, `env` or `none`), its last four characters (`hint`), and `brain_only`, true when a key of the environment is ignored; never the value |
| `PUT /keys/openai` | body `api_key`; the provider checks it before it is kept |
| `POST /keys/openai/test` | asks the provider whether the key in use is accepted |
| `DELETE /keys/openai` | removes the saved key |

### The archivist

| Route | |
|---|---|
| `GET /assistant/status` | whether a model is configured, the provider, the settings |
| `GET /assistant/usage?day=YYYY-MM-DD` | the day's model calls, tokens and estimated cost, in UTC; an estimate from a price table in the code, not an invoice |
| `GET /assistant/costs?days=N&until=YYYY-MM-DD` | the same sums over a range of days (1 to 366, ending today or on `until`, UTC): `total`, `by_day` (every day, a day with no call as zeros), `by_kind`, `by_model`, `items_filed`, `per_item_usd`, the calls with no price (`unpriced`), the calendar `month` under way, the `ceiling`, and `prices` (the table and the day it was read). Read only; one query reads the events of the range |
| `PUT /assistant/costs/ceiling` | body `monthly_usd`: an amount above 0 (at most 100000), or `null` for none. Kept in the settings table. It is only compared with the month's estimate to warn (`level`: `none`, `ok`, `warning` from 80 percent, `over` from 100): no call is refused because of it |
| `POST /assistant/ask` | a question answered from what the Brain holds. Body: `question` (1 to 2,000 characters) and `thread`, the turns before, oldest first, each `{question, answer, sources: [item ids]}` (at most 20; the last 6 go to the model). The engine searches by words and by meaning (items and the passages of their documents), adds the items of the previous answer, and makes one call to the model chosen for filing (`assistant_classify_model`, with its fallback) with the passages, sent apart from the rules as data. Returns `answer`, `answered`, `notice` (why there is no answer: no key, or the model failed, with the engine's sentence), `model`, `searched` (`words`, `meaning`), `sources` (`n`, `id`, `title`, `place`, `place_kind`, `type`, `updated`, `match`: meaning, words, document or thread, `cited`: whether the answer writes its exact title in `[[ ]]`, `excerpt`), `calls` and `estimated_cost_usd` (an estimate). Writes nothing but the usage events (kind `ask`, shown as « conversation », and the search's vectors), after the answer: no transaction and no lock is held while the model answers. Keeps no conversation. Without a key: no call, and the sources are what the search by words found |
| `PATCH /assistant/settings` | the models and a few settings |
| `POST /assistant/classify/{item id}` | the archivist files one item |
| `GET /assistant/actions?limit=` | the journaled actions |
| `POST /assistant/actions/{action id}/undo` | undoes one |

### Sources: files and web pages

| Route | |
|---|---|
| `POST /sources/file` | body `path`; optional `space_id`, `job`, `capture`. Reads a file of the machine, keeps the original, makes an item. The path is read with your rights, wherever it is |
| `POST /sources/url` | body `url`; the same options. Fetches a public page; local and private hosts are refused, the first host only is checked |
| `GET /sources` | the sources, the state of the vectors, the file types the engine reads |
| `DELETE /sources/{id}` | removes one |
| `GET /sources/progress/{job}` | how far a long intake is |
| `POST /sources/{id}/reread` | a scanned PDF read again by the vision model |
| `GET /sources/ocr` | which local OCR this machine has, and the current mode |
| `GET /sources/search?q=&limit=` | search in the text of the documents |
| `POST /sources/embeddings/retry` | tries again the vectors that failed |

`capture: true` marks the owner's own capture: the journal then names the owner as the author.
The manager sets it; then it calls `POST /assistant/classify/{item id}`.

### The Brain: reading

| Route | |
|---|---|
| `GET /brain/overview` | counts, places, latest items, the Inbox, without recording a visit |
| `GET /brain/briefing` | the same kind of summary for the desktop app; it records a visit |
| `GET /brain/places` | every place with its kind and its counts |
| `GET /brain/items?place=&page=` | the items of one place, a page at a time, newest first |
| `GET /brain/items/{id}` | one item |
| `GET /brain/items/{id}/history` | who brought an item and what was done to it since |
| `GET /brain/search?q=&limit=` | search by words, and by meaning when a model is set |
| `GET /brain/notes`, `GET /brain/notes/{id}`, `GET /brain/notes/{id}/related` | items as the desktop app reads them, and the related ideas of one |
| `GET /brain/spaces`, `GET /brain/spaces/{id}/card` | places as the desktop app reads them |
| `GET /brain/graph`, `GET /brain/path?a=&b=` | the graph of links; a path between two items |
| `GET /brain/structure`, `GET /brain/today`, `GET /brain/feed?limit=` | the places with their open tasks; what is due in the coming days; the newest items first |
| `GET /brain/table?type=&place=&q=`, `GET /brain/types` | typed items as rows, and the types |
| `GET /brain/timeline?author=&limit=` | the timeline of changes: actions and restore points, newest first, and who made them |
| `GET /brain/meaning/status`, `GET /brain/meaning/map` | the state of the vectors, and a map of them |
| `GET /brain/context`, `GET /brain/tasks`, `GET /brain/checklists` | the current context, tasks, checklists |

### The Brain: writing

These write as the owner, around the archivist's proposals. The manager uses `POST /brain/notes`
for a captured note and nothing else of this list.

| Route | |
|---|---|
| `POST /brain/notes`, `PATCH /brain/notes/{id}`, `DELETE /brain/notes/{id}` | an item: create (body `title`, `body`, optional `space_id`, `kind`, `capture`), change, send to the trash |
| `POST /brain/spaces`, `PATCH /brain/spaces/{id}`, `DELETE /brain/spaces/{id}`, `POST /brain/projects` | places; removing one sends its items back to the Inbox |
| `POST /brain/items/{id}/props`, `POST /brain/types` | an item's fields, a new type |
| `POST /brain/related/{a}/{b}/{choice}` | the owner's choice about two related items |
| `PUT /brain/context` | the place the next items are filed with in mind |
| `POST /brain/timeline/points`, `POST /brain/timeline/rewind` | a restore point; go back to a moment, every action after it undone |
| `POST /brain/import/scan`, `POST /brain/import/run`, `POST /brain/import/stop` | the import of a folder of Markdown, Obsidian or Logseq notes: preview, run, stop. They take a path of the machine |
| `POST /brain/table/views`, `DELETE /brain/table/views/{name}`, `POST /brain/grocery` | saved table views; a grocery list from recipes |
| `POST /brain/tasks`, `PATCH /brain/tasks/{id}`, `POST /brain/checklists`, `POST /brain/checklists/{id}/items`, `PATCH /brain/checklist-items/{id}`, `DELETE /brain/checklist-items/{id}`, `POST /brain/checklists/{id}/clear` | tasks and checklists |

### Data and backups

| Route | |
|---|---|
| `GET /data/backups` | the last backup, the destination, the schedule, the list |
| `POST /data/backups` | back up now |
| `PUT /data/backups/settings` | body `destination` (a path of the machine), `every_hours`, `enabled` |
| `POST /data/backups/{id}/verify` | reopens one backup and checks it |
| `POST /data/backups/{id}/restore` | body `{"confirm": "RESTORE"}`: a verified safety copy first, then the content is replaced |
| `POST /data/fresh` | body `{"confirm": "START FRESH"}`: a verified safety copy first, then a new Brain |
| `POST /data/export` | everything in one file, to move to another computer |
| `POST /data/import` | body `path`: a backup file read into this Brain's backups, ready to restore |

### Packs

A pack is a selection of a Brain exported to a file, imported elsewhere as a layer.

| Route | |
|---|---|
| `POST /packs/preview`, `POST /packs/export` | preview and export a selection; what came in as a layer leaves like the rest, and the pack does not say which layer it was |
| `POST /packs/import` | import a pack as a layer; body `path`. All of it or nothing in the database. Its `counts`: `items` taken, `duplicates` (same title and text as an item already in the Brain, not taken), `repeated` (the pack holds the item more than once: taken once, with the first record met), `vectors_copied`, `re_embed` (another model: the vectors are computed again) |
| `GET /packs/layers`, `PATCH /packs/layers/{id}`, `POST /packs/layers/{id}/merge`, `DELETE /packs/layers/{id}` | the layers: list, change, merge into the Brain, remove |
