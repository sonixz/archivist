# Product · Archivist

What Archivist does and for whom. Why it exists and what it refuses are in [VISION.md](VISION.md);
how it is built is in [ARCHITECTURE.md](ARCHITECTURE.md).

## The problem

A person who works with several agents explains the same things to each of them, and what one
session learns is lost to the next. Notes that agents write for themselves pile up without order,
and nobody knows afterwards who wrote what, or whether it is still true.

## Who uses it

| Who | What they do |
|---|---|
| **The owner** of a machine | opens the manager, creates projects (one Brain each) and the users of each Brain, approves or rejects proposals, starts and stops Brains; undoes and backs up through the API |
| **An agent**, through MCP | reads (overview, search, an item, its neighbours) and proposes an item or a change, with a reason |
| **The archivist**, inside the engine | files each accepted proposal: a place, themes, links, a receipt |

## What it gives

- **One store** in one folder: items, places (projects, areas, resources), links, themes, typed
  items, the kept originals of documents. Search by words, and by meaning once a model key is set.
- **One door**: twelve MCP tools that read, two that propose. A client has a token and a level
  (`read`, `propose_items`, `propose_changes`); the owner approves what a client proposes, unless
  that client was marked trusted.
- **A receipt for every proposal** and a journal of every change, by author, with restore points
  and a rewind for one author or for all.
- **A manager in the terminal**: `archivist` opens a control panel that shows what runs, on
  which port, whether the archivist can file and what waits for the owner; projects, Brains and
  users are created there, with the keyboard. A Brain gets its model key there, and one reads what
  it holds (places by kind, items, Inbox, search) and manages its backups. The same actions exist as plain commands for
  scripts.
- **Capture by the owner**: a note, a file, a folder or a web address given in the panel or by a
  command becomes an item that the archivist files at once, with no approval; the journal names
  the owner. A document's item is a summary; its whole text is searchable and the original kept.
- **A conversation with the archivist**: ask a Brain a question in the panel (`q`) or by
  `archivist ask` and `archivist chat`; the answer is written from what the Brain holds, names
  the items it rests on, and says when the Brain holds nothing on the question. It reads and
  never writes; the thread is not kept.
- **What the agents did**: each call an agent makes leaves a line that lasts: when, who, which tool, how
  long, accepted, refused (and why) or failed. The engine's API gives them by pages and dates, with
  figures by agent, tool, day and hour; the panel's MCP tab shows the latest.
- **What it costs**: every call to the model is counted, and the panel's Costs tab (or
  `archivist costs`) shows an estimate for a day, a week or a month, by kind of use and by model,
  with the average for one item filed. A monthly ceiling warns at 80 and 100 percent; it blocks
  nothing. It is an estimate from a price table kept in the code, never an invoice.
- **Nothing lost without a model**: with no key an item is still created and waits in the Inbox.
- **Backups** checked after they are made, with rotation, restore and export.

## The journey

```mermaid
flowchart LR
  need["An agent learned something worth keeping"] --> propose["It proposes an item over MCP, with a reason"]
  propose --> gate{"Is the client trusted?"}
  gate -- no --> owner["The owner approves or rejects"]
  gate -- yes --> file
  owner -- approves --> file["The archivist files it: place, themes, links"]
  file --> receipt["The agent reads its receipt"]
  receipt --> later["Another agent, later, finds it by search"]
```

*Scope: one proposed item, from the need to its reuse. Last reviewed: 2026-11-30.*

The diagram shows why a proposal is not a write: between what an agent says and what the store
holds, there is a decision (the owner's, or the trust the owner gave that client) and then the
archivist's filing. The benefit comes at the last step, with a different agent. Left out: a
proposed change (move, link, trash), which takes the same path; the rejection, which ends with a
receipt too; and the case without a model key, where the item waits in the Inbox.

## Goals that can be checked

| Goal | Today |
|---|---|
| From a clone to a running engine with a client token in five commands | done, with `uv` (Loop 001) |
| From a fresh install to an agent connected without editing a file or typing a token: `archivist`, a project name, a user name, copy the block | done in a real terminal (Loop 003) |
| A Brain gets its model key, shows what it holds and its backups, from the panel alone | done; the key commands were run with the real provider, the key dialog with a stand-in (Loop 004) |
| The owner fills a Brain without an agent: a note, a file, a folder, a web address, each filed by the archivist | done; the commands were run with the real model, the panel's dialog with the stand-in (Loop 005) |
| Several Brains on one machine, each with its own folder, port and users | done, two at once, engines outlive the panel (Loop 003) |
| The whole test suite runs offline, without a model key | done: 376 tests, Python 3.12 and 3.13 (Loop 005) |
| A Brain made by Second Brain GD opens | the schema is the same, checked by checksums; no real Brain was opened yet |
| A real MCP client proposes, and a second one finds the item after a restart | done with Claude Code and Codex (Loop 002) |
| What the engine takes in memory, and what filing one item costs | 50 to 60 MB on a new Brain, 87 MB at the peak with 10,000 synthetic items; about half a cent per item by the engine's own price table (Loop 002) |
| The same knowledge is not filed twice | refused by its title and by the title it was first proposed under; the same content under another title is not seen; a captured file or page is refused by its text, a typed note is not compared |

## What it does not do

- It is **local only**. It is not safe to expose on a network, and it refuses to bind anything
  but a loopback address.
- It has no web interface: the owner manages it in the terminal, or through its API.
- The manager runs every Brain as the same user of one machine: Brains are separate folders and
  processes, not isolated from each other. It never deletes a Brain's data.
- It files with one model provider, with the owner's own key.
- The chat with the archivist, voice memos, the capture of a web page from a browser and the
  background jobs of Second Brain GD did not come over in the first extraction; see
  [BACKLOG.md](BACKLOG.md).

## Assumptions

- The archivist's prompt and receipts are in French, as in the source. Which language they speak
  is the owner's decision.
- One process serves one Brain. Rate limits and the filing queue live in that process.
- A « user » of a Brain is an MCP client: one agent, one token, one level. People with accounts
  do not exist here.
