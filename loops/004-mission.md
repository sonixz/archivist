# Loop 004 — A Brain one can use from the panel: the model key, the content, the data · Archivist

> Mission rendered by loop0 · 2026-12-01 · save as `loops/004-mission.md` before building
> Project: `archivist` · Loop: `loop-004` · Repository: existing — inspect before changing · Size: large

## Objective
From the panel, without leaving it and without an environment variable, the owner gives a Brain its model key, sees that the archivist really files, walks through what the Brain holds (the PARA tree of places, the items, the Inbox, search) and sees its data (the database, its size, the backups). A Brain just created no longer looks empty of information: the panel says what it is, what it lacks and what to do next.

## Context
- After Loop 003 the manager exists: `archivist` opens a panel (Brains, Environment, and per Brain Overview, Archivist, MCP, Access, Journal, Proposals) and plain commands (status, projects, users, proposals). 286 tests. The repository is on GitHub, private.
- The owner tried the panel on 2026-11-30 in their own terminal: a Brain started, and nothing more to see. The model key can only come from OPENAI_API_KEY exported before the Brain starts; the panel shows counts and the latest items, not the content; nothing shows the database or the backups.
- The engine already has the routes: GET/PUT/DELETE /keys/openai and POST /keys/openai/test (the key is kept in a private file of the Brain's data folder), PATCH /assistant/settings and GET /assistant/status for the model, GET /brain/structure, /brain/spaces, /brain/notes, /brain/notes/{id}, /brain/notes/{id}/related, /brain/search, GET /system/storage, GET/POST /backups, POST /backups/{id}/verify and /restore, GET /brain/timeline. Read them before designing a screen; where a figure is missing, a small read-only owner route with a test, as in Loop 003.
- Places follow PARA: projects, areas, resources; check in the code how archives are represented before naming anything in the panel.
- Rules of the manager (CLAUDE.md): it never opens a Brain's database, the owner token is never shown, no option for the address, Textual only under archivist/manager/panel.

## Request (user’s words)
> The owner tried the panel on 2026-11-30, walked through its menus, judged it a very good start that could clearly be improved, and asked for Loop 004 to be lined up. Just before, on a first test Brain, the owner had said what was missing: the Brain was started and shown as there, with no more information than that and nothing about its databases; and it had been given no model key. The goal the owner gave: a finished product with the dashboard, the creation of keys and of users, an archivist that receives things and files them by PARA and CODE, permissions (read only, authorisation of writes), then the whole feature set of Second Brain GD carried over. (The owner's words were removed for publication on 2026-12-01.)

## The promise — mandatory
The product's promise makes these mandatory. They are in scope even if the loop is small.

- An interface of its own, in the terminal: what one needs to make a Brain work and to see what it holds is in the panel, not in curl.
- The archivist is the only door: the panel reads the content and changes nothing in it except through the engine's routes; this loop adds no way to write items around the archivist.
- Local first, with the owner's own model key: the key goes from the keyboard to that Brain's engine and is never shown again, never logged, never in a picture.
- The repository says only what works today.

## Decisions
### Confirmed by the user — requirements
- **Loop 004:** Line up and run Loop 004 — Owner, 2026-11-30.
- **The finished product:** A dashboard, creation of keys and users, an archivist that files by PARA and CODE, permissions, then the whole feature set of Second Brain GD — Owner, 2026-11-30.

### Proposed — recommendations, not confirmed; you may revisit them with a stated reason
- **What Loop 004 is:** A Brain usable from the panel (key, content, data) before isolation and hardening — Proposed by the session on 2026-11-30 in the roadmap, in place of the owner's earlier order (interface, isolation, deployment); the owner answered with the go for Loop 004 without choosing in words. To be confirmed; isolation stays mandatory before any exposure on a network.
- **Reading only:** The Library reads; changes to items stay with the archivist's door — The promise « the archivist is the only door ».
- **Names:** Tabs « Library » and « Data » — Short, plain; the owner may rename.

## Carried over — not finished
These items were not completed according to the previous report. They are not done.

- Brains are not isolated from each other: same user, same files within reach; the owner token is in the engine's environment; each user's token is still written in clear in the Brain's folder for the stdio relay.
- The engine answers nobody while it files a trusted client's proposal (from Loop 002); the panel then shows « busy ».
- Try the panel in other terminals; the clipboard keys; a screen reader.
- At 80 columns two keys of the Brains footer are cut; the new-user dialog's footer shows only Escape; a long name wraps a confirmation.
- The panel refreshes through /health, which writes to the database; several busy Brains slow a refresh; quitting while a Brain starts waits up to 30 seconds.
- The MCP tab shows the last fifty calls, in memory, lost at a restart: a durable record of calls is still missing.
- The theme is not remembered; --new-port and « trusted at creation » are not in the panel; a key cannot be saved for one Brain from the panel.
- Deleting a project's data from the manager does not exist.
- archivist serve on a folder the manager also serves is only warned about.
- The PNG pictures need a local browser binary; only the SVG export is reproducible from the repository.
- The archivist's receipts show in French in the panel, as the engine writes them.
- Everything left from Loop 002: search at size, duplicates by content, contradictions, the CI never run, a real Brain of the desktop app never opened.
- The owner's: the licence, the names, joining the repository to GitHub (the work exists on one disk).

## Scope
- Model key per Brain, in the Archivist tab: enter it (masked input), test it against the provider, replace it, remove it; the tab says where the key comes from (saved in this Brain, the environment, none, the stand-in model). After a key is saved, what waited in the Inbox for a model is filed (the engine does it already) and the panel shows it happening.
- The model used for filing, shown and changeable among the engine's choices, if the engine's settings route allows it without new engine logic.
- A « Library » tab in a Brain: the tree of places by PARA kind with counts; the items of a place; one item in full (title, text, place, themes, links, origin, author, dates); related items; Inbox with the archivist's question for each waiting item; search by words, and by meaning when a model is there. Read only.
- A « Data » tab in a Brain: the data folder, the database file and its size, the number of items, places, links, originals, the schema version; the backups (list, size, date, verified or not), make one now, verify one. Restore with a confirmation that says what will be replaced.
- A new Brain says what to do next: an empty state on Overview and Library that names the three next steps (give a key, create a user, connect an agent) with their keys.
- The same as plain commands with --json: `archivist key set|test|remove|status P` (the key read from standard input or a prompt, never from an argument), `archivist items list|show|search P`, `archivist places P`, `archivist backups list|create|verify|restore P`.
- The small faults of Loop 003's panel that the owner will meet at once: the footer cut at 80 columns, the new-user dialog's footer, « trusted » at creation, the theme remembered.
- Tests for each layer; pilot tests for the new screens; a test that the model key appears in no screen, output, log or picture; pictures of the new screens; README updated.

## Out of scope
- Capturing from the panel (a note, a file, a folder, a web page): Loop 005.
- Editing, moving, linking or trashing items from the panel: reading only in this loop.
- Isolation and hardening (the model call off the event loop, Brains kept apart, tokens that expire, a durable record of calls): a later loop, mandatory before any exposure on a network.
- The conversation with the archivist, voice memos, missions, the semantic map as a drawing: later loops.
- Other model providers than the engine's.
- Anything on a network, a cloud machine, accounts, billing: not here.
- Deleting a Brain's data from the manager.

## Loop contract
Follow the loop described in `LOOP.md` at the repository root: **Mission** → **Discover** → **Plan** → **Build** → **Validate** → **Document** → **Report**. If `LOOP.md` is missing, say so in your report and follow these steps anyway.

For this loop:
- **Discover:** Read STATUS.md, BACKLOG.md, ARCHITECTURE.md, CLAUDE.md, the manager (archivist/manager) and the routes named in the context; write down, for each new screen, which route gives each figure.
- **Plan:** The manager's functions and the client first, with tests; then the plain commands; then the screens.
- **Build:** One commit per layer: key, library, data, the small faults, the documents.
- **Validate:** Run the panel for real in a terminal on two Brains, one with content (use the SDK client or tools/make_synthetic_brain.py to fill it), take the pictures from the real panel, and write the run down.
- **Document:** README, then STATUS, BACKLOG, PRODUCT, ARCHITECTURE; the devlog entry with pictures; the report.

## Acceptance criteria
- [ ] Experience: Someone who just created a Brain knows within one screen what it is, what it lacks and which key to press next.
- [ ] Experience: Entering the model key feels safe: masked, tested before it is kept, and the panel says where it is stored and that it will not be shown again.
- [ ] Experience: Walking the Library is like walking folders: arrows, Enter, Escape; one never gets lost more than three levels deep, and the path is always written at the top.
- [ ] Experience: Nothing in this loop can lose data without a one-line confirmation that names what is replaced.
- [ ] In a Brain started without any key, the Archivist tab says the archivist cannot file and offers to enter a key; after a key is entered and tested, the tab says the archivist can file, with the source « saved in this Brain »; the key is shown by no screen afterwards, and is in no output, log, registry file or picture (a test searches for it).
- [ ] With the stand-in model, an item left in the Inbox for lack of a model is filed after a key is saved, and the panel shows the Inbox count go down without a restart.
- [ ] A wrong key is refused with the provider's reason in one line; nothing is saved; the previous state stays.
- [ ] The Library tab shows the places grouped by kind with their counts; Enter on a place lists its items; Enter on an item shows its full text, place, themes, links and who proposed it; Escape goes back one level each time.
- [ ] Search from the Library returns items for a word present in a text; with no model it says that search by meaning is off and still searches by words.
- [ ] The Data tab shows the path and size of the database and the counts; « make a backup » creates one that the list then shows as verified; restore asks once, in one line, and after it the Brain holds what the backup held (tested on a throwaway Brain).
- [ ] A Brain just created shows the next steps on Overview and Library instead of empty tables.
- [ ] Each new action exists as a plain command with --json; `archivist key set` never takes the key as an argument and never echoes it.
- [ ] At 80 columns every screen's footer shows all its keys or a visible « more » that lists them.
- [ ] The default test command passes offline with no key; the count before and after is said. The engine still never imports the panel's library.
- [ ] One real run by the piloting session with a real key entered through the key command or the panel: the key is tested, an item is proposed and filed, then the key is removed. Said honestly if only the command, not the panel, was used.
- [ ] The source repository (second-brain-gd) is untouched; no engine is left running; ~/.local/share/archivist and the owner's own test home are not touched.
- [ ] Real use: the real commands run in a terminal, as a user would type them (not only through tests that call the code directly), with screenshots or transcripts in the devlog; what is handed to the user to use (a link, a command, a password) is tried exactly as it is written to them; if that cannot run here, the check is `not_run`, carried over and named in the summary.
- [ ] This mission is saved as `loops/004-mission.md` and the report as `loops/004-report.json`.
- [ ] The project documents listed in `LOOP.md` and their diagrams are updated wherever this loop changed what they describe.
- [ ] If the devlog standard is on: `devlog/loop-004.html` tells this loop and is linked from `devlog/index.html`.

## Risks and unknowns
- A model key typed in a terminal can leak: into the scrollback, a log, the registry, a screenshot, an exception message, the process list. Masked input, standard input for the command, no argument, no logging; a test searches everywhere the manager writes.
- Restore replaces a Brain's content: confirm, say what is replaced, test on a throwaway Brain only; the engine makes a restore point first if it already does so, say which.
- Reading long lists in a terminal: page the items, never load a whole Brain at once (10,000 items exist in the scale trial).
- New engine routes widen the owner's API: read-only, owner token, tested, and only when no existing route gives the figure.
- The panel grows: seven tabs in a Brain. Keep the numbers as keys, keep the names short, check 80 columns.

## Honest reporting
The honest reporting rules in `LOOP.md` apply: a test is `passed` only if you ran it and saw it pass; anything not executed is `not_run`. Only the user accepts a loop.

## Report
Write `loops/004-report.json` (format in `LOOP.md`), starting from these values, then give the user a short summary. Do not add a status or acceptance field.

```json
{
  "schemaVersion": "loop0.report/1",
  "projectId": "archivist",
  "loopId": "loop-004"
}
```
