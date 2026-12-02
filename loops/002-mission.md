# Loop 002 — End to end: real MCP clients, the archivist's rules under trial, and a Brain of a real size · Archivist

> Mission rendered by loop0 · 2026-11-30 · save as `loops/002-mission.md` before building
> Project: `archivist` · Loop: `loop-002` · Repository: existing — inspect before changing · Size: large

## Objective
Prove Archivist end to end as its users will meet it: real MCP clients (a protocol client from the official SDK and a real coding agent) connect, propose, get receipts and find the knowledge again from a second client after a restart; the archivist's rules are tried on purpose (duplicates, corrections, contradictions, provenance, refusals); and the engine is measured with a Brain of several thousand items (memory, start, search, proposal). What the trial finds wrong and can be fixed without changing the data model is fixed, with a test. A first set of cases that judge the quality of the filing is started.

## Context
- Loop 001 extracted the engine: 209 tests offline, local only, calls made with curl. Not run then: a real MCP client, Python 3.13, a real Brain made by the desktop app, a Brain of a real size.
- A first measure with a real model (2026-11-30): twelve items filed, one model call each, about 1,200 tokens in and 180 out, about 0.4 cent each by the engine's own price table, 57 MB at the peak.
- That trial showed that the archivist rewrites titles (nine of twelve), while a duplicate is refused by its title: an item proposed again under its first title may not be seen as a duplicate.
- Known from Loop 001 and kept as found: an item proposed without a model key is never filed later on its own; GET /health writes to the database; search by meaning compares every vector in plain Python and a proposal's title is checked against every title.
- The owner allowed the use of the desktop app's model key for tests (2026-11-30). It is read from the system's credential store by the piloting session, passed to the engine's process only, never shown, never written. Runs with the real model are made by the piloting session; everything else uses the fake model.
- The next loops, said by the owner: isolation, then a deployment on a cloud machine. What this loop measures (memory, start time, what a stop does to a filing in progress) is what those loops need.

## Request (user’s words)
> The owner said on 2026-11-30 to go on with this loop, asked whether anything blocked it, and gave the order of what comes after: isolation, then a deployment on a cloud machine. The same day the owner allowed the use of the desktop app's model key for tests. (The owner's words were removed for publication on 2026-12-01.)

## The promise — mandatory
The product's promise makes these mandatory. They are in scope even if the loop is small.

- What you learn is filed once: the same knowledge proposed twice, under the same title or the title the archivist gave it, does not end as two items.
- The archivist is the only door: every item and every change made in the trial has an author and a receipt, and can be undone.
- The repository says only what works today: each claim of the README about clients was tried with that client, and what was not tried is named.

## Decisions
### Confirmed by the user — requirements
- **The owner's go:** Loop 002 is run now, by the piloting session, at its own pace — Owner, 2026-11-30.
- **What comes after:** Isolation, then a deployment on a cloud machine — Owner, 2026-11-30. Not in this loop.
- **The model key:** The desktop app's key may be used for tests; it is read from the credential store, passed to the process only, never shown or written — Owner, 2026-11-30.

### Proposed — recommendations, not confirmed; you may revisit them with a stated reason
- **A real coding agent:** Claude Code in headless mode on this machine is the first agent tried, since it is installed; others are documented, not tried — A trial on what is at hand; the owner's other agents can follow.
- **Scale with fake vectors:** The synthetic Brain gets its vectors from the fake model — The measure is about the engine's memory and search, not the provider's speed, and real vectors for thousands of items cost money.
- **Filing the Inbox when a key arrives:** At the start and when a key is saved, bounded per start — The receipt already promises it; today nothing does it.
- **The vector search:** Measured, not replaced, in this loop — Replace only on evidence.

### Assumed — revisit if the environment says otherwise
- **Who runs the real model:** Only the piloting session runs the engine with the real key; the build and its tests use the fake model — Fewer hands on a secret.
- **Licence, package name, variable names:** As in Loop 001: MIT, archivist, ARCHIVIST_* — Reported to the owner on 2026-11-30; not contested, not confirmed in words.

## Carried over — not finished
These items were not completed according to the previous report. They are not done.

- Python 3.13: run the suite.
- Run the CI workflow at the first push; add a format check, a type check and a secret scanner; pin actions by commit.
- The key routes (/keys/openai) were not exercised.
- Open a copy of a real Brain made by the desktop app.
- The Tesseract path of OCR.
- GET /health writes to the database at each call.
- Messages that speak of « the app », the MCP server name second-brain, starter notes that describe the desktop app.
- pydantic is imported directly and declared only through fastapi; dead names left by the split.
- The stdio relay always calls 127.0.0.1.
- Hardening for a network: the whole list at the end of docs/extraction-inventory.md.
- Second Brain GD still carries its own copy of the engine.
- Compare the engine's price table with the provider's invoice; count the vectors in the usage.
- Places are named in the language of the first item filed there.
- The owner's: the licence, the names, what comes back first from the desktop app, the archivist's language, when the repository is joined to GitHub, the copyright holder's line.

## Scope
- A script that drives the engine through the official MCP Python SDK over Streamable HTTP (initialize, tools/list, read tools, propose_item, propose_change, my_proposals), kept in the repository and runnable against any local engine; a test runs it with the fake model when the SDK is installed, and is skipped with a clear reason otherwise.
- A real coding agent as client: a documented, repeatable way to connect one (the configuration to give it, the token) and a trial where the agent proposes a piece of knowledge, a second client with its own token finds it after a restart of the engine, and each is the author of what it proposed. Transcript in the devlog.
- Trials on purpose, each with a test where it can be automatic: the same title twice; the same item under the title the archivist gave it; the same content under another title; a correction by propose_change (set fields, move, link, trash) and its undo; two items that contradict each other; the source and the author kept on an item; refusals (level, size, rate, a revoked token in the middle of a session).
- Fix what these trials find wrong when the fix does not change the schema, starting with the duplicate after a renamed title; each fix has a test and is named in the report. What needs a product decision is listed, not decided.
- An item left in the Inbox because no model key was set is filed when a key is available: at the start of the engine and when a key is saved. With a test.
- A generator of a synthetic Brain (several thousand varied items, written to a temporary folder, no owner data) and a measure script: resident memory at rest and at the peak, start time, time of a search by words and by meaning, time of a proposal, size on disk; at 1,000, 5,000 and 10,000 items if the machine allows. Results in a document with the method.
- What a stop does in the middle of a filing: stop the engine while proposals are being filed, restart, and say what state each proposal and item is in.
- A first set of quality cases for the filing (a file of items with the place, the type and the links one expects, and a runner that needs a real model, never run in CI), with its first results.
- Run the test suite on Python 3.13 if an interpreter can be had without changing the system; say so if not.
- Update README, STATUS, BACKLOG, ARCHITECTURE where this loop changed what they say; devlog and report.

## Out of scope
- Anything on a network: TLS, a public binding, OAuth for incoming clients, a durable audit of calls. The hardening and isolation loop comes next.
- A cloud machine, a container image, a deployment, a push, a GitHub repository.
- An index for vectors or another store: this loop measures; it changes the search only if a measure shows it unusable at the sizes tried, and then says so before doing it.
- The chat with the archivist, voice memos, capture, missions: not brought back in this loop.
- Translating the archivist's prompt, renaming the MCP server or the data file.
- The owner's own Brain: no real data is read, copied or sent to a model.
- Any change in second-brain-gd.

## Loop contract
Follow the loop described in `LOOP.md` at the repository root: **Mission** → **Discover** → **Plan** → **Build** → **Validate** → **Document** → **Report**. If `LOOP.md` is missing, say so in your report and follow these steps anyway.

For this loop:
- **Discover:** Read STATUS.md, BACKLOG.md, ARCHITECTURE.md and loops/001-report.json; read archivist/mcp/proposals.py and archivist/brain/archivist.py before touching the duplicate check.
- **Build:** One commit per subject: the SDK client, the trials and their fixes, the Inbox filing, the scale tools, the quality cases.
- **Validate:** Every figure in a document comes from a command that is in the document; real-model runs are made by the piloting session and added afterwards.

## Acceptance criteria
- [ ] Experience: Someone who has a coding agent connects it to a local Archivist by copying one block from the README and one token, without reading the code.
- [ ] Experience: A refused proposal says why in one sentence and what to do instead.
- [ ] Experience: The scale document answers in its first lines: how big a Brain was tried, how much memory it took, how long a search takes.
- [ ] The SDK client script completes against a freshly started engine: initialize, tools/list, a read tool, a proposal with its receipt, my_proposals; its test passes with the fake model.
- [ ] A real coding agent, configured as the README says, proposed an item through MCP; after a restart a second client with another token found it by search; the journal names each client as the author of its own proposal. The transcript is in the devlog. If no coding agent could be run here, the check is not_run and says why.
- [ ] Proposing the same item again, under its first title or under the title the archivist gave it, is refused with a receipt that names the existing item; a test covers both, with the fake model set to rename.
- [ ] A correction made by propose_change is journaled under its author and undone by a rewind for that author; a test covers it.
- [ ] With no model key, three proposed items stay in the Inbox; after the engine is restarted with a model, they are filed without anyone asking; a test covers it with the fake model.
- [ ] The scale document gives, for each size tried, memory at rest and at the peak, start time, and the time of a search by words, a search by meaning and a proposal, with the command that produced them; the sizes not tried are named.
- [ ] After a stop in the middle of filing, no proposal is lost and none is applied twice; the document says what state each kind was found in and what the restart did.
- [ ] The quality cases run with the real model and their first results are recorded with the date and the model; the runner is never part of the default test command.
- [ ] The default test command still passes offline and without a model key, with the count before and after; no test was removed or weakened because it failed.
- [ ] The engine still refuses any address that is not loopback; git status in the source repository (second-brain-gd) is clean and its HEAD is 49fdae7.
- [ ] No key and no token is in the repository, the transcripts or the documents: a search for their shapes over the tracked files finds nothing.
- [ ] Real use: real requests sent to the running service (not only through tests that call the code directly), with screenshots or transcripts in the devlog; what is handed to the user to use (a link, a command, a password) is tried exactly as it is written to them; if that cannot run here, the check is `not_run`, carried over and named in the summary.
- [ ] This mission is saved as `loops/002-mission.md` and the report as `loops/002-report.json`.
- [ ] The project documents listed in `LOOP.md` and their diagrams are updated wherever this loop changed what they describe.
- [ ] If the devlog standard is on: `devlog/loop-002.html` tells this loop and is linked from `devlog/index.html`.

## Risks and unknowns
- No coding agent can be run headless on this machine: fall back to the SDK client for the trial, mark the agent check not_run, and write the configuration so the owner can try it in a minute.
- The fix for duplicates after a renamed title needs to remember the proposed title: use what the schema already keeps (the proposal's payload, the journal) before thinking of a new column; a new migration is allowed only as a new numbered file and is said in the report.
- Filing the Inbox at start could spend the model key on a large backlog without the owner knowing: bound it (a number of items per start) and say the bound.
- Synthetic items do not behave like real knowledge: the scale figures say what the engine takes, not how good the filing is; say so in the document.
- Vectors for ten thousand items cost real money with a real model: use the fake vectors for the scale measure, and say that the time of a real vector call is not in it.
- The measure at ten thousand items takes too long or too much memory on this machine: stop at the size that fits and name the size not tried.

## Honest reporting
The honest reporting rules in `LOOP.md` apply: a test is `passed` only if you ran it and saw it pass; anything not executed is `not_run`. Only the user accepts a loop.

## Report
Write `loops/002-report.json` (format in `LOOP.md`), starting from these values, then give the user a short summary. Do not add a status or acceptance field.

```json
{
  "schemaVersion": "loop0.report/1",
  "projectId": "archivist",
  "loopId": "loop-002"
}
```
