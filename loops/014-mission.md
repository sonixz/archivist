# Loop 014 — An issuer: a token that can only make accesses, and revoke its own · Archivist

> Mission rendered by loop0 · 2026-12-24 · save as `loops/014-mission.md` before building
> Project: `archivist` · Loop: `loop-014` · Repository: existing — inspect before changing · Size: medium

## Objective
The owner of a Brain can hand a program something narrower than the owner token: an issuer. With an issuer's token a program makes an access (an MCP client) for each agent it starts and revokes the accesses it made, on the two routes that exist for that, within a level and a trust the owner fixed when he made the issuer. It can do nothing else: it reads no item, lists no access, touches no access it did not make, changes no setting.

## Context
- Only the owner token can make an access today (POST /mcp/clients) and the same token opens everything: every item, every access, the backups, the model key's routes.
- A program that gives each agent its own access (it asks for one when an agent starts and revokes it when the agent is removed) therefore holds the owner token; where that program and its agents are the same user of the machine, an agent's script can read it.
- Such a program sends two requests: POST /mcp/clients with a name and a level, and DELETE /mcp/clients/<id>, each with a bearer token. It reads `id` and `token` in the first answer.
- An access is a row of mcp_clients, a table of the source's twenty migrations; this repository's own migrations start at 0021 and the older code opens a Brain that holds a table it does not know (tried on 2026-12-24 with 0021).

## Request (user’s words)
> On 2026-12-24 the owner asked, through another session, for an access to the memory of each agent's own, made by the program that starts the agents, without that program holding the owner token. (A decision, not words: the rule of this repository.)

## The promise — mandatory
The product's promise makes these mandatory. They are in scope even if the loop is small.

- The data is its owner's: nothing reads an item without a token the owner gave for reading.
- A token is shown once, kept as a hash, and never written in a log, an answer of a list or an error.
- What an older engine wrote is opened unchanged; a new table never changes a table of the source.

## Decisions
### Confirmed by the user — requirements
- **What it may do:** Make an access and revoke an access it made, on POST /mcp/clients and DELETE /mcp/clients/<id>; every other route answers it as it answers a stranger — Asked on 2026-12-24: only that, never an item, another's access or a setting.
- **Its bounds:** A level and a trust fixed by the owner at its creation and never changed afterwards; an access asked wider than the level is refused, not narrowed in silence; every access it makes takes the issuer's trust — Asked on 2026-12-24: at a level and a trust the owner fixed when he gave it.

### Proposed — recommendations, not confirmed; you may revisit them with a stated reason
- **Its name:** issuer, in the API (/mcp/issuers) and in the commands (archivist issuers); its token starts with sbiss_ — It says what it does and is not a word already used here (a user is an MCP client in the panel, a client in the API). The owner chooses the word.
- **Counted and capped:** Counted, and capped: an issuer has a number of accesses it may have live at once, 20 unless the owner gives another (1 to 500); one more is refused until one is revoked — A token that leaks could otherwise make accesses without end; a cap of live accesses costs a program nothing when it revokes what it no longer uses.
- **Revoking an issuer:** Revokes at once every live access it made, unless the owner asks to keep them — One revokes an issuer when its program ends or its token leaked: what it handed out is in the same hands. Keeping them is a choice at that moment.
- **Where it is kept:** A new migration, 0022, with two tables of its own (the issuers; which access each one made); mcp_clients is not altered — An older engine and the source open a Brain that holds tables they do not know; a column added to a table of the source is a wider change.
- **Listing its own accesses:** Not given: an issuer cannot list, even its own — Asked for making and revoking only. A program keeps the ids it was given.

### Deferred — do not build now
- **The panel:** Not in this loop: the commands and the API first; the list of users says in JSON who made each access — The word shown in the panel is the owner's to choose first.

## Carried over — not finished
These items were not completed according to the previous report. They are not done.

- The export of the owner's own Brain was not tried.
- Tests that fail now and then on the machine that builds: panel, restart, filing, undo; the cause is not proven.
- The fields of typed items do not travel in a pack.
- An undo and the limit of proposals that do not depend on the wall clock.

## Scope
- Migration 0022: the issuers (name, level, trust, limit, hash of the token, when made, last used, how many made and refused, when revoked) and which access each made.
- Owner routes: GET /mcp/issuers, POST /mcp/issuers, DELETE /mcp/issuers/<id> (with the choice to keep its accesses).
- POST /mcp/clients and DELETE /mcp/clients/<id> accept an issuer's token, within its bounds; with the owner token they answer as before.
- GET /mcp/clients (owner) says for each access which issuer made it.
- Commands: archivist issuers list, add, revoke; the token printed once.
- Tests: each thing an issuer may do, and each thing it may not, against a started engine; the functions on a database; the migration's checksum; the commands.
- Documents: docs/engine-api.md, docs/commands.md, SECURITY.md, ARCHITECTURE.md, STATUS.md, BACKLOG.md, the devlog.

## Out of scope
- An issuer in the panel.
- Tokens that expire, salted hashes, a limit on failed attempts: the hardening loop.
- A change of an issuer's bounds after its creation: one makes another issuer.
- Any change in a program that uses an issuer: it is outside this repository.

## Loop contract
Follow the loop described in `LOOP.md` at the repository root: **Mission** → **Discover** → **Plan** → **Build** → **Validate** → **Document** → **Report**. If `LOOP.md` is missing, say so in your report and follow these steps anyway.

For this loop:
- **Validate:** Start an engine, make an issuer with the command, and send the two requests of a program that gives each agent an access, with the issuer's token: make, use the access over /mcp, revoke. Open with the new engine a Brain filled by the engine of before, then open it again with the engine of before.

## Acceptance criteria
- [ ] Experience: the owner makes an issuer in one command, gives its token to a program, and that program's two requests work unchanged with it in place of the owner token.
- [ ] With an issuer's token: an access is made at a level within its bounds, with the issuer's trust; a wider level is refused with a sentence that names the bound; one more than its limit is refused; an access it made is revoked; an access it did not make is not, and the answer does not say whether it exists.
- [ ] With an issuer's token every other route is refused: the items, the search, the list of accesses, the level of an access, the proposals, the settings of the journal, the backups, the model key, the issuers themselves, and /mcp.
- [ ] With the owner token, POST /mcp/clients and DELETE /mcp/clients/<id> answer exactly as before; the tests that existed pass unchanged.
- [ ] Revoking an issuer refuses its token at once and revokes its live accesses; with the choice to keep them, they stay and still answer.
- [ ] An issuer's token is in the answer of its creation only: not in a list, an error, the engine's log or the database (its hash is).
- [ ] A Brain made before this loop opens with the new engine (migration 0022 applied, every other table the same); the engine of before opens that Brain again and its accesses answer.
- [ ] The whole test suite passes offline; the lint and tools/check_public.py pass.
- [ ] Real use: real requests sent to the running service (not only through tests that call the code directly), with screenshots or transcripts in the devlog; what is handed to the user to use (a link, a command, a password) is tried exactly as it is written to them; if that cannot run here, the check is `not_run`, carried over and named in the summary.
- [ ] This mission is saved as `loops/014-mission.md` and the report as `loops/014-report.json`.
- [ ] The project documents listed in `LOOP.md` and their diagrams are updated wherever this loop changed what they describe.
- [ ] If the devlog standard is on: `devlog/loop-014.html` tells this loop and is linked from `devlog/index.html`.

## Risks and unknowns
- An issuer's token is a bearer token like the others: who reads it can make accesses within its bounds until the owner revokes it.
- A trusted issuer makes accesses whose proposals are filed without the owner's approval: the owner's choice at its creation, off by default.
- The tests that wait by the wall clock fail when the building machine's clock steps.

## Honest reporting
The honest reporting rules in `LOOP.md` apply: a test is `passed` only if you ran it and saw it pass; anything not executed is `not_run`. Only the user accepts a loop.

## Report
Write `loops/014-report.json` (format in `LOOP.md`), starting from these values, then give the user a short summary. Do not add a status or acceptance field.

```json
{
  "schemaVersion": "loop0.report/1",
  "projectId": "archivist",
  "loopId": "loop-014"
}
```
