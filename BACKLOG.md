# Backlog · Archivist

What is left, in order. A line marked *(owner)* comes from the owner; the rest is proposed.

## Next

Capture from the panel was Loop 005, the preparation for going public Loop 006 and the view of
the costs Loop 007 and the conversation with the archivist Loop 008 (done; the repository is public since 2026-12-01). The order the owner gave on
2026-12-01: isolation and hardening
(to be defined together), then Second Brain GD running on this engine.

1. **Isolation and hardening** *(owner, 2026-11-30)*: before
   any exposure. The model call leaves the event loop and the write transaction; TLS or a
   documented front; tokens that are salted and expire; a limit on failed attempts and on reads;
   routes that take server paths closed or confined; the proxy question
   (`/mcp` trusts the peer address); a restore that was tried; the owner token out of the engine's environment; one Brain kept apart
   from another (today every engine runs as the same user and can read every folder); the fetch of
   a web address checks every host it is redirected to (today the first only); the paths a capture
   may read. The list is
   at the end of `docs/extraction-inventory.md`.
2. **A deployment on one cloud machine** *(owner, 2026-11-30; a machine that costs money
   needs the owner's go)*: what belongs here is generic: an image, a
   guide to host it oneself, a volume, what a stop does. Anything beyond that is outside this
   repository *(owner, 2026-11-30)*.
3. **After the join to GitHub** *(owner; pushed 2026-11-30, private)*: the CI was read and passes since 2026-12-01; look at the dependency updates Dependabot opened; the copyright
   holder's line, actions pinned by commit, a secret scanner, a format check and a type check in
   CI, `tools/` and `quality/` linted there.

## Then

5. **Search at size**: with real vectors a search at 10,000 items costs about 440 ms for the
   vector part, and related ideas cost the square of the size. Measure end to end with real
   vectors, then decide on an index.
6. **Second Brain GD runs this engine** *(owner: one source of truth)*: until then two copies of
   the engine exist, and the fixes of Loop 001 and 002 are in this one only.
7. **Product questions for the owner**: the same content under another title; contradictions;
   a correction that supersedes an earlier item; the language of places; the links the quality
   cases missed (two items filed in the same place and not linked).

## Could come back from the desktop app, each in a loop of its own

- The conversation with the archivist (the chat and its tools).
- Voice memos (they only need transcription).
- The capture of a page, redone as an authenticated call.
- Background jobs (missions) and the engine as a client of other MCP servers.
- The reading of the provider's invoices.

## The manager, after Loop 003

- Try the panel in other terminals: Windows Terminal, macOS, over SSH; the clipboard keys.
- A long name in a confirmation; long paths at 80 columns; follow the terminal's own theme.
- The key dialog against the real provider; a key that could not be checked is kept.
- « can file » on the Brains screen when Brains differ; the first-run guide in search and in a
  backup's count; `archivist key set` on a stand-in Brain is not blocked.
- Move, link or trash an item from the Library, through the archivist's door.
- The journal of calls: pages, filters and figures in the panel (it shows the latest fifty), a plain command
  (`archivist calls`), the number of days kept set from the panel; a ceiling on its rows, for an agent that loops.
- `--new-port` in the panel.
- Issuers (Loop 014): in the panel; the three choices proposed to the owner (the word, the limit of live accesses,
  what revoking one does to its accesses); whether an issuer may list the accesses it made; making and revoking an
  access as lines of the journal of calls; their tokens with the hardening of every token (expiry, salt).
- A version that changes with the engine: `GET /health` answers 0.1.0 for every commit since the first pre-release,
  so a program cannot tell which engine it talks to *(the owner decides when a version is cut)*.
- Deleting a project's data from the manager, with a confirmation that names the folder
  (today « remove » only takes it off the list).
- Refresh without `/health` writing to the database; several busy Brains slow a refresh.
- `archivist serve` on a folder the manager also serves is only warned about.
- The screenshots as PNG need a local browser; only the SVG export is reproducible.

## The conversation, after Loop 008

- Show a citation as a number or a plain title, not between double square brackets.
- A follow-up's sources: keep those the answer rests on first, and fewer found by common words.
- Streaming the answer; a thread kept between two openings, if the owner wants one (it would be
  the first thing the conversation writes).
- More than one case of a note that gives orders with a real model; a large Brain; a question
  whose answer needs more than eight items.
- The conversation screen with the real provider (the real run used the commands).
- The average per item filed should leave the conversation's cost out.
- A way from an answer to an action (capture this answer as a note), through the archivist's door.

## Costs, after Loop 007

- Compare the estimate with the provider's invoice over a real month; a date on the price table
  that warns when it is old; a way to refresh it.
- Who caused a call: a sum by user needs the usage events to name the client.
- An estimate before a folder is captured; a ceiling that can also pause filing, if the owner
  wants one that blocks.
- The picture's description follows the language of the Brain, not French.
- The model that describes pictures and the one that makes vectors are fixed: decide whether the
  owner chooses them too.
- The Costs tab and the ceiling dialog tried in a terminal with the real provider.

## Capture, after Loop 005

- The capture dialog with the real model; a PDF whose pages are pictures, a DOCX with tables, a large
  file; a folder of hundreds, with an estimate of its cost before it starts.
- A typed note is not compared with what the Brain holds: the same note twice is two items.
- Filing a very long note of repeated words is slow (the full-text search for related items).
- A file's item holds a summary: decide with the owner whether the full text should be the item.
- A plain-text page gets the host as its title.
- Stop a folder in the middle of a file, not only between two files.

## Smaller

- A client's first proposal copies the whole database, even with automatic backups off.
- The archivist's filing has no author in the journal.
- `GET /health` writes to the database.
- A key of the environment that holds an accent or a line break is not checked at the start; one given through
  the API is.
- The MCP server name `second-brain`, the starter notes that describe the desktop app.
- The rate limit of proposals is in memory: a restart clears it, and refused proposals count. It reads the wall
  clock: a clock that jumps a minute forward empties it, which likely made its test fail once in Loop 010 (it passed
  six times out of six afterwards).
- The timeline is ordered by time; a clock that steps back misorders it. The rewind is not
  affected.
- The MCP SDK is installed by default as a development group.
- `pydantic` is imported directly and declared only through fastapi; dead names left by the
  split; two unclosed-database warnings on Python 3.13.
- The stdio relay always calls 127.0.0.1.
- Tests that wait or measure by the wall clock (`time.time()`) fail when it jumps; `time.monotonic()` would not:
  the filing in the background in `test_mcp_server.py` is one.
- An undo finds the links to take away by their date: when the clock steps back, it can take away an older link of the
  archivist. Seen in a test, 2 times in 20, on a machine whose clock jumps by 73 seconds.
- A pack: an item whose twin is in the trash counts as already there and is not taken; the fields of a typed item
  (`item_props`) do not travel; when two identical items have different records, only the first one met is kept.
- `GET /brain/graph` keeps the links of an item in the trash: an edge can name an id that is not among the nodes, and
  the weight of the item at its other end counts it. The whole graph comes in one answer, with no limit.
- `GET /brain/meaning/map` computes in plain Python and keeps its result in memory only: about 1, 3 and 8 s the first
  time at 300, 1,000 and 3,000 items (made-up vectors of 1,536 numbers, three runs at once), then at once until a
  vector changes.
- Compare the engine's price table with the provider's invoice; count the vectors in the usage.
- Open a copy of a real Brain made by the desktop app; the key routes over HTTP; Tesseract.
- OAuth for incoming clients does not exist: the clients that only accept it cannot connect. What one of them asks
  was read, not built: [docs/remote-assistant.md](docs/remote-assistant.md).
