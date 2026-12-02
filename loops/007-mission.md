# Loop 007 — What it costs: a Costs tab, and the model you chose used everywhere · Archivist

> Mission rendered by loop0 · 2026-12-02 · save as `loops/007-mission.md` before building
> Project: `archivist` · Loop: `loop-007` · Repository: existing — inspect before changing · Size: medium

## Objective
The owner of a Brain sees what the archivist's model calls cost: today, this week, this month, by kind of use and by model, with the average per item, and a ceiling they set that warns them. The figure counts every call the engine makes, vectors included, and says plainly that it is an estimate. And the model chosen in the panel is the one that files and the one that summarises.

## Context
- The repository is public since 2026-12-01 (github.com/sonixz/archivist), with a front page and a pre-release v0.1.0. 398 tests; the CI passes on Python 3.12 and 3.13.
- The engine records a usage event at model calls (archivist/assistant/core.py, _usage_event: the kind, the model, the tokens, an estimated cost from the price table in archivist/assistant/llm.py). GET /assistant/usage sums one day. The Archivist tab shows today's total. Read which calls record an event and which do not before designing: filing does; check summaries of documents, the description of pictures, and vectors (embeddings), which the documents say are not counted.
- A captured document is summarised with a fixed model (gpt-4o in archivist/sources/core.py) whatever the owner chose: docs/model-key.md says so. The owner asked that the chosen model be used.
- The estimate was never compared with the provider's invoice. Reading the provider's own usage needs another kind of key (an administration key) and is not in this repository.
- In a trial on 2026-12-01 thirteen items proposed over MCP were filed in about two seconds each with the real model.
- Rules of the manager (CLAUDE.md): it never opens a Brain's database, tokens and keys are never shown, Textual only under archivist/manager/panel, nothing private in the files, a changed command changes its document under docs/.

## Request (user’s words)
> The owner tried the public repository as a user on 2026-12-01, with a real model key and a real agent token, and found the trial conclusive. Asked what to enrich, the owner put first a view of the costs, since a Brain runs on the owner's own key; said that a model chosen in the panel must be the model used; and asked for a conversation with the archivist in the terminal, which is the loop after this one. (Decisions, not words: the rule of this repository.)

## The promise — mandatory
The product's promise makes these mandatory. They are in scope even if the loop is small.

- Local first, with your own model key: someone who pays the provider themselves can see what a Brain costs them without leaving the panel.
- The repository says only what works today: the figure is called an estimate everywhere it shows, and what it does not count is said.
- An interface of its own, in the terminal: the same figures as a plain command.

## Decisions
### Confirmed by the user — requirements
- **Loop 007:** The costs first — Owner, 2026-12-01: the cost view is number one.
- **The chosen model:** The model chosen for filing also summarises — Owner, 2026-12-01: a chosen model must be the model used.
- **The conversation with the archivist:** Loop 008, in the terminal — Owner, 2026-12-01, asked for it; the session proposed to give it a loop of its own.

### Proposed — recommendations, not confirmed; you may revisit them with a stated reason
- **No other key:** The tab uses the engine's own records; the provider's invoice is left for later — The owner was not sure another key was wanted; the estimate needs none.
- **The ceiling warns:** A warning at 80 and 100 percent, nothing blocked — Blocking the filing silently would lose more than it saves.
- **The tab's name:** Costs, key 8 — The owner said « cost ».

## Carried over — not finished
These items were not completed according to the previous report. They are not done.

- Isolation and hardening, mandatory before any exposure on a network.
- A file's item holds a summary, not the file's text; a typed note is not compared with what the Brain holds.
- Places take the language of the first item filed there; a finished matter was filed in an area, not in the archives (seen in the trial of 2026-12-01).
- The panel on Windows and macOS, and in other terminals, was never tried.
- The dependency updates opened on GitHub were not looked at.
- A view of the data and its links beyond lists: the desktop app on this engine, later.

## Scope
- Every model call of the engine records a usage event with its kind: filing, summary of a document, description of a picture, vectors. Add the missing ones with a price for the vector model in the price table.
- A read-only owner route that sums usage over a range of days: by day, by kind, by model, with the number of items filed in the range and the calls that have no price.
- A Costs tab in a Brain (key 8): today, the last 7 days, the last 30 days; a small bar per day; a table by kind of use and one by model; the average per item filed; the calls with no price; one line that says it is an estimate and what it leaves out.
- A monthly ceiling per Brain that the owner sets from the tab: the tab and the Brains screen warn when the month's estimate passes 80 percent and 100 percent of it. A warning only: nothing is blocked.
- On the Brains screen, the month's estimate of each running Brain and the total.
- `archivist costs P [--days N]` with --json, and `archivist costs ceiling P AMOUNT|none`.
- The model the owner chose for filing is also the one that summarises a captured document; docs/model-key.md, the panel's wording and the tests follow.
- Capture of a PDF, a DOCX and a picture through the manager's commands, tried with the stand-in model, since Loop 005 left them untried: fix what a trial shows if it is small, list it if it is not.
- Tests for each layer; pilot tests for the tab at 100 and 80 columns; pictures; docs/commands.md, docs/panel.md, docs/model-key.md, README updated.

## Out of scope
- The provider's real invoice or usage figures: they need an administration key; listed for later.
- Blocking the archivist when a ceiling is passed.
- The conversation with the archivist in the terminal: Loop 008.
- Isolation and hardening; other providers; a system dashboard (memory, calls per hour, errors) beyond what the panel already shows.
- Costs by user of a Brain, unless the usage events already name who caused the call: say what is there.

## Loop contract
Follow the loop described in `LOOP.md` at the repository root: **Mission** → **Discover** → **Plan** → **Build** → **Validate** → **Document** → **Report**. If `LOOP.md` is missing, say so in your report and follow these steps anyway.

For this loop:
- **Discover:** Read which model calls record a usage event today and write the list; read the price table; read how the panel refreshes.
- **Plan:** The engine first (events, the range route, the summary model), then the manager's functions and commands, then the tab.
- **Build:** One commit per layer.
- **Validate:** Run the panel in a real terminal on a throwaway Brain with the stand-in model; take the pictures; try the PDF, the DOCX and the picture.
- **Document:** The documents under docs/ and the README; the piloting session writes STATUS, BACKLOG, the devlog and the report.

## Acceptance criteria
- [ ] Experience: One look at the tab answers « what did this Brain cost me this month, and is that normal ».
- [ ] Experience: The owner never wonders whether the figure is a bill: it says estimate, and says what it leaves out.
- [ ] Experience: A ceiling takes one key and one number.
- [ ] Experience: Choosing a model means that model is used: no surprise line for another model in the table.
- [ ] With the stand-in model, after a note, a file and a web page are captured and one proposal is approved, the Costs tab shows calls of each kind with their tokens; the sums by kind and by model equal the total.
- [ ] A vector call records an event with its tokens and a price; a test shows the total changes when vectors are computed.
- [ ] The route over a range returns the same total as the sum of its days; a day with no call is a zero, not a gap.
- [ ] The ceiling: set, shown, changed, removed, from the tab and by the command; at 80 and 100 percent the tab and the Brains screen say so; nothing is blocked.
- [ ] `archivist costs` prints the same figures as the tab, and --json one document.
- [ ] A captured file is summarised with the model chosen for filing; a test proves it by changing the model.
- [ ] Everywhere a cost shows, the word « estimate » shows with it.
- [ ] A PDF, a DOCX and a picture were given to `archivist capture file` with the stand-in model, and the run says what each became.
- [ ] At 80 columns the tab is readable and `?` lists its keys.
- [ ] The default test command passes offline with no key; the count before and after is said; the CI on GitHub is read after the push.
- [ ] One real run by the piloting session with a real key: a few items filed and one file captured, the tab's estimate written down next to the tokens the provider's answers reported.
- [ ] Nothing private in the files: tools/check_public.py passes.
- [ ] Real use: the real commands run in a terminal, as a user would type them (not only through tests that call the code directly), with screenshots or transcripts in the devlog; what is handed to the user to use (a link, a command, a password) is tried exactly as it is written to them; if that cannot run here, the check is `not_run`, carried over and named in the summary.
- [ ] This mission is saved as `loops/007-mission.md` and the report as `loops/007-report.json`.
- [ ] The project documents listed in `LOOP.md` and their diagrams are updated wherever this loop changed what they describe.
- [ ] If the devlog standard is on: `devlog/loop-007.html` tells this loop and is linked from `devlog/index.html`.

## Risks and unknowns
- A cost shown with false precision misleads: round sensibly, say estimate, show calls with no price instead of hiding them.
- The price table in the code goes stale: show the date it was read and where it lives.
- Summing events on each refresh of the panel could be slow on a large Brain: one query per range, not one per day; measure on 10,000 events.
- Changing the summary model changes what a captured document's summary reads like and costs: say it in the devlog and keep the fallback when the chosen model fails.
- Vectors are computed in the background: record the event where the call is made, never twice.

## Honest reporting
The honest reporting rules in `LOOP.md` apply: a test is `passed` only if you ran it and saw it pass; anything not executed is `not_run`. Only the user accepts a loop.

## Report
Write `loops/007-report.json` (format in `LOOP.md`), starting from these values, then give the user a short summary. Do not add a status or acceptance field.

```json
{
  "schemaVersion": "loop0.report/1",
  "projectId": "archivist",
  "loopId": "loop-007"
}
```
