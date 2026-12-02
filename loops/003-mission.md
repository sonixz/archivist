# Loop 003 — The manager: a control panel in the terminal for projects, Brains and their users · Archivist

> Mission rendered by loop0 · 2026-12-01 · save as `loops/003-mission.md` before building
> Project: `archivist` · Loop: `loop-003` · Repository: existing — inspect before changing · Size: large

## Objective
Typing `archivist` opens a control panel in the terminal. It shows the environment the engine runs in; it lists projects, and creating a project creates a Brain with its own engine, its own data folder and its own port; inside a Brain one creates users (MCP clients with a token and a level), approves or rejects what agents propose, and sees that the system listens and what the archivist does. Everything is local. The person never handles the owner's token of an engine and never types curl. The same actions exist as plain commands for scripts.

## Context
- After Loop 002 the engine is one process for one Brain: one data folder, one port, one owner token given by an environment variable; clients, proposals and status are managed through its HTTP API with curl. The command `archivist` starts that single engine in the foreground.
- The engine's API already gives what a panel needs: /health, /system/status (paths, memory, storage), /mcp/status (clients and the last fifty calls, in memory), /mcp/clients (create, level, trusted flag, revoke), /mcp/proposals (list, approve, reject), /brain routes (counts, places, recent items, Inbox), usage events of the model.
- One process per Brain is the engine's design (rate limits, the filing queue and caches live in the process), and it is the shape isolation will take later: the manager therefore supervises one engine per project, it does not make one engine serve several Brains.
- A mock-up the owner had shows a dashboard with these tabs: Overview, Archivist, MCP, Experts, Access, Journal, Brains. The owner finds it solid and wants the terminal to be a little less complex. The terminal uses the same words where it shows the same thing, so that the two interfaces are recognisably one family.
- Decided by the owner on 2026-11-30: the engine has its own interface in the terminal, by default, in this repository; the desktop app keeps its own, and so does anything built outside this repository; a cloud machine is set aside for now.
- Known from Loop 002 and still true: the engine answers nobody while it files a trusted client's proposal. The panel must stay responsive and say « busy » rather than freeze or call a Brain « stopped » when it is only slow.

## Request (user’s words)
> The owner asked on 2026-11-30 for Loop 003 to be the interface in the terminal: a manager, local (the open-source project is local; a cloud machine is set aside). In it one sees the virtual environment and creates projects; a project gets a Brain, a Brain gets its users. Start simple. Earlier the same evening the owner had described a dashboard in the terminal that shows the state of the system: that it listens, its ports, that the archivist works, the semantic base; like Second Brain GD without its desktop interface. (The owner's words were removed for publication on 2026-12-01.)

## The promise — mandatory
The product's promise makes these mandatory. They are in scope even if the loop is small.

- An interface of its own, in the terminal, by default: `archivist` with no argument opens it, after the documented install, with nothing more to install or configure.
- The archivist is the only door: the panel creates users and approves proposals through the engine's own routes; it never writes to a Brain's database itself.
- Local only: every engine the manager starts binds a loopback address, and the panel says so.
- The repository says only what works today: each screen shows real state read from the engines; nothing is mocked or illustrative.

## Decisions
### Confirmed by the user — requirements
- **Loop 003:** The interface in the terminal is built now — Owner, 2026-11-30.
- **A manager:** A local control panel: the environment, projects, a Brain per project, users per Brain — Owner, 2026-11-30.
- **Local:** A cloud machine is set aside for now; the open-source project is local — Owner, 2026-11-30.
- **Start simple:** A first version that does the essential well — Owner, 2026-11-30.

### Proposed — recommendations, not confirmed; you may revisit them with a stated reason
- **One engine per project:** The manager supervises one engine process per Brain, each with its folder and its port — It is the engine's design, it needs no change of the data model, and it is the shape isolation will take.
- **What a user is:** An MCP client of the engine: a token shown once, a level, a trusted flag, a revocation — It exists and is tested; people with a login do not belong to a local engine.
- **The same words as the mock-up:** Tabs Overview, Archivist, MCP, Access, Journal, and Brains for the list — The owner finds that mock-up solid; one family of interfaces.
- **By default:** The interface library is a dependency of the package, installed with it — The owner asked for it by default; said to the owner on 2026-11-30, not contested.
- **The command:** `archivist` opens the panel; `archivist serve` runs one engine in the foreground — The panel is the default experience; scripts and services keep a plain command.
- **Engines outlive the panel:** A Brain started from the panel keeps running when the panel closes — Agents must keep reaching the Brain; the panel is a view, not the service.

### Assumed — revisit if the environment says otherwise
- **Licence, package name, variable names:** As before: MIT, archivist, ARCHIVIST_* — Reported twice to the owner, not contested, not confirmed in words.

### Deferred — do not build now
- **A durable record of calls:** Not in this loop — It needs a new table; it belongs with the audit of the hardening loop.

## Carried over — not finished
These items were not completed according to the previous report. They are not done.

- The engine answers nobody while it files a trusted client's proposal: the model call runs on the event loop, with a write transaction open.
- Search by meaning and related ideas compare every vector in plain Python; measure with real vectors end to end, then decide on an index.
- A client's first proposal copies the whole database as a restore point, even with automatic backups off.
- The same content under another title is filed twice; contradictions are not flagged; a correction does not supersede the item it corrects; places are named in the language of the first item filed there.
- The archivist's own filing has no author in the journal.
- Run the CI workflow at the first push; add a format check, a type check and a secret scanner; lint tools and quality there; pin actions by commit.
- Open a copy of a real Brain made by the desktop app.
- The key routes over HTTP; the Tesseract path of OCR.
- GET /health writes to the database at each call.
- Messages that still speak of « the app », the MCP server name second-brain, starter notes that describe the desktop app.
- The MCP SDK's notices are not in THIRD_PARTY_NOTICES.md; pydantic is declared only through fastapi; dead names left by the split; two unclosed-database warnings on Python 3.13.
- The stdio relay always calls 127.0.0.1.
- Hardening for a network: the whole list at the end of docs/extraction-inventory.md.
- Second Brain GD still carries its own copy of the engine, without the fixes of Loops 001 and 002.
- The owner's: the licence, the names, when the repository is joined to GitHub, the copyright holder's line, the product questions on duplicates and contradictions.

## Scope
- A manager home (by default the engine's data home) holding a registry of projects; each project has a name, a slug, one Brain in its own data folder under the home, a port kept from one start to the next, and a state (running, stopped, busy, failed with its reason).
- The manager starts and stops each Brain's engine as its own process, which keeps running when the panel is closed; it finds running engines again when it reopens; it generates the owner's token of each engine itself, keeps it private to the user (0600) and never shows it.
- Screen « Environment »: the Python version and the path of the virtual environment, the version of Archivist, the manager home and its size on disk, whether a model key is available (never its value) and where it would come from, the ports in use.
- Screen « Brains » (the projects): the list with state, address and port, items, Inbox, proposals waiting, memory; create a project (which creates and starts its Brain), start, stop, and remove from the list without deleting its data.
- Inside a Brain, tabs named as in the owner's mock-up where they match: Overview (counts, places, the latest items, the Inbox), Archivist (model set or not, the latest filings with their receipts, what waits, the estimated cost of the day from the engine's usage events), MCP (the address to give an agent, the clients' latest calls, live), Access (users: create with a name and a level, mark trusted, revoke; the token shown once with the configuration block to copy, and written nowhere by the panel), Journal (the timeline of changes by author).
- Proposals: a list of what waits, with who proposed what and why; approve or reject with one key, and the receipt shown.
- An existing single Brain in the default data folder (made by Loop 001's `archivist` command) is recognised and offered as a first project, in place, without moving or copying its data.
- Plain commands for scripts, with the same code underneath: `archivist status`, `archivist projects` (list, create, start, stop), `archivist users` (list, add, revoke), `archivist proposals` (list, approve, reject), each with `--json`; `archivist serve` runs one engine in the foreground as `archivist` did before. A terminal that cannot show the panel (no TTY, too small) gets a clear message and the plain commands.
- The panel works with the keyboard alone, shows its keys at the bottom, fits a terminal of 100 by 30, and stays readable in light and dark terminal themes.
- Tests: the manager's logic (registry, ports, start, stop, adoption, token privacy) against real engine processes with the fake model; the panel driven by the library's own test pilot (open, create a project, create a user, see a proposal arrive from an MCP client, approve it, stop the Brain); the plain commands.
- Screenshots of the real panel on real engines for the devlog and the README, made by the tests or a script, with no token in them.
- README: the quick start becomes `archivist`; what was curl becomes the panel or a plain command, with curl kept in a reference section. STATUS, BACKLOG, ARCHITECTURE, PRODUCT, devlog, report.

## Out of scope
- Anything on a network, a cloud machine, a container: set aside by the owner for now.
- A web interface, accounts, billing, plans: not in this repository.
- A durable record of MCP calls (a new table): the MCP tab shows what the engine keeps today, the last fifty calls in memory, and says so. For the hardening loop.
- The semantic map, the graph, a conversation with the archivist, the Experts tab of the site, backups management in the panel: later.
- Several Brains in one project, people with a login, roles beyond the engine's levels: a user is an MCP client with a token and a level.
- Moving the model call off the event loop: the isolation and hardening loop.
- Deleting a Brain's data from the panel.
- Any change in second-brain-gd.

## Loop contract
Follow the loop described in `LOOP.md` at the repository root: **Mission** → **Discover** → **Plan** → **Build** → **Validate** → **Document** → **Report**. If `LOOP.md` is missing, say so in your report and follow these steps anyway.

For this loop:
- **Discover:** Read STATUS.md, BACKLOG.md, ARCHITECTURE.md, CLAUDE.md and the routes the panel will call (archivist/api/app.py, mcp_routes.py, brain_routes.py, assistant/routes.py) before designing a screen; list what each screen reads and from which route.
- **Plan:** Write the manager's logic first, without any screen, with its tests; then the plain commands on it; then the panel on the same functions.
- **Build:** One commit per layer: the manager, the commands, the panel, the documents.
- **Validate:** Run the panel for real in a terminal (a pseudo-terminal is acceptable), create two projects and a user, send a proposal with the SDK client, approve it in the panel; take the screenshots there.

## Acceptance criteria
- [ ] Experience: From a fresh install to an agent connected: `archivist`, a name for the project, a name for the user, copy the block. No token typed, no file edited, no curl.
- [ ] Experience: Every screen says at its bottom which keys do what; nothing needs the mouse; Escape always goes back and never destroys anything.
- [ ] Experience: A destructive action (revoke a user, stop a Brain, reject a proposal) asks once, in one line, and says what will happen.
- [ ] Experience: The first screen answers at a glance: is the system up, on which ports, is the archivist able to file, does anything wait for me.
- [ ] After the documented install, `archivist` opens the panel in a terminal; with no project it offers to create one, and the Environment screen shows the Python version, the virtual environment's path, the Archivist version, the home and whether a model key is available.
- [ ] Creating a project named by the person creates a data folder for its Brain under the home, starts its engine on a free loopback port, and the list shows it running with its address within a few seconds; a second project gets another port and another folder; both answer /health.
- [ ] Closing the panel leaves the engines running; reopening it shows them running, with the same ports; stopping a Brain from the panel ends its process and frees its port; starting it again reuses its port and its data.
- [ ] In a Brain, creating a user shows its token once with the configuration block; a real MCP call with that token succeeds; revoking the user in the panel makes the same call fail at once.
- [ ] A proposal sent by an MCP client appears in the panel without restarting it; approving it there files the item and shows the receipt; rejecting another one leaves no item.
- [ ] The owner's token of an engine appears in no screen, no command output, no log and no screenshot; the file that holds it is readable by the user only; a test checks the mode and searches the outputs.
- [ ] While an engine is busy filing (the fake model slowed down), the panel keeps answering keys and shows that Brain as busy, not stopped.
- [ ] The plain commands do the same without the panel: create a project, add a user, list and approve a proposal, stop; `--json` gives machine output; in a pipe or a terminal too small, `archivist` prints one clear line instead of failing.
- [ ] An existing single Brain in the default data folder appears as a project that can be adopted; after adoption its items are the same and its files have not moved.
- [ ] Every engine started by the manager binds 127.0.0.1; no option of the panel or of the commands can make it bind another address.
- [ ] The default test command passes offline and without a model key, with the count before and after; no test was removed or weakened because it failed.
- [ ] The README's new quick start was run as written from a fresh clone; the screenshots in the devlog come from the real panel on running engines.
- [ ] git status in the source repository (second-brain-gd) is clean and its HEAD is 49fdae7.
- [ ] Real use: the real commands run in a terminal, as a user would type them (not only through tests that call the code directly), with screenshots or transcripts in the devlog; what is handed to the user to use (a link, a command, a password) is tried exactly as it is written to them; if that cannot run here, the check is `not_run`, carried over and named in the summary.
- [ ] This mission is saved as `loops/003-mission.md` and the report as `loops/003-report.json`.
- [ ] The project documents listed in `LOOP.md` and their diagrams are updated wherever this loop changed what they describe.
- [ ] If the devlog standard is on: `devlog/loop-003.html` tells this loop and is linked from `devlog/index.html`.

## Risks and unknowns
- A terminal interface library becomes a dependency of the engine: choose one that is maintained, pure Python, pinned and hash-locked; keep it out of the engine's import path so that `archivist serve` and the API never import it; say its licence in the notices.
- Engines left running after the panel closes can be forgotten: the list always shows them, `archivist status` lists them without the panel, and a stale registry entry (a dead pid, a port taken by something else) is detected and said, never trusted.
- The owner's token kept on disk by the manager is a new secret at rest: private file, never printed; regenerated at each start of an engine if the engine allows it.
- A panel tested only by a pilot may look wrong in a real terminal: take the screenshots from the real application and look at them; say which terminals were not tried.
- The command `archivist` changes meaning (it started one engine; it opens the panel): keep the old behaviour under `archivist serve`, keep `python -m archivist` working for a single engine if tests rely on it, and say the change at the top of the README section.
- Adopting an existing Brain could damage it: adopt in place, read only until the person starts it, and test with a copy made by the tests.
- Windows and macOS terminals: this loop is tried on Linux only; say so.

## Honest reporting
The honest reporting rules in `LOOP.md` apply: a test is `passed` only if you ran it and saw it pass; anything not executed is `not_run`. Only the user accepts a loop.

## Report
Write `loops/003-report.json` (format in `LOOP.md`), starting from these values, then give the user a short summary. Do not add a status or acceptance field.

```json
{
  "schemaVersion": "loop0.report/1",
  "projectId": "archivist",
  "loopId": "loop-003"
}
```
