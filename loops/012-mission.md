# Loop 012 — A Brain that holds an imported pack can be exported · Archivist

> Mission rendered by loop0 · 2026-12-23 · save as `loops/012-mission.md` before building
> Project: `archivist` · Loop: `loop-012` · Repository: existing — inspect before changing · Size: small

## Objective
What came into a Brain as a layer (a pack or a folder) leaves in an export like the rest. Today POST /packs/export answers 500 as soon as the selection holds one item or one place of a layer.

## Context
- export (archivist/brain/packs.py) copies the rows of spaces and notes with their layer_id, which refers to pack_layers, a table the pack leaves empty; foreign keys are on, so the copy fails before layer_id is set to NULL.
- Reproduced at 10109f4: everything, a place of the layer, one item of the layer, and a place of the owner's own once an item of the layer was moved into it.

## Request (user’s words)
> On 2026-12-23 another session reported that the owner wants to take his data out as a pack, that his Brain is one imported pack, and asked for the fix as the one before it was made. (A decision, not words: the rule of this repository.)

## The promise — mandatory
The product's promise makes these mandatory. They are in scope even if the loop is small.

- The data is its owner's: what went in can come out.

## Decisions
### Confirmed by the user — requirements
- **Two branches:** The fix and its tests on the working branch, and alone on a branch cut from 10109f4, without a migration; nothing is pushed — Asked on 2026-12-23; the push waits for the owner's word.

### Proposed — recommendations, not confirmed; you may revisit them with a stated reason
- **How:** The copy never takes layer_id — Foreign keys stay on: they still catch any other mistake.

## Scope
- The fix in export.
- Tests: a Brain that holds a layer, exported whole, by a place of the layer and by one item, then imported elsewhere and counted; a layer made from a folder; the route on a started engine.
- A test that fails if a table of the pack ever refers to a table the pack leaves empty.

## Out of scope
- The pack format.
- The fields of typed items, which do not travel in a pack (known, in the backlog).
- Pushing.

## Loop contract
Follow the loop described in `LOOP.md` at the repository root: **Mission** → **Discover** → **Plan** → **Build** → **Validate** → **Document** → **Report**. If `LOOP.md` is missing, say so in your report and follow these steps anyway.

## Acceptance criteria
- [ ] Experience: Someone who imported a pack exports their whole Brain and finds every item in the file.
- [ ] The new tests fail on the code before the fix and pass after it.
- [ ] The exported pack holds no layer_id and the Brain exported keeps its layer.
- [ ] The branch cut from 10109f4 changes only archivist/brain/packs.py and tests/python/test_packs.py.
- [ ] The whole test suite passes offline on both branches, on Python 3.12 and 3.13; the count before and after is said.
- [ ] tools/check_public.py passes.
- [ ] Real use: real requests sent to the running service (not only through tests that call the code directly), with screenshots or transcripts in the devlog; what is handed to the user to use (a link, a command, a password) is tried exactly as it is written to them; if that cannot run here, the check is `not_run`, carried over and named in the summary.
- [ ] This mission is saved as `loops/012-mission.md` and the report as `loops/012-report.json`.
- [ ] The project documents listed in `LOOP.md` and their diagrams are updated wherever this loop changed what they describe.
- [ ] If the devlog standard is on: `devlog/loop-012.html` tells this loop and is linked from `devlog/index.html`.

## Risks and unknowns
- The machine's clock jumps by 73 seconds: tests that compare dates can fail for that reason; a failure is repeated on the code before the fix too.

## Honest reporting
The honest reporting rules in `LOOP.md` apply: a test is `passed` only if you ran it and saw it pass; anything not executed is `not_run`. Only the user accepts a loop.

## Report
Write `loops/012-report.json` (format in `LOOP.md`), starting from these values, then give the user a short summary. Do not add a status or acceptance field.

```json
{
  "schemaVersion": "loop0.report/1",
  "projectId": "archivist",
  "loopId": "loop-012"
}
```
