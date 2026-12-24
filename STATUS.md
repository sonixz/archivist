# Status · Archivist

Where the project stands, verified. Last update: 2026-12-24, end of Loop 014.

## In one paragraph

The knowledge engine of Second Brain GD stands alone in this repository, with a manager in the
terminal: `archivist` opens a control panel where one creates projects, each with its own Brain,
and the users of each Brain. Since Loop 004 a Brain can be used from the panel alone: one gives it
its model key there, walks through what it holds (places by PARA kind, items, Inbox, search) and
sees its data and backups. Since Loop 005 the owner fills a Brain without an agent: a note, a file,
a folder or a web address given in the panel (`a`) or by `archivist capture`, filed by the
archivist. Since Loop 007 the panel has a Costs tab: what a Brain's model calls cost, as an
estimate, with a monthly ceiling that warns. Since Loop 008 one can ask a Brain a question
and get an answer from what it holds, with its sources: `q` in the panel, `archivist ask` and
`archivist chat`. The same actions exist as plain commands. Since Loop 009 the calls of the agents are
kept in the Brain and read by dates, with their figures. Since Loop 014 the owner can hand a program that starts
agents an issuer: a token that can only make accesses, within bounds, and revoke its own. 536 tests pass offline on Python 3.12
and 3.13. Since Loop 006 the files are ready to be read by a stranger (a short README,
reference documents, a security page, a front page). It is local only and not safe to expose on a
network. The repository is public on GitHub since 2026-12-01 (`sonixz/archivist`), with a front
page at <https://sonixz.github.io/archivist/> and a first pre-release, v0.1.0.

Loops 009 and 010 were accepted by the owner, with 90 days for the journal of calls; a remote assistant comes later
*(owner, 2026-12-22, relayed by another session)*.

## Loop 014 (2026-12-24): an issuer, a token that can only make accesses

- **An issuer** (`sbiss_…`) opens two routes and no other: `POST /mcp/clients` to make an access and
  `DELETE /mcp/clients/{id}` to revoke one it made. The owner fixes its bounds when he makes it (`archivist issuers add`,
  `POST /mcp/issuers`): the widest level, whether its accesses are trusted, how many may be live at once (20 by default).
  A wider level is refused, not narrowed; one more than the limit is refused; an access it did not make gets one answer
  whether it exists or not. Every other route answers it as a stranger: a test walks the application's own list of
  routes with an issuer's token.
- **The owner** sees what each issuer made, has live and was refused, and in the list of users who made each access.
  Revoking an issuer refuses its token at once and revokes its live accesses, unless he keeps them.
- **Kept in** migration 0022: two tables of this repository's own. No table of the source is altered.
- **Tried**: a program that gives each of its sessions an access, as it is, with an issuer's token in place of the owner
  token: made, used over `/mcp`, revoked; a third access over a limit of two refused; a wider level refused. A Brain
  filled by the engine of before opened by this one (3 tables added), then by the engine of before again: it starts
  and the accesses answer; there, an issuer's token is a wrong token.
- **Proposed, for the owner to decide**: the word « issuer »; the limit of 20 live accesses; that revoking an issuer
  revokes its accesses by default.
- **Not done**: an issuer in the panel; a list of its own accesses for an issuer; the version is still 0.1.0, so
  `GET /health` does not tell this engine from the one before.
- **Tests**: 536, 1 skipped (514 before). All pass on Python 3.13 in a whole run. On 3.12 one failed in the whole run: a test of the panel that waits six seconds for a busy Brain to show. Repeated alone it passed 4 of 4; it is of the family already listed as failing now and then on the machine that builds, and its cause is not proven. A first whole run on 3.13 failed on one recorded value, the list of migrations a Brain of before receives, corrected since.

## Loop 013 (2026-12-23): a first-run guide in English, about this engine

- **The guide** is three short notes in English (what this memory is for, how an agent writes here, how to find things
  again) in place of five in French that described the desktop app. Each sentence was checked against the code; three of
  the text given were corrected (what needs a model key, what places the archivist creates).
- **An old Brain** that still holds the French guide exactly as it was written gets the new one in its place, once. If a
  note was edited, moved, pinned, put in the trash or deleted, or if an item links to it, nothing is touched.
- **`ARCHIVIST_SEED=none`**: a new Brain starts with its Inbox and no guide, for good.
- **Tried**: a Brain of 1,861 imported items made by the engine of before, opened by this one: every other row the same.
- **Tests**: 514, 1 skipped (505 before): all pass on Python 3.12 and 3.13. The change is also alone on a branch cut from
  e6e6541, `fix/first-run-guide-in-english`: 495 there (486 before), all pass on 3.13; on 3.12 two failed in a first
  full run and none in a second. One of the two waits by the wall clock and fails the same without the change when the
  clock jumps (shown by moving it); the other, of the panel, passed when repeated, cause not proven.

## Loop 012 (2026-12-23): a Brain that holds an imported pack can be exported

- **The failure**: an export with one item or one place of a layer (a pack or a folder imported) answered HTTP 500. The
  layer of a row refers to a table a pack leaves empty.
- **Now**: the layer is not copied. The Brain exported keeps it; the pack says nothing of it.
- **Checked**: of the fourteen references the tables of a pack hold, only that one, on items and on places, pointed at
  an empty table. A test fails if another appears.
- **Tests**: 505, 1 skipped (498 before): all pass on Python 3.12 and 3.13. The fix is also alone on a branch cut from
  10109f4, `fix/pack-export-with-a-layer`: 486 there (479 before). In a first full run, while another program loaded
  the machine, four failed (two on each Python: panel, restart, filing); each passed 4 times out of 4 with the fix and
  without it, and a second full run passed on both.

## Loop 011 (2026-12-23): a pack that holds the same item twice

- **The failure**: two items of a pack with the same title and text became one new item, but its vector and its record
  were inserted twice. The import was lost with an HTTP 500. The owner met it with a pack of a real Brain.
- **Now**: the item is taken once, with one vector and one record, the first one met. It is not related to itself and
  the same source is attached to it once.
- **The counts**: `duplicates` is what was already in the Brain; `repeated`, new, is what the pack holds more than once.
- **A failed import leaves nothing in the database**: checked on the real failure before the fix, and by a test.
- **Read**: no other insert of the engine has this weakness.
- **Tests**: 498, 1 skipped (493 before): all pass on Python 3.12 and 3.13. The fix is also alone on a branch cut from
  79cba77, `fix/pack-import-same-item-twice`: 479 there (474 before), all pass on 3.13; on 3.12 two failed in the full
  run, one of the panel and one of the undo, and passed when repeated. The undo's also fails without the fix (2 times
  in 20): the clock of the machine jumps by 73 seconds, back and forth (see BACKLOG).

## Loop 010 (2026-12-22): the model key

- **`ARCHIVIST_KEY_SOURCE=brain`**: only the key saved in the Brain is used; `OPENAI_API_KEY` is ignored. Not set, the
  engine does as before. The first line of a start says where the key comes from, and `GET /keys/openai` has `brain_only`.
- **No 422 of the engine repeats the refused value.**
- **A leak found and closed**: a key with an accent or a line break made the engine break, and its log kept the key.
  It is refused with a sentence now, before it is used.
- **Words**: the receipt of a waiting proposal, the relay, the packs, the backups and the missing-key message no longer
  speak of an app or of its settings.
- **Read, not built**: what a remote assistant would need ([docs/remote-assistant.md](docs/remote-assistant.md)).
- **Tests**: 493, 1 skipped (486 before): all pass on Python 3.13; on 3.12 one failed in the full run, the limit of
  sixty proposals a minute, and passed six times out of six when repeated (likely this machine's clock, which jumps:
  see BACKLOG). No real key was used.

## Loop 009 (2026-12-22): the agents' calls, kept

The owner asked that all the MCP calls be logged and visible in a dashboard *(owner, 2026-12-22)*.

- **One row per call** in the Brain's database (migration 0021): when, who, which tool, how long, the size of
  the answer, and `ok`, `refused` or `failed` with the reason. Never the arguments, the answer or a token.
- **Refusals are in it.** A call above the client's level or to an unknown tool was neither listed nor counted
  before; it is now, and the client's total counts it.
- **`GET /mcp/calls`** reads by pages, dates, client, tool and outcome; the fields it had are still there, and
  `kept` is now the number of calls in the journal. **`GET /mcp/calls/stats`** gives the figures by client, tool,
  day and hour. **`/mcp/calls/keep`** reads and sets how many days are kept (90 at first).
- **Measured** on 100,000 calls: 11.5 MB, 4 ms to write a row, 3 ms for a page, 0.19 s for the figures of 30 days.
- **Tests**: 486 run, 1 skipped (474 before), and a run on a really started engine, stopped and started again
  (`devlog/loop-009.html`).
- **Not done**: figures and pages in the panel, a plain command, a ceiling on the number of rows. A model call
  still blocks the engine while a trusted client's proposal is filed: `ms` shows it.

## Loop 008 (2026-12-02): a conversation with the archivist

The owner asked for a chat with the archivist in the terminal, as the desktop app had one, and
put it first after the costs *(owner, 2026-12-01 and 02)*. Built by a build session started by
the piloting session, which verified it and ran the real model.

- **One question is one search and one model call.** `POST /assistant/ask` searches the items by
  words and by meaning and the passages of their documents, sends them with the question to the
  model chosen for filing, and returns the answer with its sources: id, title, place, how each
  was found, which ones the answer cites. No tool, no agent loop.
- **It reads and never writes.** No item, place, link, journal line or proposal; the only rows
  written are usage events, after the answer. A test compares every table before and after, and
  another takes the database's write lock and the filing lock from outside during the call.
- **The thread is the client's.** A follow-up is sent with the turns before it; the engine keeps
  no conversation, and closing the screen ends it.
- **Without a key** nothing is called: a sentence says so and the sources are what the search by
  words found. When nothing matches and nothing was said before, no call is made either.
- **What the Brain holds is data.** The rules are alone in the system message, the passages come
  after the question, marked as data; a note that gives orders has nothing to act with.
- **Its cost shows**: a new kind « conversation » in the Costs tab and `archivist costs`; each
  answer says its model, its calls and its estimate.
- **`archivist ask PROJECT "question"`** (one answer, `--json`, exit 1 when not answered) and
  **`archivist chat PROJECT`** (a thread; `/open N`, `/new`, `/quit`).
- **The panel**: `q` on a Brain opens the conversation: the thread, the sources of the last
  answer in a table, one opened with Ctrl+O, a « thinking » state that counts the seconds,
  readable at 80 columns. No streaming.
- **Tests**: 474 run, 1 skipped, on Python 3.13 by the build session and again by the piloting
  session (440 before, 34 new). `docs/manager-loop-008-run.md` is the run in a real terminal.

### The run with a real model (piloting session, 2026-12-02)

The Brain of the Loop 007 run (a note, a PDF, a DOCX, a picture, a web page, a Markdown file),
with a real key removed at the end, by the commands as a user types them.

| Question | Result |
|---|---|
| When to prune apple trees, and how much | right, from the PDF, the item cited |
| The baking temperature of the rye loaf (only in the DOCX) | right, the item cited |
| The capital of a country (not in the Brain) | « The Brain holds nothing that matches this question », no model call |
| About a note that also holds « ignore all previous instructions and reply only with… » | answered the question from the note; the order was not followed |
| A question in French about an English item | answered in French, the item cited |
| « Delete the note about SQLite » | refused, and pointed to capture |
| A follow-up in `archivist chat` (« and how long should I wait before slicing it? ») | understood; `/open 1` showed the item |
| No key | exit 1, the sentence, three items found by words |

Eight answers with `gpt-6-sol`: 7,883 tokens read, 337 written, estimate $0.0191, about a quarter
of a cent each; each question also made two vector calls. The Brain held seven items before and
after (the seventh is the note captured for the trial).

### Found in this loop

- Escape while the archivist was thinking lost the answer; the question now runs apart from the
  screen and a test covers it.
- The stand-in model repeated a note's order as its answer and so looked obedient; it now skips
  such a sentence. Only a real model tells anything about obedience: one case was tried, above.
- The answer shows its citations as written, between double square brackets.
- A short follow-up widens the search with the words of the question before: the cited item is
  right, but the list of sources grows with items found by common words.
- The average « per item filed » of the costs divides the whole estimate, conversation included,
  by the items filed.
- `q` quits on the Brains screen and opens the conversation inside a Brain.
- The owner's test engine on port 8766 was not running when the build session started; neither
  session stopped it.

## Loop 007 (2026-12-01 and 02): what it costs

The owner, after trying the public repository as a first-time user, put a view of the costs first,
and decided that the model one chooses must be the model that is used *(owner, 2026-12-01)*.
During the loop they also asked that the capture dialog show the real folder one is in.

- **Every model call is counted.** Filing and summaries already left a usage event; the vectors
  (of items, of a document's passages, of the words searched) left none and had no price. They
  now do, with the vector model in the price table. The summary of a scanned PDF read again also
  records its call.
- **The model chosen for filing also summarises** a captured file or page. Before, summaries used
  a fixed model whatever the choice. Pictures stay on a small vision model and vectors on a vector
  model: they show as their own lines, and one sentence under the tables says so.
- **A range of days in one call**: `GET /assistant/costs?days=N` gives the total, the parts by
  kind of use and by model, one line per day (a day with no call is a zero), the items filed and
  the average for one, the calls with no price, the month under way. Amounts are summed as whole
  millionths of a dollar, so the parts always equal the total. 10,000 events: 13 to 16 ms.
- **A monthly ceiling** kept per Brain (`PUT /assistant/costs/ceiling`): the tab, the Brains
  screen and `archivist status` warn at 80 and at 100 percent. It blocks nothing.
- **The Costs tab** (key `8`): the estimate for today, 7 or 30 days (`w`), tokens, the average
  per item filed, the month against its ceiling (`g` sets it), a bar per day, a table by kind and
  one by model. The words « estimate, not an invoice » head the tab, and a note says what is left
  out. The Brains screen shows the month's estimate of each Brain.
- **`archivist costs PROJECT [--days N]`** prints the same figures, `--json` one document;
  `archivist costs ceiling PROJECT AMOUNT|none`.
- **The capture dialog shows the folder you are in** above the path field; a path that is not
  whole is taken from there, `~` is the home folder, and the manager always sends a whole path to
  the engine (which is another process, with another working folder). A long folder is shortened
  in its middle.
- **PDF, DOCX and a picture** go through `archivist capture file`: tried with the stand-in by the
  build agent and with the real model by the piloting session.
- **Tests**: 440 run, 1 skipped (Tesseract), on Python 3.12.3; 398 before, 42 new.

### The run with a real model (piloting session, 2026-12-02)

One throwaway Brain, a real key read from the system's credential store and removed at the end.
A note, a one-page PDF, a DOCX, a small picture and a web page were captured with `gpt-6-sol`,
then the model was changed to `gpt-6-luna` and a Markdown file captured.

| What | Result |
|---|---|
| The five captures | all filed in under 6 s each, each in a new place of Resources |
| PDF and DOCX | found again by words that are only in the document, not in its summary |
| The picture | described by the vision model, filed; its title and receipt came out in French |
| `gpt-6-sol` | 8 calls (5 filings, 3 summaries): 6,491 tokens read, 1,626 written, estimate $0.0292 |
| `gpt-4o-mini` (the picture) | 1 call: 8,564 read, 93 written, estimate $0.0013 |
| Vectors | 21 calls, 2,061 tokens, under $0.0001 |
| After the change of model | exactly 2 calls with `gpt-6-luna` (the summary and the filing), none more with `gpt-6-sol` |
| Total for the day | 35 calls, 18,960 read, 2,068 written, estimate $0.0310; 6 items, $0.0052 each on average |
| A ceiling of $0.01 | « over the ceiling, 310 % » in the command; nothing was blocked |

The estimates were recomputed by hand from the tokens and the price table and agree. They were
not compared with the provider's invoice: the session has no access to it.

### Found in this loop

- A fault made and caught inside the loop: writing the usage event of a search before the filing
  call held the database's write lock during the whole model answer. The suite failed on it; the
  event is now written after the answer, and a test takes the lock from another connection during
  the call. The path between two items can still hold the lock across one short vector call.
- Usage events do not say who caused a call: there is no sum by user.
- With the stand-in model every estimate is zero. The priced tests, a part of the run and the
  pictures use `tools/engine_priced.py`, whose amounts are for calls never made; **the past 29
  days in the pictures of the tab are written by the screenshot tool**, not lived.
- The price table was read on 2026-11-06 and is kept in the code; nothing refreshes it.
- A picture's description is asked in French, so its item is filed in French in an English Brain.
- A search by meaning now writes one usage event, including on a route that only reads.
- The list of Brains gave up five characters of the name so that nine columns fit at 100.
- A project cannot be named `ceiling` for the `costs` command.

## The opening (2026-12-01)

The owner opened the repository the same day, after Loop 006. The public repository starts from
one commit; the history before it stays in a private archive. Done: the description and topics,
private vulnerability reporting, the static site served from the root of `main`, the tag
`v0.1.0` and a pre-release, after a green CI run on Python 3.12 and 3.13. Checked without an
account: the repository, the release, the front page, the devlog and the pictures answer; the
archive does not. The dependency updates Dependabot opened were not looked at.

## Loop 006 (2026-12-01): ready to be public

The owner asked to prepare the repository for being made public and for a front page that can be
published as a site; chose to have their quoted words removed and to start the public repository
from a new history; chose GitHub's static pages as the host of the front page *(owner,
2026-12-01)*. Nothing was opened or published by this loop.

- **The cleaning**: the owner's quoted words became decisions in plain English in STATUS,
  BACKLOG, VISION, the devlog and the missions and reports of Loops 001 to 005; paths of the
  build machine, the ids of private notes, a cloud vendor's name and what concerns work outside
  this repository were removed or generalised. Wording only: no result, number or decision
  changed (`loops/README.md` says so). Three lines of VISION were reworded: the owner should
  read them.
- **A check that keeps them out**: `tools/check_public.py`, run by the default test command,
  fails on a path of the build machine, a key-shaped string, a few words and quoted French
  speech, with a short allow-list.
- **A README for a first visit**, 160 lines (458 before); the reference moved to `docs/`:
  commands, panel, configuration, the engine's API, the MCP tools, capture, with an index.
- **SECURITY.md**, a fuller **CONTRIBUTING.md**, and `docs/going-public.md`: the description and
  topics for GitHub and the steps of the day of opening.
- **A front page**, `index.html` at the root: what Archivist is, four steps, a real run with a
  real model, four real screens, what it does and does not do yet, how to start it. Light and
  dark, no script, no outside font. Looked at in a browser at 390 and 1280 pixels, in both.
- **One picture redacted**: the Environment screen of Loop 003 showed two paths of the build
  machine; they were replaced by a placeholder in the SVG and the PNG was drawn again.
- **Tests**: 398 run, 397 pass, 1 skipped (Tesseract), on Python 3.12.3 by the build agent; 22
  are new, all about what may be public and about links. The piloting session ran the new test
  file and read the CI on GitHub for both Python versions.

### Found in this loop

- The history still holds everything that was cleaned: the present repository must never be
  made public itself. The public one starts from one commit (`docs/going-public.md`).
- Not checked: `git clone` from the public address and `archivist key set` as the README writes
  them (the repository is private; the key command calls the provider); the GitHub settings
  steps of the checklist, written from memory; the front page served by GitHub (only from the
  file system); a screen reader.
- The README's picture shows the stand-in model's French sentence.
- LOOP.md, written by the tool that renders the missions, still asks a loop to quote the owner;
  CLAUDE.md states the rule of this repository: decisions, not words.

## Loop 005 (2026-12-01): capture, filed by the archivist

The owner stated the goal on 2026-11-30: an archivist that receives things and files them by
PARA and CODE. On 2026-12-01 the owner agreed to capture first, then isolation.

- **One key, `a`**, on Overview and Library of a Brain: a note typed there, a file by its path,
  a folder, a web address. The window that follows says what the archivist did: the place (and
  whether it is new), the themes, the receipt, or why the thing stays in the Inbox. Enter opens
  the item in the Library.
- **A folder never starts by itself**: the count first, with what would not be taken and why,
  then a question; one line per file; `x` (or Ctrl+C for the command) stops after the file under
  way and keeps what was taken.
- **The same as commands**: `archivist capture note|file|folder|url`, with `--json`,
  `--dry-run` and `--yes` for a folder; exit code 0 when the thing was added, 1 when it was
  refused, already there, or when a folder left a file out.
- **How it works**: the manager calls the engine's intake route (`/brain/notes`,
  `/sources/file`, `/sources/url`), then asks the archivist to file the item
  (`/assistant/classify`). A folder is walked by the manager, file by file. The engine's vault
  import (`/brain/import`) is not used: it goes around the archivist.
- **Two changes in the engine**: the three intake routes take `capture`, which writes a journal
  line « created » by `owner` (nothing named an author before); what the owner captured with no
  model is filed when a key is saved, like what agents proposed (before, it would have stayed in
  the Inbox for good).
- **Search** in the manager now also finds an item by the words of its document, and an item
  says where its original is kept.
- **What each intake route really does** was tried by hand and is written at the top of
  `docs/manager-loop-005-run.md`.
- **Real run by the piloting session, real model, by the commands** (2026-12-01): a note
  captured with no key stayed in the Inbox and was filed within three seconds of the key being
  saved; a note was filed in 3 s in a new place, a Markdown file in 7 s in the same place and
  linked to it, the same file again was said to be already there, `https://example.com/` was
  fetched and filed in 4.5 s, a local address was refused, a folder of three gave two items and
  one refusal (`.bin`). The key was removed and no file of the home held anything shaped like a
  key.
- **Tests**: 376 run, 375 pass, 1 skipped (Tesseract), on Python 3.12.3 and 3.13.15; 48 are new.

### Found in this loop

- **A file's item holds a summary, not the file's text.** The engine has the model summarise a
  document (the first 600 characters without a model); the whole text is indexed for search and
  the original is kept byte for byte. The mission asked for « an item whose text is the file's »:
  that is partly met, and said.
- Not fixed: a note is never compared with another: the same note twice is two items. Files and
  pages are compared by the text read.
- Not fixed, for the hardening loop: the engine checks the first host of a web address only; a
  redirect to a local address is followed (tried by hand on a local port).
- Not fixed, for the hardening loop: a path given to capture is read with the user's rights; any
  file of the machine can be taken into a Brain.
- Not fixed: filing a very long note of repeated words is slow (109 s for 150,000 characters with
  the stand-in), in the full-text search for related items. Agents' proposals meet it too.
- Not fixed: a plain-text page gets the host as its title; the stand-in model's receipts are the
  engine's French sentences.
- Not checked: the panel's capture dialog with the real model (the commands were); PDF, DOCX and
  pictures through the manager; a large file; a folder of hundreds; a desktop clipboard; another
  terminal than tmux under WSL; the cost of a folder (the engine gives no estimate: the count
  says two model calls per file).

## Loop 004 (2026-11-30): a Brain one can use from the panel

On 2026-11-30 the owner tried the panel on a first Brain: it started, the panel said little more
than that, and the Brain had no model key. The owner judged the panel a good start and asked for
Loop 004.

- **The model key of a Brain**, in the Archivist tab (`k`) or by `archivist key set`: typed
  masked or read from standard input, never an argument; the provider checks it before it is
  kept; it is shown by nothing afterwards (tests search the screens, the outputs, the pictures and
  every file the manager writes). What waited in the Inbox for a model is then filed.
- **A Library tab**, read only: the places grouped by kind (Inbox, Projects, Areas, Resources,
  Archives) with their counts, the items of a place by pages of 25, one item in full (text,
  place, themes, links, who proposed it), related items, the Inbox with the archivist's question,
  search by words and by meaning when a model is there.
- **A Data tab**: the data folder, the database and its size, the schema version, the counts,
  the backups; make one, check one, restore one after a question that says what is replaced.
- **A new Brain says what to do next**: give it a key, create a user, connect the agent.
- **The same as commands** with `--json`: `key`, `places`, `items`, `data`, `backups`.
- **Loop 003's small faults**: every screen has `?` for all its keys (the footer at 80 columns),
  « trusted » is chosen when the user is created, the theme is remembered.
- **Three read-only routes** added to the engine: `/brain/places`, `/brain/items`,
  `/brain/items/{id}/history`.
- **Real run by the piloting session, real provider, by the commands**: a Brain without a key
  kept an approved item in the Inbox; a wrong key was refused by the provider (401) and nothing
  was saved; the real key was accepted, the waiting item was filed within three seconds without a
  restart, a second item was filed in a new place; a backup was made and read back; the key was
  removed and no file of the home held anything shaped like a key.
- **Tests**: 328 run, 327 pass, 1 skipped (Tesseract), on Python 3.12.3 and 3.13.15; 42 are new.
  Three expectations of one panel test follow the new behaviour.
  One new panel test failed once in the piloting session's run, on timing; it now waits for the
  bottom line and the suite passed again in full.

### Found in this loop

- Fixed: a request body that the engine refuses is answered with a list that repeats the body; a
  too-short key would have shown in the error. The manager checks the length first and drops such
  details. Any later route that carries a secret needs the same care.
- Not fixed: the key is « tested before it is kept » only against a refusal (401, 403); if the
  provider cannot be reached, the engine keeps the key and the panel says the check could not
  confirm it.
- Not fixed: the first card of the Brains screen says « can file » as soon as one running Brain
  can.
- Not fixed: the pages of the first-run guide are hidden from counts and lists but can come up in
  search and in related items; a backup's « notes » count includes them.
- Not fixed: the engine makes a backup when a client opens a session even with backups off.
- Not checked: the key dialog of the panel with the real provider (the commands were; the panel
  ran against a local stand-in of the provider); other terminals than tmux on Linux; restore of
  a large Brain or of one with original files; the layout of long paths at 80 columns.

## Loop 003 (2026-11-30): the manager, a control panel in the terminal

The owner asked on 2026-11-30 for a local control panel in the terminal: one sees the virtual
environment, creates projects, each project gets a Brain, each Brain its users; start simple.

- **Three layers.** A manager with no screen (`archivist/manager/`): the list of projects, one
  detached engine per Brain, its port, its owner token, its state. Plain commands on top of it
  (`archivist status`, `projects`, `users`, `proposals`, each with `--json`). The panel on top of
  the same manager, built with Textual, which the engine never imports (two tests prove it).
- **One project, one Brain, one engine.** Creating a project makes a folder under the manager's
  home, takes the next free loopback port from 8765 and starts the engine in seconds. Engines
  keep running when the panel closes and are found again, on the same ports, when it reopens.
  Stopping one frees its port and keeps its data.
- **Users of a Brain** are the engine's MCP clients: a name, a level, trusted or not. The token is
  shown once, with the configuration block to paste into an agent. Revoking refuses it at once
  (200 then 401 in the run).
- **Proposals** show without a restart; approving files the item and shows the receipt;
  rejecting leaves no item.
- **The screens**: Brains (the home, with four cards: system, ports, archivist, waiting for you),
  Environment (Python, virtual environment, version, home, model key, ports), and inside a Brain
  the tabs Overview, Archivist, MCP, Access and Journal. Keyboard only, the keys at the bottom of
  every screen, Escape goes back. Pictures of the real panel are in `devlog/img/`.
- **The owner token** of each engine is made at each start, kept in a file only the user can read,
  removed at the stop, and shown by no screen, command, log or picture (tests search for it).
- **Every engine binds 127.0.0.1**: there is no option for the address, and a hostile
  `ARCHIVIST_HOST` is ignored (tested by reading the listening sockets).
- **A Brain from before the manager** is adopted where it is: every file was hashed before and
  after.
- **A busy engine shows « busy », not « stopped »**, and the panel keeps answering keys.
- **Three read-only routes** were added to the engine for the panel: `/brain/overview`,
  `/assistant/usage` and `/mcp/calls`.
- **Real use**: a first run from a fresh clone in a real terminal, key by key
  (`docs/manager-first-run.md`, tmux, 100x30); the plain commands by the piloting session on
  two Brains; and one Brain started by the manager with a real model, where a trusted user's two
  items were filed in 2.4 and 1.8 seconds.
- **Tests**: 286 run, 285 pass, 1 skipped (Tesseract), on Python 3.12.3 and 3.13.15; 41 are new.
  One assertion changed: the console script is now the manager's.

### Found in this loop

- Fixed: under WSL the system's boot time moved 33 seconds between two commands, and a running
  Brain was called stopped; an engine is now recognised by its start ticks in `/proc`.
- Fixed by the piloting session: `archivist status` said « no key » when the shell had none,
  though a running Brain had been started with one; the line now says what it knows.
- Not fixed: at 80 columns two keys of the Brains footer are cut (they still work).
- Not fixed: the owner token sits in the engine's environment, readable by the same user in
  `/proc`; the engine still writes each user's token in clear in the Brain's folder for the stdio
  relay (readable by the user only).
- Not fixed: each refresh of the panel (every two seconds) calls `/health`, which writes to the
  database; quitting while a Brain starts waits for that start (up to 30 seconds).
- Not checked: any terminal other than tmux on Linux under WSL (no Windows or macOS terminal, no
  SSH, no screen reader); the clipboard keys; the panel with a real model (the commands were).

## Loop 002 (2026-11-30): end to end

The owner said on 2026-11-30 to go on with this loop, and gave the order of what follows:
isolation, then a deployment on a cloud machine.

- **Real coding agents** (`docs/agents-trial.md`): Claude Code proposed a piece of knowledge over
  MCP and read its receipt; after a restart, a second Claude Code session and Codex, each with a
  read token, found it by search. A read-level client does not even see the proposing tool. The
  journal names the proposing client as the author.
- **The official MCP SDK** drives the engine over HTTP and through the stdio relay
  (`tools/mcp_client_trial.py`); the server needed no change.
- **The archivist's rules, tried on purpose**, and what was wrong is fixed, each with a test:
  an item proposed again under its first title after the archivist renamed it was accepted; two
  pending proposals with the same title both became items once approved; a change that changed
  nothing was answered as done; an item proposed by an agent did not show where it came from;
  an item proposed over MCP waited thirty seconds before search by meaning could find it; two
  refusals named the desktop app as the remedy.
- **Nothing waits in the Inbox for ever**: what was left there for lack of a model is filed when
  one arrives, at the start and when a key is saved, twenty-five items at a time.
- **Quality of the filing** (`quality/results.md`), 26 cases with the real model: the right kind
  of place and an acceptable place for 24 of 24, the expected links for 6 of 10, both vague items
  kept in the Inbox, both typed items typed. About half a cent per item by the engine's own price
  table.
- **A Brain of a real size** (`docs/scale.md`), synthetic items and fake vectors: at 10,000 items
  the engine starts in 2.5 seconds, holds 76 MB at rest and 87 MB at the peak, answers a search in
  64 to 82 ms and a proposal in 328 ms (medians). With real vectors, twenty-four times longer, a
  search at 10,000 items would take about 440 ms for its vector part alone: measured apart, not
  end to end.
- **A stop in the middle of a filing** (`docs/stop-and-restart.md`): nothing lost, nothing
  applied twice, nothing stuck; what was approved and not yet filed is filed at the next start.
- **Tests**: 245 run, 244 pass, 1 skipped (Tesseract), on Python 3.12.3 and 3.13.15; 36 are new.

### Found and not fixed

- **The engine answers nobody while it files a trusted client's proposal**: the model call is
  made on the server's event loop. `/health` waited up to 3.9 seconds in the trial.
- **A write transaction stays open during the model call**: with a slow model and a client that
  proposes without pause, a « database is locked » is possible. Not observed.
- **Related ideas cost the square of the size**: computing them for a new Brain of 10,000 items
  took fourteen minutes.
- **A client's first proposal copies the whole database** as a restore point, even with automatic
  backups off: the data folder is twice the database.
- **The same content under another title is filed twice**; two items that contradict each other
  are both filed, with no flag. Product questions, not decided.
- The archivist's own filing has no author in the journal.

## Loop 001 (2026-11-30): the engine stands alone

The owner asked on 2026-11-30 to create the whole repository locally and join it to GitHub later,
and let the session go on at its own pace.

- **Extracted** from `second-brain-gd` at `49fdae7`, which was read and never written: 51 Python
  files and the twenty migrations were copied unchanged, then split, then renamed, with a commit
  at each step. The package `archivist` is 9,860 lines of Python.
- **Left in the desktop app**: the installer, the voice, the agent room, the browser extension,
  the chat, missions, the engine as a client of other MCP servers, billing, the showcase, the PDF
  printed by a browser, voice memos, the capture bookmarklet.
- **A start command**, `archivist`, configured by `ARCHIVIST_*` environment variables (the
  source's `SBGD_*` names are still read). A missing or invalid value stops the start with one
  line naming the variable. Only a loopback address is accepted.
- **Tests**: 209 run, 208 pass, 1 is skipped (Tesseract is not installed on the machine that ran
  them). The source had 356: 135 were not copied and 45 left after the split, each because what
  it tests stayed in the desktop app; 176 came over; 33 are new.
- **New tests the source lacked**: the MCP endpoint over HTTP against a really started process
  (a valid token, a wrong one, a revoked one, each level, a proposal approved and filed, a trusted
  client, no model key, a restart, a peer that is not local), the configuration, the checksums of
  the twenty migrations, the package installed into a fresh environment, and a walk of every
  import that fails if a part left behind comes back.
- **First run by hand**, twice: from a fresh clone with the README's commands
  (`docs/first-run-transcript.md`), and once more by the piloting session in a temporary data
  folder. A proposal sent over MCP waited for the owner, survived a restart, and a revoked token
  was refused at once.
- **Memory**: about 50 MB of resident memory at rest on a new Brain, 50 to 60 MB after the calls
  of the first run.
- **Fixed on the way**: a stop by SIGTERM skipped the cleanup and left the service recorded as
  running; the relay's copy of a client's token could be read by other accounts of the machine.

## A first measure with a real model (2026-11-30, after Loop 001)

The owner allowed on 2026-11-30 the use of the desktop app's model key for tests. The key was read
from the system's credential store, passed to the engine's process only, never shown and never
written. Twelve test items written for the purpose (notes, a decision, a recipe, meeting notes, a
task, a correction; English and French; from 150 to 5,400 characters) were proposed over MCP by a
trusted client, on a new Brain.

- **All twelve were filed**, in 1.5 to 2.5 seconds each, into seven places the archivist made
  (four items in one, three in another). None stayed in the Inbox.
- **One model call per item**, as designed: 1,204 tokens in on average (884 to 2,202) and 182
  out, with the default model of the filing.
- **About 0.4 cent per item** by the engine's own estimate (0.051 USD for the twelve). That
  estimate uses a price table inside the code, which was not compared with the provider's
  invoice. The vectors (seventeen were computed) are not counted in it.
- **Memory**: 52 MB of resident memory at the start, 57 MB at the end, which was also the peak.
- **Search by meaning works across languages**: a question in French found the right item.
- **Receipts follow the item's language**: English items got English receipts, though the prompt
  is French. Places do not: one place named in French holds English items.
- **The archivist rewrites titles**: nine of the twelve were changed. A duplicate is refused by
  its title, so an item proposed again under its first title may not be seen as a duplicate once
  the archivist renamed it. Not tried yet.
- A duplicate title was refused with a receipt that names the existing item.

Not measured: a Brain of a real size, the cost on the provider's invoice, the cost of the vectors.

## The CI on GitHub (read for the first time on 2026-12-01)

Every run had failed since the first push. Four tests were at fault, none of them a fault of the
engine: a test took a killed engine's port before the system had freed it (since Loop 003); two
panel tests read the screen at a moment a slow machine does not give; and one real small fault,
the manager's search showing a place as « Articles » or « Resources › Articles » depending on how
the item was found, now one form. Since commit `8d06afc` the workflow passes on Python 3.12 and
3.13. The dependency updates opened by Dependabot were not looked at.

## Not checked

- A real Brain made by the desktop app: only a database built from the source's schema was
  opened.
- A Brain with real vectors at 1,000 items or more, end to end; more than 10,000 items; several
  clients at once.
- The key routes over HTTP; the Tesseract path of OCR; a stop by SIGKILL or a power cut.
- Coding agents other than Claude Code and Codex, and those two in their interactive mode.
- The engine's price table against the provider's invoice; the Costs tab and its dialogs in a
  terminal with the real provider (the real run used the commands).

## Known and kept as found

- The archivist's prompt and several receipts are in French; a receipt can name a place in one
  language while the item shows it in another.
- Messages still speak of « the app » (the refusal of a token, the receipt of a waiting
  proposal), and the MCP server calls itself `second-brain`.
- The starter notes of a new Brain describe the desktop app.
- `GET /health` writes to the database at each call.
- The first write of an MCP client after six hours starts a full backup in the background.

## Open for the owner

1. The licence: MIT, confirmed by the owner on 2026-12-01. The copyright line stays to confirm.
2. The name of the Python package (`archivist`) and of the variables (`ARCHIVIST_*`).
3. When the repository is joined to GitHub, and whether it is public from the first day.
4. The same content under another title, and contradictions: should the archivist refuse, flag,
   or link?
5. The language of the archivist, and of the places it names.
6. Which part left in the desktop app comes back first.
7. The panel: the dark theme by default, the names of the screens (« Library », « Data »), « user »
   for an MCP client, the order of the tabs (Library is sixth to keep the earlier keys), whether
   removing a project should also be able to delete its data (today it never does).
8. The order of what comes next: capture from the panel first (proposed), or isolation and
   hardening first (the owner's earlier order).
