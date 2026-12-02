# Loop 006 — Ready to be public: a repository a stranger can read, and a front page · Archivist

> Mission rendered by loop0 · 2026-12-01 · save as `loops/006-mission.md` before building
> Project: `archivist` · Loop: `loop-006` · Repository: existing — inspect before changing · Size: medium

## Objective
Someone who has never heard of Archivist lands on the repository or on its front page and understands in a minute what it is, sees it, and can start it. Nothing in the files speaks of what is not public: the owner's spoken words, a commercial service, the paths of one machine. The repository is not made public by this loop: it is made ready, and the owner opens it.

## Context
- After Loop 005 the product works locally: the engine, the manager in the terminal, capture. 376 tests; the CI on GitHub passes on Python 3.12 and 3.13 since 8d06afc. The repository is private.
- An audit on 2026-12-01 found no secret in the files or the history (only made-up test tokens), one author with a no-reply address, no e-mail address. It found: the owner's words quoted in French in STATUS, VISION, BACKLOG, the devlog and the missions; mentions of a future commercial service, of another site's dashboard and of a cloud vendor; paths of the build machine in missions, reports and one transcript; ids of notes in the owner's private knowledge base in loops/001-mission.md.
- On GitHub the repository has no description and no topics. The README is 458 lines and mixes a first visit with reference. There is no SECURITY.md. CONTRIBUTING is 29 lines. The devlog is HTML and does not render when browsing GitHub. The licence file says MIT; the owner has not confirmed it in words.
- The devlog pages have a style of their own (warm paper, a green accent, light and dark): the front page belongs to the same family.
- A new history means the public repository starts from one commit; the present history stays in the private repository. Loop files, reports and devlog entries of Loops 001 to 005 stay as documents, cleaned.

## Request (user’s words)
> The owner asked on 2026-12-01 to prepare the repository for being made public and to think of an index page that can be published as a site, a showcase. Asked what to do with their quoted words, the owner chose to have them removed; asked about the history, the owner chose a new history for the public repository. (The owner's words are not quoted in this repository any more: that is one of the decisions of this loop.)

## The promise — mandatory
The product's promise makes these mandatory. They are in scope even if the loop is small.

- The repository says only what works today: the front page and the README claim nothing that STATUS does not back, and say plainly that it is local only and not safe on a network.
- Open source, complete, self-hostable: a stranger can clone, start and connect an agent from the README alone.
- Nothing is announced: no commercial product, no price, no hosted service, no date, in any file.

## Decisions
### Confirmed by the user — requirements
- **Going public:** Prepare the repository and a front page; the owner opens it — Owner, 2026-12-01.
- **The owner's words:** Removed everywhere; decisions stay, in English, dated — Owner, 2026-12-01, asked by the session.
- **History:** The public repository starts from a new history; the present one stays private — Owner, 2026-12-01, asked by the session.

### Proposed — recommendations, not confirmed; you may revisit them with a stated reason
- **Where the front page lives:** index.html at the root, served with the devlog as a static site from the repository — No build step, no workflow; the owner chooses the host on the day.
- **Licence:** MIT, as the file says — Inherited from the source; the owner confirms before opening.
- **Order:** This loop before isolation and hardening — The owner asked for it now; publishing source exposes no engine.

## Carried over — not finished
These items were not completed according to the previous report. They are not done.

- Isolation and hardening, mandatory before any exposure on a network: the model call off the event loop, the redirect check of the web fetch, the paths a capture may read, tokens, Brains kept apart.
- A file's item holds a summary, not the file's text; a typed note is not compared with what the Brain holds.
- The capture dialog and the key dialog of the panel with the real provider; other terminals.
- The dependency updates opened on GitHub were not looked at.
- The owner's: accept Loops 003, 004 and 005.

## Scope
- Remove the owner's quoted words everywhere (STATUS, VISION, BACKLOG, PRODUCT, devlog pages, missions, reports): each becomes the decision in plain English, dated, attributed to « the owner ».
- Remove or generalise what is not public: mentions of a commercial service beyond the one rule that none is built here, the other site's dashboard, the cloud vendor's name, the build machine's paths, the ids of private notes, the owner's test folder.
- README for a first visit: what it is, a picture, does it work today, local only, quick start, connect an agent, where to read more; under about 200 lines. The reference moves to docs/ (commands, the panel's screens and keys, configuration, the engine's API by hand, the MCP tools).
- SECURITY.md (local only, what is known to be weak, how to report privately), CONTRIBUTING.md worth the name (set up, tests, rules of the code, how a change is proposed), a docs/README.md that says what each document is.
- A front page, index.html at the root, publishable as a static site with the devlog: what Archivist is, how it works in three steps, real screens of the panel, the commands, what it is not, the quick start, links to the repository, the documents and the devlog. Light and dark, readable on a phone, no script needed to read it, no outside font or tracker.
- A text for the GitHub description and topics, and a short checklist for the day of opening (new history, description, Pages, the licence line), in docs/going-public.md.
- A test or a script that fails if a tracked file holds a path of the build machine, a quoted French sentence of the owner, or a key-shaped string.

## Out of scope
- Making the repository public, enabling a site, rewriting the history: the owner's acts, on the day they choose.
- Isolation and hardening: the next loop. Publishing the source exposes no engine; the README and SECURITY.md say the engine must not be exposed.
- A logo, a domain name, a package on an index, releases and version tags.
- Translating the archivist's prompt and receipts.
- Any change to the engine or the manager's behaviour.

## Loop contract
Follow the loop described in `LOOP.md` at the repository root: **Mission** → **Discover** → **Plan** → **Build** → **Validate** → **Document** → **Report**. If `LOOP.md` is missing, say so in your report and follow these steps anyway.

For this loop:
- **Discover:** Search the tracked files for everything the audit names; list each file and what it holds before changing any.
- **Plan:** Clean first, then the documents, then the front page.
- **Build:** One commit per part: the cleaning and its check, the README and docs, SECURITY and CONTRIBUTING, the front page.
- **Validate:** Follow the README on a clean clone; open the front page in a real browser at two widths in light and dark and take pictures; run the link test.
- **Document:** STATUS, BACKLOG, the devlog entry, the report.

## Acceptance criteria
- [ ] Experience: In one minute on the front page a stranger can say what Archivist does and what it does not do yet.
- [ ] Experience: The first screen shows the thing itself, not a slogan: the panel, the archivist's sentence.
- [ ] Experience: The tone is modest: what works, what was not checked, no superlative.
- [ ] Experience: From the README, the first command that does something is no more than one screen away.
- [ ] A search of the tracked files finds no quoted words of the owner, no path of the build machine, no name of the owner's test folder, no id of a private note, no cloud vendor's name, and no mention of a commercial service except the rule in VISION that none is built here.
- [ ] The check script passes and is part of the default test command or of CI.
- [ ] Following the new README alone on a clean clone gives a running Brain and a connected agent block; every command of the README was run as written.
- [ ] Every link of README, docs/README.md and the front page resolves to a file of the repository; a test walks them.
- [ ] The front page opens from the file system and from a static server, reads well at 390 and 1280 pixels wide in light and dark, and every picture it shows is a real screen from devlog/img with a text alternative.
- [ ] The front page and the README agree with STATUS: test count, Python versions, what is not done.
- [ ] SECURITY.md lists the weaknesses that ARCHITECTURE lists and gives a private way to report.
- [ ] docs/going-public.md gives the description, the topics and the steps of the day of opening.
- [ ] The test suite still passes; the count before and after is said; the CI on GitHub is read after the push.
- [ ] The repository is still private at the end of the loop.
- [ ] Real use: the real commands run in a terminal, as a user would type them (not only through tests that call the code directly), with screenshots or transcripts in the devlog; what is handed to the user to use (a link, a command, a password) is tried exactly as it is written to them; if that cannot run here, the check is `not_run`, carried over and named in the summary.
- [ ] This mission is saved as `loops/006-mission.md` and the report as `loops/006-report.json`.
- [ ] The project documents listed in `LOOP.md` and their diagrams are updated wherever this loop changed what they describe.
- [ ] If the devlog standard is on: `devlog/loop-006.html` tells this loop and is linked from `devlog/index.html`.

## Risks and unknowns
- A cleaned file with a dirty history: the history is not rewritten here, so the day-of-opening checklist must make the new history impossible to forget.
- Rewriting past missions and reports changes records: say at the top of loops/ that they were cleaned for publication on this date, and change wording only, never results.
- A front page that promises more than STATUS: every claim is checked against it.
- Moving reference out of the README breaks links from the devlog and the documents: a test walks the links.
- Pictures show paths and pids of the build machine: look at each picture used on the front page.

## Honest reporting
The honest reporting rules in `LOOP.md` apply: a test is `passed` only if you ran it and saw it pass; anything not executed is `not_run`. Only the user accepts a loop.

## Report
Write `loops/006-report.json` (format in `LOOP.md`), starting from these values, then give the user a short summary. Do not add a status or acceptance field.

```json
{
  "schemaVersion": "loop0.report/1",
  "projectId": "archivist",
  "loopId": "loop-006"
}
```
