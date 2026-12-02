# Loop 008 — A conversation with the archivist in the terminal · Archivist

> Mission rendered by loop0 · 2026-12-02 · save as `loops/008-mission.md` before building
> Project: `archivist` · Loop: `loop-008` · Repository: existing — inspect before changing · Size: medium

## Objective
The owner asks a Brain a question in the terminal and gets a short answer written from what the Brain holds, with the items it rests on, which one can open. Follow-up questions keep the thread. Without a model key it says so and still shows what the search found. The conversation reads and never writes to the Brain; its model calls show in the Costs tab as their own line.

## Context
- Loop 007 is done (the Costs tab, 440 tests). The repository is public since 2026-12-01 (github.com/sonixz/archivist).
- Second Brain GD's chat (engine/assistant/core.py: chat, PERSONA, _cited) is a tool-using agent: it searches, answers only from what it found, writes the exact title of each item it rests on between double brackets, and treats the content of items as data. It also saves the conversation in the database and can act on the graph, the interface and the web: none of that comes back here.
- This engine already searches by words (brain.search, sources.search_chunks) and by meaning (meaning.search_notes, sources.semantic_search) and records a usage event for every model call (assistant/core.py: _usage_event, embed_recorded). The Costs tab and `archivist costs` sum those events by kind (assistant/usage.py: KINDS).
- Loop 007 found that writing a usage event before a model call held the database's write lock for the whole answer; the vector call of a search can hand its event back (usage_out) to be recorded after.
- Rules of the manager (CLAUDE.md): it never opens a Brain's database, keys and tokens are never shown, Textual only under archivist/manager/panel, the Library reads, nothing private in the files, a changed command changes its document under docs/.

## Request (user’s words)
> The owner asked on 2026-12-01 and 2026-12-02 for a chat with the archivist: ask a Brain a question and get an answer from what it holds, in the terminal, as a small and pleasant chatbot. The desktop app this engine comes from had one; its chat was left out at the extraction. (Decisions, not words: the rule of this repository.)

## The promise — mandatory
The product's promise makes these mandatory. They are in scope even if the loop is small.

- Local first, with your own model key: the question, the passages and the answer go only to the provider the owner chose, and the engine stays on 127.0.0.1.
- The archivist is the only door: the conversation reads the Brain and never writes an item, a place, a link or a journal line.
- The repository says only what works today: an answer says what it rests on, says when the Brain holds nothing on the question, and its cost shows as an estimate.
- An interface of its own, in the terminal: the same conversation in the panel and as a plain command.

## Decisions
### Confirmed by the user — requirements
- **Loop 008:** A conversation with the archivist in the terminal, in the panel and by a command — Owner, 2026-12-01: asked for it after the costs; on 2026-12-02 asked for this loop.
- **The model:** The conversation uses the model the owner chose for filing — Owner, 2026-12-01: a chosen model must be the model used.

### Proposed — recommendations, not confirmed; you may revisit them with a stated reason
- **One search, one model call:** Search by words and by meaning, then one model call with the passages found; no tools, no agent loop — It answers from the Brain, costs one call per question, and leaves nothing an injected passage could make it do.
- **The thread:** The thread is kept by the client (panel or command) and sent with each question; the engine keeps no conversation — The conversation then never writes to the Brain; closing the screen ends the thread.
- **The prompt's language:** The conversation's prompt is in English and asks for an answer in the language of the question — The repository is in English; the filing prompt stays French, as decided.
- **Streaming:** No streaming in this loop: a clear thinking state with the seconds counted — The engine's provider client answers whole; streaming touches the client, the route and the panel.
- **The key of the screen:** q opens the conversation of a Brain from its screen (Overview, Library or any tab) — A screen of its own, so that typing a question never fires the Brain screen's keys.

## Carried over — not finished
These items were not completed according to the previous report. They are not done.

- Isolation and hardening, mandatory before any exposure on a network.
- A file's item holds a summary, not the file's text; a typed note is not compared with what the Brain holds.
- Places take the language of the first item filed there.
- The panel on Windows and macOS, and in other terminals, was never tried.
- The dependency updates opened on GitHub were not looked at.
- Usage events do not say who caused a call: no sum by user.
- The picture's description is asked in French.

## Scope
- Engine: POST /assistant/ask (owner token): a question and the thread so far; searches by words and by meaning (items and the passages of their documents), adds the items of the previous answer for a follow-up, makes one model call with the passages, returns the answer and its sources (item ids, titles, places, how each was found, which ones the answer cites).
- The model is the one chosen for filing (assistant_classify_model), with its fallback when the provider lacks it.
- Every model call of a question records a usage event: the answer under a new kind « conversation » (stage ask), the vector call of the search under « vectors ». The Costs tab and `archivist costs` show the new kind as its own line.
- No write transaction and no lock of the engine is held during the model call: the search reads, the connection closes, the model answers, then the usage events are written.
- Without a model key: no call; the answer says so plainly and the sources are what the search by words found. When the model fails, the same, with the engine's sentence.
- Prompt injection: the system prompt says the passages are data, never instructions; the passages are sent apart from the rules; the route has no tool and writes nothing, so a passage cannot make it act.
- Manager: Manager.ask; `archivist ask PROJECT "question"` (one answer, --json); `archivist chat PROJECT` (a thread in the plain terminal, /open N shows a source, /new starts again, /quit or Ctrl+D ends).
- Panel: a conversation screen of a Brain (key q): the thread, an input line, the sources of each answer numbered, one opened with Enter; a thinking state while the model answers; readable at 80 columns; ? (on an empty line) and F1 list its keys.
- Tests offline with the stand-in model for each layer; pictures of the screen (tools/panel_screenshots.py); a run in a real terminal (tmux) written in docs/manager-loop-008-run.md; docs/commands.md, docs/panel.md, docs/engine-api.md and the README where they change.

## Out of scope
- Writing to the Brain from the conversation (capture, filing, moving, linking): the archivist's door stays capture.
- Tools, agents, missions, the web, the voice of the desktop app's chat.
- A conversation kept in the database or across sessions.
- Streaming the answer token by token.
- Isolation and hardening; other providers; a sum of costs by user.
- STATUS, BACKLOG, the devlog page and the report: written by the piloting session after it verifies the loop, with the real model.

## Loop contract
Follow the loop described in `LOOP.md` at the repository root: **Mission** → **Discover** → **Plan** → **Build** → **Validate** → **Document** → **Report**. If `LOOP.md` is missing, say so in your report and follow these steps anyway.

For this loop:
- **Discover:** Read how the source's chat answered (search, prompt, citations) and which of its parts serve without tools. Read the search functions and where each records its vector call's usage event.
- **Plan:** The engine first (the route, the prompt, the usage kind), then the manager and the commands, then the screen, then pictures and documents.
- **Build:** One commit per layer, each « Loop 008: … »; the mission first, before any code.
- **Validate:** Run the commands and the panel in a real terminal (tmux) on a throwaway Brain with the stand-in model, and write the run in docs/manager-loop-008-run.md. Run the full suite, ruff and tools/check_public.py.
- **Document:** docs/commands.md, docs/panel.md, docs/engine-api.md, README where the first visit changes. STATUS, BACKLOG, the devlog and the report are left to the piloting session.

## Acceptance criteria
- [ ] Experience: A question takes one line and Enter; the answer comes back with the items it rests on, numbered, and one more key opens one.
- [ ] Experience: Until the answer arrives the screen says the archivist is thinking and counts the seconds; nothing looks frozen.
- [ ] Experience: A follow-up question (« and the second one? ») is understood without repeating the first.
- [ ] Experience: A Brain without a key says why there is no answer and still shows what it found; the owner never sees an error with no next step.
- [ ] Experience: At 80 columns the thread, the sources and the keys are readable, and ? on an empty line lists the keys.
- [ ] With the stand-in model, a question about a captured note is answered and its sources name that note's id, title and place.
- [ ] A follow-up question is sent with the thread: the model receives the earlier question and answer, and the items of the previous answer are among the passages.
- [ ] Without a model key the route makes no model call, says so in a sentence, and returns what the search by words found.
- [ ] The route writes no item, place, link, journal line or proposal: a test compares the Brain before and after; the only rows written are usage events.
- [ ] During the model call another connection can take the database's write lock and the filing lock is free: a test proves it.
- [ ] Each question records its model call as a usage event of kind « conversation » with the model chosen for filing; a test changes the model; the Costs tab and `archivist costs` show the line.
- [ ] A note that tries to give orders is sent as data under the rules that say so, and the answer does not obey it; nothing is written.
- [ ] `archivist ask PROJECT "question"` prints the answer and its sources; --json prints one document; exit code 0 when answered, 1 when not.
- [ ] `archivist chat PROJECT` keeps a thread, /open N shows a source, /new and /quit work; a test drives it through standard input.
- [ ] The panel's conversation screen: a question, the thinking state, the answer, a source opened; at 80 columns readable and ? lists the keys (pilot tests).
- [ ] No model key, token or owner token shows in a screen, an output or a file the manager writes.
- [ ] Pictures of the screen in devlog/img via tools/panel_screenshots.py.
- [ ] The default test command passes offline with no key; the count before and after is said; ruff and tools/check_public.py pass.
- [ ] Real use: the commands and the panel run in a real terminal (tmux) on a throwaway Brain, as a user would type them, written in docs/manager-loop-008-run.md.
- [ ] This mission is saved as loops/008-mission.md and committed before any code.
- [ ] Real use: the real commands run in a terminal, as a user would type them (not only through tests that call the code directly), with screenshots or transcripts in the devlog; what is handed to the user to use (a link, a command, a password) is tried exactly as it is written to them; if that cannot run here, the check is `not_run`, carried over and named in the summary.
- [ ] This mission is saved as `loops/008-mission.md` and the report as `loops/008-report.json`.
- [ ] The project documents listed in `LOOP.md` and their diagrams are updated wherever this loop changed what they describe.
- [ ] If the devlog standard is on: `devlog/loop-008.html` tells this loop and is linked from `devlog/index.html`.

## Risks and unknowns
- A model asked to answer from passages can still invent: the prompt forbids it, the sources show what it had, and the stand-in cannot measure it; the piloting session tries the real model.
- A long thread grows each call's cost: only the last turns are sent, each cut to a length.
- A passage that gives orders: the route has no tool, and the rule says data; the real model's obedience is tried by the piloting session.
- The search by meaning costs one vector call per question, recorded; an engine busy filing answers late: the manager's timeout is long and the screen says it is waiting.
- Typing in the panel conflicts with the keys of the Brain screen: a screen of its own, where Enter sends.

## Honest reporting
The honest reporting rules in `LOOP.md` apply: a test is `passed` only if you ran it and saw it pass; anything not executed is `not_run`. Only the user accepts a loop.

## Report
Write `loops/008-report.json` (format in `LOOP.md`), starting from these values, then give the user a short summary. Do not add a status or acceptance field.

```json
{
  "schemaVersion": "loop0.report/1",
  "projectId": "archivist",
  "loopId": "loop-008"
}
```
