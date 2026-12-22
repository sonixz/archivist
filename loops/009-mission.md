# Loop 009 — A journal of the agents' calls that lasts, and its figures over time · Archivist

> Mission rendered by loop0 · 2026-12-22 · save as `loops/009-mission.md` before building
> Project: `archivist` · Loop: `loop-009` · Repository: existing — inspect before changing · Size: medium

## Objective
The owner of a Brain can see every call its agents made, not only the last fifty since the engine started: when, who, which tool, how long, how large the answer was, and whether it was accepted, refused (and why) or failed. The journal survives a restart, is read by pages and by dates, gives counts by agent, by tool, by day and by hour, and is kept for a time the owner chooses.

## Context
- GET /mcp/calls answers the last fifty calls from memory (archivist/mcp/server.py, class Activity); a restart empties the list. Each client keeps a total and a last-seen date in mcp_clients.
- Read in the code: a call refused because of the client's level, or that names an unknown tool, is raised before the activity starts, so today it is neither listed nor counted.
- GET /assistant/costs is the model to follow for figures over time: UTC days, every day of the range with zeros, one route, read only.
- Callers of /mcp/calls that exist today read the fields at, client, tool, ms, ok, size and kept: the panel of this repository, and a web console built on the published engine.
- The schema is twenty migrations, byte for byte the source's; a change of schema is a new numbered file (CLAUDE.md). The source repository is still at 0020 (looked at on 2026-12-22).

## Request (user’s words)
> On 2026-12-22 the owner decided to use this engine as it is published, to integrate it in a web console and to improve it as needs show; and asked that all the MCP calls be logged and visible in a dashboard. (Decisions, not words: the rule of this repository.)

## The promise — mandatory
The product's promise makes these mandatory. They are in scope even if the loop is small.

- Local first: the journal stays in the Brain's own database, is read with the owner's token only, and nothing leaves the machine.
- What an agent sent or received is not copied in the journal: no argument, no content, no token.
- The repository says only what works today: what the journal leaves out is said where it is documented.

## Decisions
### Confirmed by the user — requirements
- **All the MCP calls are logged and can be shown in a dashboard:** A journal that lasts, with figures over time, as one loop — Owner, 2026-12-22.

### Proposed — recommendations, not confirmed; you may revisit them with a stated reason
- **Where it is kept:** A table of the Brain's database, migration 0021 — The repository's rule for a change of schema. It is backed up with the Brain; a restore brings back the journal of that day, as it does for the costs.
- **What a row is:** One row per tools/call of a known client, refused ones included; a revoked client's call is a refused row; an unknown token is not journaled — A caller nobody knows must not be able to fill the disk.
- **Pages:** A cursor (before = the last id read), with the total — Numbered pages shift while agents call.

### Assumed — revisit if the environment says otherwise
- **How long:** 90 days unless the owner sets another number of days (1 to 3650) for this Brain — The owner asked for a limit, not for a number.

## Carried over — not finished
These items were not completed according to the previous report. They are not done.

- Isolation and hardening, before any exposure on a network; the durable audit of calls is one line of it.
- The conversation screen was never tried with the real provider.

## Scope
- Migration 0021: one row per call with the instant, the client (id and name of that day), the tool, the milliseconds, the size of the answer, the outcome (ok, refused, failed) and the reason; the indexes the reads need.
- The engine writes the row where the call ends, refusals by level and unknown tools included; the client's total counts the same calls.
- GET /mcp/calls reads the journal: newest first, by pages, between two dates (UTC days or instants), by client, tool and outcome, with the total; the fields callers read today stay.
- GET /mcp/calls/stats: totals, by client, by tool, every day and every hour of the range with zeros.
- GET and PUT /mcp/calls/keep: the number of days kept; what is older is deleted at the start, about once an hour while agents call, and when the number is lowered.
- The panel's MCP tab reads the journal and says how long it is kept.
- Tests of each part, over HTTP on a really started engine, a restart included; a measure on 100,000 calls.
- The documents that say the calls are in memory only.

## Out of scope
- A chart or a page in a browser: another repository draws them.
- The model key, the words of the receipts: the next loop.
- A plain command that lists the calls; figures or filters in the panel.
- A remote caller, a tunnel, OAuth: nothing in this loop loosens the local rule.
- The arguments of a call or what it answered.

## Loop contract
Follow the loop described in `LOOP.md` at the repository root: **Mission** → **Discover** → **Plan** → **Build** → **Validate** → **Document** → **Report**. If `LOOP.md` is missing, say so in your report and follow these steps anyway.

## Acceptance criteria
- [ ] Experience: One request gives a dashboard its line of calls and its bars by hour, with nothing to compute or invent.
- [ ] Experience: Someone who reads a refused call understands why without opening a log.
- [ ] After a restart of the engine, GET /mcp/calls still lists the calls made before it.
- [ ] More than fifty calls are read by pages, each once, none missed, while new calls arrive.
- [ ] A call refused by the client's level, an unknown tool, a refused proposal and a tool that fails each have a row with the outcome and the reason.
- [ ] A range of dates returns the calls of those days only; a wrong date answers 422 with a sentence.
- [ ] In the figures, the sums by client, by tool, by day and by hour each equal the total; a day or an hour with no call is a zero.
- [ ] What is older than the limit is deleted, never shown, and the limit can be read and changed; a number out of bounds is refused.
- [ ] No argument, content or token of a call is found in the table.
- [ ] Every route of the journal refuses a missing token and a client's token.
- [ ] The answer of GET /mcp/calls keeps the fields at, client, tool, ms, ok, size, kept and active.
- [ ] A Brain made before this loop opens, gets the table and loses nothing.
- [ ] On 100,000 calls, a page and the figures of 30 days are measured and written down.
- [ ] The whole test suite passes offline; the count before and after is said.
- [ ] tools/check_public.py passes.
- [ ] Real use: real requests sent to the running service (not only through tests that call the code directly), with screenshots or transcripts in the devlog; what is handed to the user to use (a link, a command, a password) is tried exactly as it is written to them; if that cannot run here, the check is `not_run`, carried over and named in the summary.
- [ ] This mission is saved as `loops/009-mission.md` and the report as `loops/009-report.json`.
- [ ] The project documents listed in `LOOP.md` and their diagrams are updated wherever this loop changed what they describe.
- [ ] If the devlog standard is on: `devlog/loop-009.html` tells this loop and is linked from `devlog/index.html`.

## Risks and unknowns
- A journal row is a write at each call: measure what it adds.
- A reason can hold the title of an item (a duplicate is refused by its title): say so in the documents.
- The database grows with the calls: bound the texts, keep a limit, measure the size of 100,000 rows.
- The source could one day add its own 0021: a Brain opened by both would refuse; keep the note in CLAUDE.md.

## Honest reporting
The honest reporting rules in `LOOP.md` apply: a test is `passed` only if you ran it and saw it pass; anything not executed is `not_run`. Only the user accepts a loop.

## Report
Write `loops/009-report.json` (format in `LOOP.md`), starting from these values, then give the user a short summary. Do not add a status or acceptance field.

```json
{
  "schemaVersion": "loop0.report/1",
  "projectId": "archivist",
  "loopId": "loop-009"
}
```
