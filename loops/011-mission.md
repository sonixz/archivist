# Loop 011 — A pack that holds the same item twice is imported · Archivist

> Mission rendered by loop0 · 2026-12-23 · save as `loops/011-mission.md` before building
> Project: `archivist` · Loop: `loop-011` · Repository: existing — inspect before changing · Size: small

## Objective
A pack that holds two items with the same title and text is imported: the item is taken once, with one vector and one record, and the counts say what happened. Today the whole import is lost with an HTTP 500.

## Context
- import_pack (archivist/brain/packs.py) maps the second of two identical items of a pack to the id just given to the first, then inserts a vector and an item_meta row for that id twice: UNIQUE constraint failed: note_embeddings.note_id (or item_meta.note_id).
- The owner met it on 2026-12-22 while importing a pack of a real Brain; an engine pinned at 79cba77 needs the fix without migration 0021.

## Request (user’s words)
> On 2026-12-23 another session reported that the owner is blocked by this failure and asked for the fix as a small loop of its own. (A decision, not words: the rule of this repository.)

## The promise — mandatory
The product's promise makes these mandatory. They are in scope even if the loop is small.

- What is taken into a Brain is taken whole or not at all, and the counts are true.

## Decisions
### Confirmed by the user — requirements
- **One row per new item:** One vector and one item_meta row per new item, the first one met — Asked by the reporting session, 2026-12-23.
- **Two branches:** The fix and its tests on the working branch, and alone on a branch cut from 79cba77; nothing is pushed — The push waits for the owner's word.

### Proposed — recommendations, not confirmed; you may revisit them with a stated reason
- **The counts:** duplicates counts what was already in the Brain; a new count, repeated, what the pack holds more than once — Both were told as already here, which is not true of the second.
- **What follows from the same cause:** The merged item is not related to itself, and the same source is not attached to it twice — Two identical items are each other's closest idea.

## Carried over — not finished
These items were not completed according to the previous report. They are not done.

- The limit of proposals on a clock that does not jump.
- The journal of calls: pages, filters and figures in the panel, a plain command, a ceiling on its rows.
- A real key under ARCHIVIST_KEY_SOURCE=brain.

## Scope
- Tests that fail before the fix: twins with vectors only, twins with vectors and records, through import_pack and through POST /packs/import.
- The fix in import_pack.
- A test that a failed import leaves nothing in the database.
- A reading of every other insert of the engine for the same weakness.

## Out of scope
- The pack format and the export.
- The items in the trash that make an imported item count as already there.
- Pushing.

## Loop contract
Follow the loop described in `LOOP.md` at the repository root: **Mission** → **Discover** → **Plan** → **Build** → **Validate** → **Document** → **Report**. If `LOOP.md` is missing, say so in your report and follow these steps anyway.

## Acceptance criteria
- [ ] Experience: Someone who imports a pack with repeated items gets their items and reads how many were repeated.
- [ ] The new tests fail on the code before the fix and pass after it, on both branches.
- [ ] items, duplicates, repeated and vectors_copied add up and match the rows of the database.
- [ ] The branch cut from 79cba77 changes only archivist/brain/packs.py and tests/python/test_packs.py.
- [ ] The whole test suite passes offline on both branches; the count before and after is said.
- [ ] tools/check_public.py passes.
- [ ] Real use: real requests sent to the running service (not only through tests that call the code directly), with screenshots or transcripts in the devlog; what is handed to the user to use (a link, a command, a password) is tried exactly as it is written to them; if that cannot run here, the check is `not_run`, carried over and named in the summary.
- [ ] This mission is saved as `loops/011-mission.md` and the report as `loops/011-report.json`.
- [ ] The project documents listed in `LOOP.md` and their diagrams are updated wherever this loop changed what they describe.
- [ ] If the devlog standard is on: `devlog/loop-011.html` tells this loop and is linked from `devlog/index.html`.

## Risks and unknowns
- Two identical items can have different records (another summary, another place): the first one met is kept, the other is not.

## Honest reporting
The honest reporting rules in `LOOP.md` apply: a test is `passed` only if you ran it and saw it pass; anything not executed is `not_run`. Only the user accepts a loop.

## Report
Write `loops/011-report.json` (format in `LOOP.md`), starting from these values, then give the user a short summary. Do not add a status or acceptance field.

```json
{
  "schemaVersion": "loop0.report/1",
  "projectId": "archivist",
  "loopId": "loop-011"
}
```
