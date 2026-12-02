# Quality cases: results

The cases are `cases.jsonl`; the runner is `run.py`. It spends real model credit and is never part of the
default test command.

## 2026-11-30 · the default filing model (`gpt-6-sol`), a new Brain

26 cases (15 English, 11 French), proposed one after the other by a trusted client.

| What is judged | Right |
|---|---:|
| The kind of place (project, area, resource) | 24 of 24 |
| An acceptable place | 24 of 24 |
| The links one expected | 6 of 10 |
| Kept in the Inbox, or not, as expected | 26 of 26 |
| The type of a typed item | 2 of 2 |

- **Both vague items stayed in the Inbox**; one got a question back (« What action did you agree to take on
  the call? »).
- **The four missed links**: the note on the nightly vacuum to the pool-size note, the second recipe to the
  first, the tax papers to the household budget, the compost to the sowing calendar. In each case the two items
  were filed in the same place; the link between them was not made.
- **The correction** of an earlier note was linked to the note it corrects. Both stay: the archivist does not
  mark the earlier one as superseded.
- **Titles**: 18 of 26 were rewritten.
- **Time**: 1.9 to 3.7 seconds per item.
- **Usage, from the engine's events**: 26 model calls, 38,348 tokens in, 5,379 out, an estimated 0.13 USD, about
  half a cent per item. The estimate uses the engine's price table, not an invoice; vectors are not counted.
- **Memory**: 57 MB of resident memory at the peak.

After the run, two items were proposed again by another client, once under their first title and once under
the title the archivist gave them: all four were refused, with a receipt naming the existing item.

What this does not say: these cases were written for the purpose, in a clean Brain. They judge whether the
filing is sensible, not whether it suits a given person's way of organising.
