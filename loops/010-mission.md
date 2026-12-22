# Loop 010 — The model key comes from where the owner put it, and is never repeated · Archivist

> Mission rendered by loop0 · 2026-12-22 · save as `loops/010-mission.md` before building
> Project: `archivist` · Loop: `loop-010` · Repository: existing — inspect before changing · Size: small

## Objective
The owner decides which key the archivist spends. An engine can be told to use only the key saved in its Brain; it says at its start where its key comes from; and a key that is refused is never repeated, in an answer or in a log. The receipts an agent reads no longer speak of a desktop app that is not there.

## Context
- archivist/keystore.py takes the key saved in the Brain, else OPENAI_API_KEY from the environment; GET /keys/openai answers source « env » and nothing says so at the start. A shell can hold that variable for another tool.
- PUT /keys/openai checks the length with a model: the framework's default 422 answer repeats the refused value in a field `input`. Every route that takes a body has the same default.
- The receipt of a waiting proposal says « in the app »; the relay asks « is the app open? ».

## Request (user’s words)
> On 2026-12-22 the owner said that when a key has to be given to the archivist, it is given from the web interface, and asked that the findings of the console built on this engine be worked through here. (Decisions, not words: the rule of this repository.)

## The promise — mandatory
The product's promise makes these mandatory. They are in scope even if the loop is small.

- Your own model key: spent only where its owner meant it to be.
- A model key is never shown, printed or logged.

## Decisions
### Confirmed by the user — requirements
- **Who chooses the key:** The owner gives it, from an interface — Owner, 2026-12-22.

### Proposed — recommendations, not confirmed; you may revisit them with a stated reason
- **How to say it:** ARCHIVIST_KEY_SOURCE=brain: only the key saved in the Brain; not set, or any: as today — Those who export the variable today keep what they have.
- **The error:** No refused value in any 422 of the engine, not only for the key — One handler; a token or a private text can be refused too.

## Carried over — not finished
These items were not completed according to the previous report. They are not done.

- The journal of calls: pages, filters and figures in the panel, a plain command, a ceiling on its rows.
- The suite on Python 3.12 was not run in Loop 009.
- Isolation and hardening, before any exposure on a network.

## Scope
- ARCHIVIST_KEY_SOURCE, checked at the start, obeyed everywhere the engine reads a key, documented in .env.example and docs/configuration.md.
- The first line of an engine's start says where its key comes from, and when a key of the environment is ignored; GET /keys/openai says which rule applies.
- The panel and archivist status do not announce a key of the environment that the engine will ignore.
- 422 answers without the refused value; a key that holds a space, a line break or an accent is refused with a sentence, before it is used.
- The receipts and messages that speak of an app, where an agent or a user reads them.

## Out of scope
- Encrypting the key file: waits for a decision of the owner.
- A remote caller: waits for a decision of the owner.
- The French of the archivist's prompt and receipts: a product decision.
- Names baked into data (the MCP server name second-brain).

## Loop contract
Follow the loop described in `LOOP.md` at the repository root: **Mission** → **Discover** → **Plan** → **Build** → **Validate** → **Document** → **Report**. If `LOOP.md` is missing, say so in your report and follow these steps anyway.

## Acceptance criteria
- [ ] Experience: Someone who starts an engine knows from its first line which key it will spend.
- [ ] With ARCHIVIST_KEY_SOURCE=brain and OPENAI_API_KEY set, the engine has no key until one is saved in the Brain, then uses that one.
- [ ] Without the variable, nothing changes for those who export OPENAI_API_KEY.
- [ ] A wrong value stops the start with one line that names the variable.
- [ ] The first line of the start says where the key comes from, never the key or a part of it.
- [ ] A refused key (too short, too long, not in an object, with a line break, with an accent) is in neither the answer nor the engine's log.
- [ ] The receipt of a waiting proposal names no app.
- [ ] The whole test suite passes offline, on Python 3.12 and 3.13; the count before and after is said.
- [ ] tools/check_public.py passes.
- [ ] Real use: real requests sent to the running service (not only through tests that call the code directly), with screenshots or transcripts in the devlog; what is handed to the user to use (a link, a command, a password) is tried exactly as it is written to them; if that cannot run here, the check is `not_run`, carried over and named in the summary.
- [ ] This mission is saved as `loops/010-mission.md` and the report as `loops/010-report.json`.
- [ ] The project documents listed in `LOOP.md` and their diagrams are updated wherever this loop changed what they describe.
- [ ] If the devlog standard is on: `devlog/loop-010.html` tells this loop and is linked from `devlog/index.html`.

## Risks and unknowns
- A caller that reads the field `input` of a 422 answer loses it: none is known in this repository.

## Honest reporting
The honest reporting rules in `LOOP.md` apply: a test is `passed` only if you ran it and saw it pass; anything not executed is `not_run`. Only the user accepts a loop.

## Report
Write `loops/010-report.json` (format in `LOOP.md`), starting from these values, then give the user a short summary. Do not add a status or acceptance field.

```json
{
  "schemaVersion": "loop0.report/1",
  "projectId": "archivist",
  "loopId": "loop-010"
}
```
