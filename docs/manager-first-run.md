# The manager's first run: the panel in a real terminal

The control panel started and used as the README says, on 2026-11-30, from a fresh clone at commit
`3366219`, on Linux (WSL2, uv 0.12.9; uv chose Python 3.13.15 for the clone's `.venv`). The panel ran in a
real terminal emulator (tmux 3.4, `TERM=xterm-256color`, 100 columns by 30 lines) and was driven by key
presses sent to that terminal, not by the tests' pilot; each block below is the text of the terminal's screen at
that moment (`tmux capture-pane`), blank runs shortened. A small script pressed the keys, waited for the screen
and made the MCP calls an agent would make, with the token it read on the screen.

What is replaced in the captures: the user's token by `sbmcp_<hidden>`, the temporary folder by `<tmp>` (it is
long, which is why some paths wrap). Before each capture was written, it was searched for the two engines' owner
tokens (read from their private files by the script, never printed): none was found in any of the 30
screens.

Not shown here because the pictures are colour: `devlog/img/loop-003-*.png` (taken from the same application by
`tools/panel_screenshots.py`).

## The shell

An empty environment and a home folder of its own, so that the default data home
(`~/.local/share/archivist`) is a new, empty place and nothing of the developer's shell is on any path. The
stand-in model is on, as the README's model section describes for trying the filing without a key:

```console
$ env -i HOME=<tmp>/home PATH=<folder of uv>:/usr/bin:/bin UV_CACHE_DIR=<uv's cache> LANG=C.UTF-8 TERM=xterm-256color ARCHIVIST_ASSISTANT_PROVIDER=fake bash --noprofile --norc
$ git clone <the repository> <tmp>/clone && cd <tmp>/clone
$ uv sync --locked
```

Before the panel, the plain command on an empty home, and the bare command where no terminal is attached:

```console
$ uv run archivist status
Archivist 0.1.0 · home <tmp>/home/.local/share/archivist · local only (127.0.0.1)
Model: the stand-in model (ARCHIVIST_ASSISTANT_PROVIDER=fake): no key, no outside call
No project yet: archivist projects create <name>
[exit 0]
```

```console
$ uv run archivist < /dev/null
archivist: the control panel needs a terminal (this is a pipe or a file); use the plain commands instead: archivist status, archivist projects list (archivist --help lists them)
[exit 2]
```

## `uv run archivist`: the empty panel

```text
 Archivist 0.1.0 · Brains                                                    local only · 127.0.0.1

 ╭─────────────────────╮ ╭──────────────────────╮ ╭──────────────────────╮ ╭──────────────────────╮
 │ System              │ │ Ports                │ │ Archivist            │ │ Waiting for you      │
 │ no Brain yet        │ │ none listening       │ │ can file             │ │ nothing waits        │
 │ 127.0.0.1 only      │ │ start a Brain        │ │ stand-in model       │ │                      │
 ╰─────────────────────╯ ╰──────────────────────╯ ╰──────────────────────╯ ╰──────────────────────╯


   No project yet.

   A project is a Brain: its own data folder under the home, its own engine, its own port on
   127.0.0.1.

   Press n to create your first one: it asks for a name, nothing else.


 n New project  e Environment  q Quit  ^t Theme
```

## `n`, « Research », Enter; `n`, « Family recipes », Enter

The dialog asks for a name and nothing else:

```text
 Archivist 0.1.0 · Brains                                                    local only · 127.0.0.1

 ╭─────────────────────╮ ╭──────────────────────╮ ╭──────────────────────╮ ╭──────────────────────╮
 │ System              │ │ Ports                │ │ Archivist            │ │ Waiting for you      │
 │ no Brain yet        │ │ none listening       │ │ can file             │ │ nothing waits        │
 │ 127.0.0.1 only      │ │ start a Brain        │ │ stand-in model       │ │                      │
 ╰─────────────────────╯ ╰──────────────────────╯ ╰──────────────────────╯ ╰──────────────────────╯

            ╭──────────────────────────────────────────────────────────────────────────╮
   No projec│                                                                          │
            │  New project                                                             │
   A project│                                                                          │t on
   127.0.0.1│  A project is a Brain with its own folder, engine and port.              │
            │  Its name:                                                               │
   Press n t│                                                                          │
            │  ▊▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▎  │
            │  ▊  for example: Research                                             ▎  │
            │  ▊▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▎  │
            │                                                                          │
            │                                                                          │
            ╰──────────────────────────────────────────────────────────────────────────╯


 ⏎ Confirm  esc Cancel
```

A few seconds later both Brains run, each on its own port, in its own folder:

```text
 Archivist 0.1.0 · Brains                                                    local only · 127.0.0.1

 ╭─────────────────────╮ ╭──────────────────────╮ ╭──────────────────────╮ ╭──────────────────────╮
 │ System              │ │ Ports                │ │ Archivist            │ │ Waiting for you      │
 │ 2 of 2 Brains up    │ │ 8765, 8766           │ │ can file             │ │ nothing waits        │
 │ 127.0.0.1 only      │ │ one per Brain        │ │ stand-in model       │ │                      │
 ╰─────────────────────╯ ╰──────────────────────╯ ╰──────────────────────╯ ╰──────────────────────╯

 Brain                 State        Address          Items   Inbox   Waiting   Memory     Up
 Research              ● running    127.0.0.1:8765   0       0       0         59.3 MB    8 s
 Family recipes        ● running    127.0.0.1:8766   0       0       0         52.4 MB    7 s


 ──────────────────────────────────────────────────────────────────────────────────────────────────
  Family recipes · data in
  <tmp>/h
  ome/.local/share/archivist/brains/family-recipes
 ⏎ Open  n New project  x Stop  r Remove from list  e Environment  q Quit  ^t Theme
```

## `e`: the environment

```text
 Archivist 0.1.0 · Environment                                               local only · 127.0.0.1

 Python               3.13.15
 Python executable
 <tmp>/clo
 ne/.venv/bin/python
 Virtual environment
 <tmp>/clo
 ne/.venv
 Archivist            0.1.0  (interface: Textual 8.2.8)
 System               Linux 6.6.87.2-microsoft-standard-WSL2 (x86_64)
 Home
 <tmp>/hom
 e/.local/share/archivist  (722 KB on disk)
 List of projects
 <tmp>/hom
 e/.local/share/archivist/manager/projects.json
 Owner tokens         one per running engine, in a file only you can read; never shown here
 Address              127.0.0.1 only: every Brain answers this computer, nothing else
 Model key            not needed: the stand-in model is on (ARCHIVIST_ASSISTANT_PROVIDER=fake)
                      never shown here · a key saved in one Brain: see its Archivist tab


 Ports
  Port     Address      Brain                         State         Listening
  8765     127.0.0.1    Research                      ● running     yes
  8766     127.0.0.1    Family recipes                ● running     yes
 Engines keep running when this panel closes: agents still reach their Brains. `archivist status`
 lists them without the panel.
 esc Back  ^t Theme
```

## Escape, Up, Enter: inside Research; `4`, `n`: a user

```text
 Archivist 0.1.0 · Research                      ● running · 127.0.0.1:8765 · pid 2728172 · 59.3 MB
 Overview  Archivist  MCP  Access  Journal
╸━━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 ╭────────────────╮ ╭─────────────────╮ ╭────────────────╮ ╭─────────────────╮ ╭─────────────────╮
 │ 0 items        │ │ 0 in the Inbox  │ │ 2 places       │ │ 4 links         │ │ 0 waiting       │
 ╰────────────────╯ ╰─────────────────╯ ╰────────────────╯ ╰─────────────────╯ ╰─────────────────╯

 Places                                   Latest items
  Place                Kind      Items     Title                         Place        Changed
  Getting started      resource  0
  Inbox                inbox     0


                                          Inbox: empty, everything is filed
                                           Title                         Type         Changed


 esc Back  1-5 Tabs  x Stop  ^t Theme
```

```text
 Archivist 0.1.0 · Research                      ● running · 127.0.0.1:8765 · pid 2728172 · 59.8 MB
 Overview  Archivist  MCP  Access  Journal
━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
            ╭──────────────────────────────────────────────────────────────────────────╮
 0 users of │                                                                          │
 No user yet│  New user                                                                │
  User      │                                                                          │
            │  A user is an agent that connects to this Brain over MCP, with its own   │
            │  token.                                                                  │
            │  Its name (the agent it is for), then Enter:                             │
            │                                                                          │
            │  ▊▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▎  │
            │  ▊  for example: research agent                                       ▎  │
            │  ▊▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▎  │
            │                                                                          │
            │  What it may do (↑ ↓, then Enter to create):                             │
            │  ▊▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▎  │
            │  ▊ reads  (read)                                                      ▎  │
            │  ▊ reads, proposes items  (propose_items)                             ▎  │
            │  ▊ reads, proposes items and changes  (propose_changes)               ▎  │
            │  ▊▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▎  │
            │                                                                          │
            │  Its proposals wait for your approval. « Trusted » is set afterwards,    │
            │  from the list.                                                          │
            │                                                                          │
            ╰──────────────────────────────────────────────────────────────────────────╯
 A user is an MCP client: one agent, one token, one level. « Trusted » means its proposals are
 filed without waiting for your approval. Tokens are shown once, when the user is created; revoking
 refuses the token at once.
 esc Cancel
```

« Coding agent », Enter, then Enter on the level offered first. The token appears once, in the block to copy (it
is on one line of the terminal, hidden here):

```text
 Archivist 0.1.0 · Research                      ● running · 127.0.0.1:8765 · pid 2728172 · 59.8 MB
 O╭──────────────────────────────────────────────────────────────────────────────────────────────╮
━━│                                                                                              │━━
  │  User « Coding agent » created in Research                                                   │
 1│                                                                                              │
  │  It reads, proposes items; its proposals wait for your approval.                             │
  │  Its token is shown once, here. Put this block in the agent's MCP configuration:             │
  │                                                                                              │
  │  ╭────────────────────────────────────────────────────────────────────────────────────────╮  │
  │  │ {                                                                                      │  │
  │  │   "mcpServers": {                                                                      │  │
  │  │     "archivist-research": {                                                            │  │
  │  │       "type": "http",                                                                  │  │
  │  │       "url": "http://127.0.0.1:8765/mcp",                                              │  │
  │  │       "headers": {                                                                     │  │
  │  │         "Authorization": "Bearer sbmcp_<hidden>"    │  │
  │  │       }                                                                                │  │
  │  │     }                                                                                  │  │
  │  │   }                                                                                    │  │
  │  │ }                                                                                      │  │
  │  ╰────────────────────────────────────────────────────────────────────────────────────────╯  │
  │                                                                                              │
  │  The key names differ from one agent to another; the address and the Authorization header    │
  │  do not. A file that holds this token is a secret. The panel keeps it nowhere: once this     │
  │  window is closed, a lost token is replaced by revoking the user and creating another.       │
  │                                                                                              │
 A╰──────────────────────────────────────────────────────────────────────────────────────────────╯
 filed without waiting for your approval. Tokens are shown once, when the user is created; revoking
 refuses the token at once.
 c Copy the block  t Copy the token only  ⏎ Done, I copied it  esc Close
```

With the address and the token read on that screen, an MCP `tools/list` call (plain HTTP, as an agent makes it)
answered HTTP 200 with 13 tools: overview, search, get_item, list_places, list_items, neighbours, path, recent, inbox, item_types, table, my_proposals, propose_item.

Enter closes the window; the user is in the list and the token is nowhere on the screen:

```text
 Archivist 0.1.0 · Research                      ● running · 127.0.0.1:8765 · pid 2728172 · 59.9 MB
 Overview  Archivist  MCP  Access  Journal
━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 1 user of this Brain · address to give them: http://127.0.0.1:8765/mcp
  User                    May                               Trusted   Calls   Last seen
  Coding agent            reads, proposes items             no        0       never


 A user is an MCP client: one agent, one token, one level. « Trusted » means its proposals are
 filed without waiting for your approval. Tokens are shown once, when the user is created; revoking
 refuses the token at once.
 esc Back  1-5 Tabs  n New user  t Trusted  l Level  v Revoke  x Stop  ^t Theme
```

## A proposal arrives while the panel is open

The agent calls `propose_item` (« Release checklist »); the engine answers
`pending`: « waiting for the user's approval in the app (proposal <id>); check later with my_proposals ». Nothing was pressed: at
the next refresh the key `p Proposals` appears at the bottom of the screen.

```text
 Archivist 0.1.0 · Research                      ● running · 127.0.0.1:8765 · pid 2728172 · 59.9 MB
 Overview  Archivist  MCP  Access  Journal
━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 1 user of this Brain · address to give them: http://127.0.0.1:8765/mcp
  User                    May                               Trusted   Calls   Last seen
  Coding agent            reads, proposes items             no        1       20:49:17


 A user is an MCP client: one agent, one token, one level. « Trusted » means its proposals are
 filed without waiting for your approval. Tokens are shown once, when the user is created; revoking
 refuses the token at once.
 esc Back  1-5 Tabs  n New user  t Trusted  l Level  v Revoke  p Proposals  x Stop  ^t Theme
```

`p`:

```text
 Archivist 0.1.0 · Research · Proposals                                       ● running · 127.0.0.1

 1 proposal waits for your approval. Approving creates the item and the archivist files it;
 rejecting creates nothing.
  When        From                What                                Why
  20:49:17    Coding agent        + « Release checklist » → Engineer  the owner asked for it at


 ──────────────────────────────────────────────────────────────────────────────────────────────────
  Coding agent proposes: + « Release checklist » → Engineering
  Why: the owner asked for it at the end of the session
  Text: Run the tests, read the diff, write the notes, tag.


 ──────────────────────────────────────────────────────────────────────────────────────────────────
  What you decide here appears below with its receipt.
 esc Back  a Approve  r Reject  ^t Theme
```

`a` approves it. The item is created, the archivist files it, and the receipt says where it went (the archivist's
receipts are in French for now):

```text
 Archivist 0.1.0 · Research · Proposals                                       ● running · 127.0.0.1

 Nothing waits. A proposal from a user that is not trusted appears here by itself.
  When        From                What                                Why


 ──────────────────────────────────────────────────────────────────────────────────────────────────


 ──────────────────────────────────────────────────────────────────────────────────────────────────
  applied: + « Release checklist » → Engineering
     Receipt: « Release checklist » classé dans Ressources › Release. Nouvelle place créée.

 esc Back  ^t Theme
```

## Escape, then the other tabs: `3` MCP, `2` Archivist, `5` Journal, `1` Overview

```text
 Archivist 0.1.0 · Research                      ● running · 127.0.0.1:8765 · pid 2728172 · 62.4 MB
 Overview  Archivist  MCP  Access  Journal
━━━━━━━━━━━━━━━━━━━━━━╺━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 Address for an agent    http://127.0.0.1:8765/mcp   (POST, JSON; this computer only)
 Each agent needs        its own token: create a user in the Access tab (key 4, then n)
 Seen in the last 5 min  Coding agent
 Calls under way         none
 Kept                    1 of the last 50 calls


 Latest calls, newest first (refreshed while you watch)
  When        User                  Tool                Took       Result    Answer
  20:49:17    Coding agent          propose_item        0 ms       ok        159 B


 The engine keeps the last fifty calls in memory only: nothing is written to disk, and stopping the
 Brain empties this list.
 esc Back  1-5 Tabs  x Stop  ^t Theme
```

```text
 Archivist 0.1.0 · Research                      ● running · 127.0.0.1:8765 · pid 2728172 · 62.4 MB
 Overview  Archivist  MCP  Access  Journal
━━━━━━━━━━━━╸━━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 Model                   set: the stand-in model (no key, no outside call)
 Files with              the stand-in: no model is called
 Right now               idle · last: « Release checklist » classé dans Ressources › Release. No…
 Waiting                 0 proposals for your approval · 0 items in the Inbox
 Today (2026-12-01 UTC)  1 model call · 100 + 20 tokens · estimated cost $0.0000
                         an estimate from the engine's own price table, not an invoice


 Latest filings and their receipts
  When        From            Outcome    What                        Receipt
  20:49:19    Coding agent    applied    + « Release checklist » →   « Release checklist » classé


 ──────────────────────────────────────────────────────────────────────────────────────────────────
  + « Release checklist » → Engineering
  Receipt: « Release checklist » classé dans Ressources › Release. Nouvelle place créée.

 esc Back  1-5 Tabs  x Stop  ^t Theme
```

```text
 Archivist 0.1.0 · Research                      ● running · 127.0.0.1:8765 · pid 2728172 · 62.4 MB
 Overview  Archivist  MCP  Access  Journal
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━━━╸━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 3 changes shown, newest first · authors: assistant, mcp:Coding agent
 Every change is journaled with who made it: « assistant » is the archivist, « mcp:<name> » a user.
  When               Author              What                    Item or reason
  20:49:19           assistant           filed                   Release checklist
  20:49:19           mcp:Coding agent    created                 Release checklist
  20:49:19           mcp:Coding agent    restore point           Before Coding agent's changes


 esc Back  1-5 Tabs  x Stop  ^t Theme
```

```text
 Archivist 0.1.0 · Research                      ● running · 127.0.0.1:8765 · pid 2728172 · 62.4 MB
 Overview  Archivist  MCP  Access  Journal
━━━━━━╺━━━━━━━╸━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 ╭────────────────╮ ╭─────────────────╮ ╭────────────────╮ ╭─────────────────╮ ╭─────────────────╮
 │ 1 items        │ │ 0 in the Inbox  │ │ 3 places       │ │ 5 links         │ │ 0 waiting       │
 ╰────────────────╯ ╰─────────────────╯ ╰────────────────╯ ╰─────────────────╯ ╰─────────────────╯

 Places                                   Latest items
  Place                Kind      Items     Title                         Place        Changed
  Release              resource  1         Release checklist             Release      2026-12-01
  Getting started      resource  0
  Inbox                inbox     0


                                          Inbox: empty, everything is filed
                                           Title                         Type         Changed


 esc Back  1-5 Tabs  x Stop  ^t Theme
```

## `4`, `v`: revoke asks once, in one line

```text
 Archivist 0.1.0 · Research                      ● running · 127.0.0.1:8765 · pid 2728172 · 62.4 MB
 Overview  Archivist  MCP  Access  Journal
━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 1 user of this Brain · address to give them: http://127.0.0.1:8765/mcp
  User                    May                               Trusted   Calls   Last seen
  Coding agent            reads, proposes items             no        1       20:49:17


  ╭──────────────────────────────────────────────────────────────────────────────────────────────╮
  │ Revoke Coding agent? Its token is refused at once, for good.  y yes · n no                   │
  ╰──────────────────────────────────────────────────────────────────────────────────────────────╯


 A user is an MCP client: one agent, one token, one level. « Trusted » means its proposals are
 filed without waiting for your approval. Tokens are shown once, when the user is created; revoking
 refuses the token at once.
 y Yes, do it  n No  esc Cancel
```

`y`. The same `tools/list` call with the same token then answered HTTP 401.

## Escape, `q`: the panel closes, the engines stay

```console
$ uv run archivist status
Archivist 0.1.0 · home <tmp>/home/.local/share/archivist · local only (127.0.0.1)
Model: the stand-in model (ARCHIVIST_ASSISTANT_PROVIDER=fake): no key, no outside call
2 Brains, 2 up on ports 8765, 8766 · the archivist can file · nothing waits for you

NAME            SLUG            STATE    ADDRESS         ITEMS  INBOX  WAITING  MEMORY   PID
Research        research        running  127.0.0.1:8765  1      0      0        62.4 MB  2728172
Family recipes  family-recipes  running  127.0.0.1:8766  0      0      0        52.6 MB  2728193
[exit 0]
```

```console
$ curl -s http://127.0.0.1:8765/health
{"status":"ok","database":"ok","version":"0.1.0","instance_id":"4be64943358841c99346bf7090a583dd","uptime_s":23.6,"time":"2026-12-01T01:49:28.519Z"}[exit 0]
```

## Stopping them, by name

```console
$ uv run archivist projects stop research
Research: stopped (pid 2728172). Port 8765 is free; its data stays in <tmp>/home/.local/share/archivist/brains/research
[exit 0]
```

```console
$ uv run archivist projects stop family-recipes
Family recipes: stopped (pid 2728193). Port 8766 is free; its data stays in <tmp>/home/.local/share/archivist/brains/family-recipes
[exit 0]
```

```console
$ uv run archivist status
Archivist 0.1.0 · home <tmp>/home/.local/share/archivist · local only (127.0.0.1)
Model: the stand-in model (ARCHIVIST_ASSISTANT_PROVIDER=fake): no key, no outside call
2 Brains, 0 up · the archivist can file · nothing waits for you

NAME            SLUG            STATE    ADDRESS         ITEMS  INBOX  WAITING  MEMORY  PID
Research        research        stopped  127.0.0.1:8765  -      -      -        -       -
Family recipes  family-recipes  stopped  127.0.0.1:8766  -      -      -        -       -
[exit 0]
```

The two processes are gone (`ps` finds neither pid and exits 1), and the port answers nothing (curl's exit 7 is
« could not connect »):

```console
$ ps -p 2728172,2728193 -o pid,cmd
    PID CMD
[exit 1]
```

```console
$ curl -s -m 3 http://127.0.0.1:8765/health
[exit 7]
```

## What is on disk afterwards

```console
$ find ~/.local/share/archivist -maxdepth 3 | sort | sed "s|$HOME|~|"
~/.local/share/archivist
~/.local/share/archivist/brains
~/.local/share/archivist/brains/family-recipes
~/.local/share/archivist/brains/family-recipes/app_state.json
~/.local/share/archivist/brains/family-recipes/backups
~/.local/share/archivist/brains/family-recipes/data
~/.local/share/archivist/brains/family-recipes/logs
~/.local/share/archivist/brains/family-recipes/originals
~/.local/share/archivist/brains/family-recipes/runtime
~/.local/share/archivist/brains/research
~/.local/share/archivist/brains/research/app_state.json
~/.local/share/archivist/brains/research/backups
~/.local/share/archivist/brains/research/data
~/.local/share/archivist/brains/research/logs
~/.local/share/archivist/brains/research/mcp
~/.local/share/archivist/brains/research/originals
~/.local/share/archivist/brains/research/runtime
~/.local/share/archivist/manager
~/.local/share/archivist/manager/.lock
~/.local/share/archivist/manager/logs
~/.local/share/archivist/manager/logs/family-recipes.log
~/.local/share/archivist/manager/logs/research.log
~/.local/share/archivist/manager/projects.json
~/.local/share/archivist/manager/tokens
[exit 0]
```

```console
$ stat -c '%a %n' ~/.local/share/archivist/manager ~/.local/share/archivist/manager/tokens ~/.local/share/archivist/manager/projects.json | sed "s|$HOME|~|"
700 ~/.local/share/archivist/manager
700 ~/.local/share/archivist/manager/tokens
600 ~/.local/share/archivist/manager/projects.json
[exit 0]
```

`manager/tokens/` is empty: an engine's owner token is removed when the engine is stopped. `research/mcp/` is
where the engine itself keeps a copy of each user's token for the stdio relay (removed at the revoke); the panel
writes none. `research/backups/` holds the restore point the engine makes at a user's first proposal.

## What this run does not show

- Other terminals. This is one emulator at one size; a desktop terminal on Linux, the Windows and macOS
  terminals, a terminal over SSH and a screen reader were not tried. The pictures and these captures cannot show
  how a given terminal draws the box characters or the colours.
- The clipboard keys of the token window (`c`, `t`): they send an OSC 52 sequence, which this emulator was not
  set up to accept; whether a terminal honours it was not checked.
- A real model: the stand-in filed the item.
- The busy state, a failed start and adoption: they are in the tests (`tests/python/test_panel.py`), not in this
  run.
