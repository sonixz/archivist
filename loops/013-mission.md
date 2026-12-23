# Loop 013 — A first-run guide in English, about this engine · Archivist

> Mission rendered by loop0 · 2026-12-23 · save as `loops/013-mission.md` before building
> Project: `archivist` · Loop: `loop-013` · Repository: existing — inspect before changing · Size: small

## Objective
A new Brain opens on three short notes, in English, that say what this engine does: a memory agents write to, an archivist that files, a search by meaning. A Brain that still holds the old French guide untouched gets the new one in its place, once, and nothing else of it moves.

## Context
- GUIDE in archivist/brain/seed.py is five French notes that describe the desktop app: a bar at the bottom, a window to drop files on, F8 to speak.
- There is no setting to start without a guide; ARCHIVIST_SEED=demo is for the tests.

## Request (user’s words)
> On 2026-12-23 the owner asked, through another session, that the first-run guide be reviewed and be in English, and delegated its text. (A decision, not words: the rule of this repository.)

## The promise — mandatory
The product's promise makes these mandatory. They are in scope even if the loop is small.

- The data is its owner's: an update changes nothing they wrote.
- What a guide says is true of the engine it comes with.

## Decisions
### Confirmed by the user — requirements
- **The guide:** Three notes in English, in the place Getting started, source seed, with the text given — Asked on 2026-12-23; a sentence that is not true of this engine is reported, not shipped.
- **The old guide:** Replaced once when its five notes are exactly as written, recorded by a setting; else nothing is touched
- **No guide:** ARCHIVIST_SEED=none starts a Brain with its Inbox only

### Proposed — recommendations, not confirmed; you may revisit them with a stated reason
- **An old guide something else links to:** Left alone: replacing it would remove a link of the owner's item

## Carried over — not finished
These items were not completed according to the previous report. They are not done.

- The export of the owner's own Brain was not tried.
- Tests that fail now and then on the machine that builds: panel, restart, filing, undo; the cause is not proven.
- The fields of typed items do not travel in a pack.
- An undo and the limit of proposals that do not depend on the wall clock.

## Scope
- The three notes, each sentence checked against the code.
- The replacement at the start of an engine, without a migration.
- ARCHIVIST_SEED=none, documented.
- Tests: a new Brain; an untouched French guide, once only; one note edited; one deleted; none.
- A Brain made by the engine before this change, with 1,861 items, opened by the new one.

## Out of scope
- A guide in several languages.
- The French of the archivist's prompt and receipts: a product decision.

## Loop contract
Follow the loop described in `LOOP.md` at the repository root: **Mission** → **Discover** → **Plan** → **Build** → **Validate** → **Document** → **Report**. If `LOOP.md` is missing, say so in your report and follow these steps anyway.

## Acceptance criteria
- [ ] Experience: Someone who opens a new Brain reads in three notes how an agent gets access, what waits for them, and how to find things.
- [ ] An untouched French guide is replaced once; every other row of the Brain is the same before and after.
- [ ] A French guide with a note edited or gone is left as it is.
- [ ] With ARCHIVIST_SEED=none a new Brain has its Inbox and no note, and stays so when the variable is removed.
- [ ] The fix is one commit on a branch cut from e6e6541, without a migration.
- [ ] The whole test suite passes offline on both branches, on Python 3.12 and 3.13.
- [ ] tools/check_public.py passes.
- [ ] Real use: real requests sent to the running service (not only through tests that call the code directly), with screenshots or transcripts in the devlog; what is handed to the user to use (a link, a command, a password) is tried exactly as it is written to them; if that cannot run here, the check is `not_run`, carried over and named in the summary.
- [ ] This mission is saved as `loops/013-mission.md` and the report as `loops/013-report.json`.
- [ ] The project documents listed in `LOOP.md` and their diagrams are updated wherever this loop changed what they describe.
- [ ] If the devlog standard is on: `devlog/loop-013.html` tells this loop and is linked from `devlog/index.html`.

## Risks and unknowns
- The new notes get their vectors with the owner's model key, as the old ones did.

## Honest reporting
The honest reporting rules in `LOOP.md` apply: a test is `passed` only if you ran it and saw it pass; anything not executed is `not_run`. Only the user accepts a loop.

## Report
Write `loops/013-report.json` (format in `LOOP.md`), starting from these values, then give the user a short summary. Do not add a status or acceptance field.

```json
{
  "schemaVersion": "loop0.report/1",
  "projectId": "archivist",
  "loopId": "loop-013"
}
```
