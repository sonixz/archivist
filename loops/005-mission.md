# Loop 005 — Capture from the panel: a note, a file, a folder, a web address, filed by the archivist · Archivist

> Mission rendered by loop0 · 2026-12-01 · save as `loops/005-mission.md` before building
> Project: `archivist` · Loop: `loop-005` · Repository: existing — inspect before changing · Size: large

## Objective
From the panel or by a plain command, the owner gives a Brain something to keep (a note typed there, a file, a folder of files, a web address) and sees the archivist receive it and file it: where it went, why, or the question that keeps it in the Inbox. Until now a Brain filled only through what agents proposed.

## Context
- After Loop 004 a Brain is usable from the panel: model key, Library (read only), Data. 328 tests. The repository is on GitHub, private, in sync at 84ebb12.
- The engine already receives data on the owner's routes: POST /brain/notes (a note), POST /sources/file and POST /sources/url (a document, a web page; extraction, kept originals), POST /brain/import/scan, /run and /stop (a folder), GET /sources/progress/{job}, GET /sources and /sources/ocr. Read them and the code behind (archivist/sources, archivist/brain/archivist.py) before designing anything: which of them file through the archivist, which leave the item in the Inbox, which need a model, which run in the background, what each refuses (size, type, address).
- The capture is the owner's own act, with the owner token: it is not an agent's proposal and needs no approval. It still goes through the archivist for the filing, and it must have an author and a trace in the journal like any other change; check what the engine writes today and say it.
- Rules of the manager (CLAUDE.md): it never opens a Brain's database, the owner token is never shown, no option for the address, Textual only under archivist/manager/panel. The manager and the engine are on the same machine: a path given in the panel is a path the engine can read.
- The fetch of a web address leaves the machine. It is the only outside call of this loop besides the model's.

## Request (user’s words)
> The owner stated the goal on 2026-11-30: an archivist that receives things and files them by PARA and CODE. On 2026-12-01 the session proposed that Loop 005 be capture from the panel (a note, a file, a folder, a web address), then isolation; the owner agreed and asked whether anything blocked it. (The owner's words were removed for publication on 2026-12-01.)

## The promise — mandatory
The product's promise makes these mandatory. They are in scope even if the loop is small.

- The archivist is the only door: what the owner captures is filed by the same rule as what agents propose; the panel never writes an item around the engine's routes.
- An interface of its own, in the terminal: one can fill a Brain without an agent and without curl.
- Local first: nothing leaves the machine except the fetch of an address the owner typed and the model call with the owner's key.
- The repository says only what works today.

## Decisions
### Confirmed by the user — requirements
- **Loop 005:** Capture from the panel before isolation and hardening — Owner, 2026-12-01, agreeing to the session's proposal of capture first, then isolation. Isolation stays mandatory before any exposure on a network.

### Proposed — recommendations, not confirmed; you may revisit them with a stated reason
- **The owner's capture needs no approval:** A capture with the owner token is filed by the archivist at once; only agents propose — The owner is the one who approves; asking them to approve their own capture would be noise. The archivist still files it, and it has an author.
- **Where the capture key lives:** One key, the same on Overview and Library, and a sixth command group `archivist capture` — No eighth tab; the owner may ask for one.
- **Paths are not confined in this loop:** The engine reads any path the user can read, as today — Local, one user; confinement belongs to the hardening loop and is listed there.

## Carried over — not finished
These items were not completed according to the previous report. They are not done.

- The key dialog of the panel only met a local stand-in provider; only the commands met the real one.
- An unreachable provider keeps the key unchecked; `archivist key set` on a stand-in Brain is not blocked; the Brains screen says « can file » as soon as one Brain can.
- The engine makes an automatic backup even with backups off; the first-run guide counts in search and backups.
- Confirmations and long paths wrap at 80 columns; the archivist's receipts show in French, as the engine writes them.
- One terminal tried (tmux under WSL); the clipboard keys; a screen reader.
- Brains are not isolated from each other; the owner token is in the engine's environment; each user's token is in clear in the Brain's folder for the stdio relay.
- The engine answers nobody while it files a trusted client's proposal; /health writes to the database and the panel calls it every two seconds.
- The MCP tab shows the last fifty calls, in memory: a durable record of calls is missing.
- The Library is read only; deleting a project's data from the manager does not exist.
- The CI result on GitHub was not read; a real Brain of the desktop app was never opened; search at size; duplicates by content; contradictions.
- The owner's: accept Loops 003 and 004, the licence, the names, the tab names and their order.

## Scope
- A capture dialog in a Brain, one key from the Library and Overview: choose a note (title and text typed there), a file (a path), a folder (a path, with a count of what would be taken before anything is taken) or a web address.
- After a capture the panel shows what happened to it: received, extracted, filed in which place with which themes, or kept in the Inbox with the archivist's question; a folder shows its progress and can be stopped.
- From the result, Enter opens the item in the Library.
- With no model, a capture is kept in the Inbox and the panel says a key is missing; when a key arrives it is filed (the engine does it already).
- Refusals in one line that say what to do: a path that does not exist or is not readable, a type the engine cannot read, a file too large, an address that does not answer or is not http(s), a duplicate.
- The same as plain commands with --json: `archivist capture note P` (text from standard input or --text, a --title), `archivist capture file P PATH`, `archivist capture folder P PATH` (with --dry-run for the count), `archivist capture url P ADDRESS`; each prints where the item went.
- The author of an owner's capture in the journal, if the engine writes none today: the smallest change that names it, with a test.
- Tests for each layer; pilot tests for the dialog and the result; a run in a real terminal written down; pictures; README updated.

## Out of scope
- Editing, moving, linking or trashing items from the panel.
- Isolation and hardening: the next loop, mandatory before any exposure on a network. This loop does not confine the paths the engine reads; it says so.
- The conversation with the archivist (distil, express), voice memos, the capture of a page from a browser, images described by a model if that needs a new provider call path.
- A watched folder, a clipboard watcher, any capture that runs by itself.
- Other model providers.
- Anything on a network, a cloud machine, accounts, billing.
- New extraction formats: the engine reads what it reads today; the list is shown, not extended.

## Loop contract
Follow the loop described in `LOOP.md` at the repository root: **Mission** → **Discover** → **Plan** → **Build** → **Validate** → **Document** → **Report**. If `LOOP.md` is missing, say so in your report and follow these steps anyway.

For this loop:
- **Discover:** Read STATUS.md, BACKLOG.md, ARCHITECTURE.md, CLAUDE.md, the manager and the intake routes named in the context; try each route by hand on a throwaway Brain with the stand-in model and write down what it returns, what it files, what it refuses and what it writes in the journal.
- **Plan:** The manager's functions and the client first, with tests; then the plain commands; then the dialog and the result screen.
- **Build:** One commit per layer: the core and client, the commands, the panel, the documents and pictures.
- **Validate:** Run the panel for real in a terminal on a throwaway Brain: a note, a file, a folder, an address served locally; take the pictures from the real panel and write the run down.
- **Document:** README, then STATUS, BACKLOG, PRODUCT, ARCHITECTURE; the devlog entry with pictures; the report.

## Acceptance criteria
- [ ] Experience: Giving something to a Brain takes one key, one choice and one field; the owner never has to know a route or a format.
- [ ] Experience: The moment after a capture is the point of the product: one sees the archivist decide, in words, where the thing goes and why.
- [ ] Experience: A folder never surprises: the count is shown before anything is taken, and one can stop.
- [ ] Experience: A refusal never looks like a crash: one line, what was wrong, what to do.
- [ ] A note typed in the dialog becomes an item of that Brain; with the stand-in model the result names the place it was filed in; the Library shows it there.
- [ ] A text or Markdown file given by its path becomes an item whose text is the file's; the original is kept if the engine keeps originals, and the panel says where.
- [ ] A folder with several readable files and one that is not: the count before, the progress during, a result that says how many were taken and names the one refused with its reason; stopping in the middle leaves what was taken and takes nothing more.
- [ ] A web address served by a local test server becomes an item with the page's title and text; an address that does not answer gives one line and no item. No test calls the outside.
- [ ] The same thing captured twice is said to be a duplicate, or the mission's report says plainly that the engine does not detect it on this path.
- [ ] With no model each capture stays in the Inbox with a line that says why; after a key is saved it is filed without a restart.
- [ ] Each capture exists as a plain command with --json and an exit code that tells success from refusal.
- [ ] The journal names the owner as the author of a capture; the Journal tab shows it.
- [ ] At 80 columns the dialog and the result are readable and their keys are listed.
- [ ] The default test command passes offline with no key; the count before and after is said. The engine still never imports the panel's library.
- [ ] One real run by the piloting session with the real model: a note, a file and a web address captured by the commands or the panel, each filed; said honestly which of the two was used and what address was fetched.
- [ ] The source repository (second-brain-gd) is untouched; no engine is left running; ~/.local/share/archivist and the owner's own test home are not touched.
- [ ] Real use: the real commands run in a terminal, as a user would type them (not only through tests that call the code directly), with screenshots or transcripts in the devlog; what is handed to the user to use (a link, a command, a password) is tried exactly as it is written to them; if that cannot run here, the check is `not_run`, carried over and named in the summary.
- [ ] This mission is saved as `loops/005-mission.md` and the report as `loops/005-report.json`.
- [ ] The project documents listed in `LOOP.md` and their diagrams are updated wherever this loop changed what they describe.
- [ ] If the devlog standard is on: `devlog/loop-005.html` tells this loop and is linked from `devlog/index.html`.

## Risks and unknowns
- A path typed in the panel is read by the engine with the user's rights: any file of the machine can be taken into a Brain. That is the owner's own act on their own machine, but it is the same route that must be closed or confined before any exposure; say it in ARCHITECTURE and keep it in the hardening list.
- The fetch of a web address can be pointed at the machine itself or at a private network. Read what the engine refuses today and say it; do not widen it.
- A large folder: thousands of files, each with a model call that costs money. Show the count and, if the engine can estimate it, the cost before the run; never start a folder without a confirmation.
- A capture filed while the engine is busy filing: the engine answers nobody during a model call on its event loop (known since Loop 002). The panel must stay readable and say « busy », not freeze.
- Text typed in a terminal dialog: long text, pasted text with control characters, non-Latin text. Test them.
- The content of a captured file must not end in the manager's logs or in an error line.

## Honest reporting
The honest reporting rules in `LOOP.md` apply: a test is `passed` only if you ran it and saw it pass; anything not executed is `not_run`. Only the user accepts a loop.

## Report
Write `loops/005-report.json` (format in `LOOP.md`), starting from these values, then give the user a short summary. Do not add a status or acceptance field.

```json
{
  "schemaVersion": "loop0.report/1",
  "projectId": "archivist",
  "loopId": "loop-005"
}
```
