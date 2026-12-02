# Loop 004 in a real terminal: the model key, the Library, the Data tab

The panel and the plain commands of Loop 004, used on 2026-11-30 from the working tree of that loop (before its
commits), on Linux (WSL2, uv, Python 3.12.3 in the repository's `.venv`). Everything ran in a real terminal
emulator (tmux 3.4, `TERM=xterm-256color`, 100 columns by 30 lines unless said otherwise), driven by key presses
sent to that terminal at a person's pace, not by the tests' pilot. Each `text` block is the terminal's screen at
that moment (`tmux capture-pane`), blank runs shortened; each `console` block is a command typed at the shell's
prompt with what it printed and its exit code. A small script pressed the keys, waited for the screen, and ran
beside the terminal what an agent would run (the official MCP SDK client, `tools/mcp_client_trial.py`).

Two homes, both temporary folders made for this run (`<tmp>` below), on ports the manager found free; nothing of
`~/.local/share/archivist` was read or written:

- **Home A**: the real command, `uv run archivist`, with the stand-in model (`ARCHIVIST_ASSISTANT_PROVIDER=fake`).
  A Brain of 300 synthetic items and a new, empty Brain: the next steps of a new Brain, a user created trusted,
  the Library, the Data tab with a backup and a restore, the panel at 80 columns, the theme, then the same as
  plain commands.
- **Home B**: the model key. **No real key was used, and none was looked for.** The provider is a stub on the same
  computer and the keys typed are made-up strings (see that section). What this shows is the whole path of a key
  through the panel and the command, the engine's own key routes included; what it does not show is the real
  provider answering a real key. That trial is the piloting session's, with the owner's key.

What is replaced in the captures: users' tokens by `sbmcp_<hidden>`, the temporary folder by `<tmp>`. Before each
capture was written it was searched for the engines' owner tokens (read from their private files by the script,
never printed) and for the two keys typed: none was found in any of the 28 screens and 35 commands; a
capture holding one would have stopped the run.

One change was made to the code while this run was under way (the new-user dialog now moves the focus at once
when Enter is pressed, so that keys typed in a burst reach the next field): the first panel session below started
just before it. The pictures in colour are `devlog/img/loop-004-*.png` (`tools/panel_screenshots.py --png`).

The shell of both homes: an empty environment, a home folder of its own, the repository's virtual environment.

```console
$ env -i HOME=<tmp>/user PATH=<folder of uv>:/usr/bin:/bin UV_CACHE_DIR=<uv's cache> LANG=C.UTF-8 TERM=xterm-256color UV_PROJECT_ENVIRONMENT=<repository>/.venv ARCHIVIST_HOME=<tmp>/home ARCHIVIST_ASSISTANT_PROVIDER=fake bash --noprofile --norc
$ cd <repository>
```

## Home A: the stand-in model, the real command

The home holds one Brain made before the manager (`tools/make_synthetic_brain.py <tmp>/home --items 300`: 300 items in places of every kind, 30% of them proposed by a client). It is adopted, a second Brain is created, and everything else is read.

```console
$ uv run archivist status
Archivist 0.1.0 · home <tmp>/home · local only (127.0.0.1)
Model: the stand-in model (ARCHIVIST_ASSISTANT_PROVIDER=fake): no key, no outside call
No project yet: archivist projects create <name>

An existing Brain was found in <tmp>/home: archivist projects adopt [name] takes it as a project, where it is.
[exit 0]
$
```

```console
$ uv run archivist projects adopt Archive --start
Adopted the Brain in <tmp>/home as Archive (archive), where it is: nothing was moved or copied.
State: running (port 8766)
[exit 0]
$
```

```console
$ uv run archivist projects create "Family recipes"
Created Family recipes (family-recipes): running on http://127.0.0.1:8767
Its Brain is in <tmp>/home/brains/family-recipes
MCP address for agents: http://127.0.0.1:8767/mcp
[exit 0]
$
```

### The panel: a new Brain says what to do next

`uv run archivist`, then ↓ and Enter on « Family recipes »:

The Brains screen.

```text
 Archivist 0.1.0 · Brains                                                    local only · 127.0.0.1

 ╭─────────────────────╮ ╭──────────────────────╮ ╭──────────────────────╮ ╭──────────────────────╮
 │ System              │ │ Ports                │ │ Archivist            │ │ Waiting for you      │
 │ 2 of 2 Brains up    │ │ 8766, 8767           │ │ can file             │ │ nothing waits        │
 │ 127.0.0.1 only      │ │ one per Brain        │ │ stand-in model       │ │                      │
 ╰─────────────────────╯ ╰──────────────────────╯ ╰──────────────────────╯ ╰──────────────────────╯

 Brain                 State        Address          Items   Inbox   Waiting   Memory     Up
 Archive               ● running    127.0.0.1:8766   300     0       0         50.7 MB    7 s
 Family recipes        ● running    127.0.0.1:8767   0       0       0         50.0 MB    3 s

 ──────────────────────────────────────────────────────────────────────────────────────────────────
  Archive · data in <tmp>/home (adopted where it was)
  Address for agents: http://127.0.0.1:8766/mcp   pid 2797409

 ⏎ Open  ? Keys  n New project  x Stop  r Remove from list  e Environment  q Quit  ^t Theme
```

Enter: its Overview. No empty table: what it is, what it lacks, the keys to press.

```text
 Archivist 0.1.0 · Family recipes                ● running · 127.0.0.1:8767 · pid 2797475 · 50.0 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
╸━━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 ╭────────────────╮ ╭─────────────────╮ ╭────────────────╮ ╭─────────────────╮ ╭─────────────────╮
 │ 0 items        │ │ 0 in the Inbox  │ │ 2 places       │ │ 4 links         │ │ 0 waiting       │
 ╰────────────────╯ ╰─────────────────╯ ╰────────────────╯ ╰─────────────────╯ ╰─────────────────╯

   Family recipes is a new Brain: it holds nothing yet.
   A new Brain is empty until an agent proposes something: the archivist is the only door.
   Three steps, in this order:

    1. done · the stand-in model is on (no key needed)
    2. Create a user for your agent · press 4, then n
    3. Connect the agent to http://127.0.0.1:8767/mcp · with that user's token

   What the agent proposes then appears here by itself.

 ? Keys  esc Back  1-7 Tabs  x Stop  ^t Theme
```

`6`, the Library of the same Brain:

```text
 Archivist 0.1.0 · Family recipes                ● running · 127.0.0.1:8767 · pid 2797475 · 50.5 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 Library
 0 items in 1 place and the Inbox · read only · Enter opens a place · / searches

   Family recipes is a new Brain: it holds nothing yet.
   A new Brain is empty until an agent proposes something: the archivist is the only door.
   Three steps, in this order:

    1. done · the stand-in model is on (no key needed)
    2. Create a user for your agent · press 4, then n
    3. Connect the agent to http://127.0.0.1:8767/mcp · with that user's token

   What the agent proposes then appears here by itself.

 ? Keys  esc Back  1-7 Tabs  / Search  i Inbox  x Stop  ^t Theme
```

`4`, `n`: the new-user dialog. The name, Enter, the level, Enter, then ↓ on « trusted ». Its footer says what Enter does.

```text
 Archivist 0.1.0 · Family recipes                ● running · 127.0.0.1:8767 · pid 2797475 · 50.7 MB
 Overview  A╭──────────────────────────────────────────────────────────────────────────╮
━━━━━━━━━━━━│                                                                          │━━━━━━━━━━━━
            │  New user                                                                │
 0 users of │                                                                          │
 No user yet│  A user is an agent that connects to this Brain over MCP, with its own   │
  User      │  token.                                                                  │
            │  Its name (the agent it is for), then Enter:                             │
            │                                                                          │
            │  ▊▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▎  │
            │  ▊  Kitchen agent                                                     ▎  │
            │  ▊▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▎  │
            │                                                                          │
            │  What it may do (↑ ↓, then Enter):                                       │
            │  ▊▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▎  │
            │  ▊ reads  (read)                                                      ▎  │
            │  ▊ reads, proposes items  (propose_items)                             ▎  │
            │  ▊ reads, proposes items and changes  (propose_changes)               ▎  │
            │  ▊▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▎  │
            │                                                                          │
            │  What happens to its proposals (↑ ↓, then Enter to create):              │
            │  ▊▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▎  │
            │  ▊ they wait for your approval                                        ▎  │
            │  ▊ trusted: they are filed at once, without your approval             ▎  │
            │  ▊▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▎  │
            │                                                                          │
 A user is a╰──────────────────────────────────────────────────────────────────────────╯ls are
 filed without waiting for your approval. Tokens are shown once, when the user is created; revoking
 refuses the token at once.
 ⏎ Next, then create  esc Cancel
```

Enter: the user is created trusted, its token shown once (hidden in this document).

```text
 Archivist 0.1.0 · Family recipes                ● running · 127.0.0.1:8767 · pid 2797475 · 50.7 MB
 O╭──────────────────────────────────────────────────────────────────────────────────────────────╮
━━│                                                                                              │━━
  │  User « Kitchen agent » created in Family recipes                                            │
 1│                                                                                              │
  │  It reads, proposes items; its proposals are filed at once, without your approval            │
  │  (trusted).                                                                                  │
  │  Its token is shown once, here. Put this block in the agent's MCP configuration:             │
  │                                                                                              │
  │  ╭──────────────────────────────────────────────────────────────────────────────────────╮    │
  │  │ {                                                                                    │    │
  │  │   "mcpServers": {                                                                    │    │
  │  │     "archivist-family-recipes": {                                                    │    │
  │  │       "type": "http",                                                                │    │
  │  │       "url": "http://127.0.0.1:8767/mcp",                                            │    │
  │  │       "headers": {                                                                   │    │
  │  │         "Authorization": "Bearer sbmcp_<hidden>"  │    │
  │  │       }                                                                              │    │
  │  │     }                                                                                │    │
  │  │   }                                                                                  │    │
  │  │ }                                                                                    │    │
  │  ╰──────────────────────────────────────────────────────────────────────────────────────╯    │
  │                                                                                              │
  │  The key names differ from one agent to another; the address and the Authorization header    │
  │  do not. A file that holds this token is a secret. The panel keeps it nowhere: once this ▇▇  │
  │                                                                                              │
 A╰──────────────────────────────────────────────────────────────────────────────────────────────╯
 filed without waiting for your approval. Tokens are shown once, when the user is created; revoking
 refuses the token at once.
 c Copy the block  t Copy the token only  ⏎ Done, I copied it  esc Close
```

`1`: back on the Overview, step 2 is done.

```text
 Archivist 0.1.0 · Family recipes                ● running · 127.0.0.1:8767 · pid 2797475 · 50.8 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
╸━━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 ╭────────────────╮ ╭─────────────────╮ ╭────────────────╮ ╭─────────────────╮ ╭─────────────────╮
 │ 0 items        │ │ 0 in the Inbox  │ │ 2 places       │ │ 4 links         │ │ 0 waiting       │
 ╰────────────────╯ ╰─────────────────╯ ╰────────────────╯ ╰─────────────────╯ ╰─────────────────╯

   Family recipes is a new Brain: it holds nothing yet.
   A new Brain is empty until an agent proposes something: the archivist is the only door.
   Three steps, in this order:

    1. done · the stand-in model is on (no key needed)
    2. done · 1 user created
    3. Connect the agent to http://127.0.0.1:8767/mcp · with that user's token

   What the agent proposes then appears here by itself.

 ? Keys  esc Back  1-7 Tabs  x Stop  ^t Theme
```

An agent then connects with that token: `tools/mcp_client_trial.py --url http://127.0.0.1:8767/mcp --keep-item --title "Soup: leek and potato"` (the official MCP SDK client, run beside the terminal with the token in `ARCHIVIST_MCP_TOKEN`). Its last lines:

```text
ok    propose_item     applied: « Soup: leek and potato » classé dans Ressources › Potato. Nouvelle place créée.
ok    my_proposals     1 proposals, the last: applied + « Soup: leek and potato »
ok    get_item         « Soup: leek and potato » in Potato, 278 characters
skip  propose_change   this client's level does not allow changes

all 9 steps passed
```

The panel, without a key pressed: the item is there and the tables are back.

```text
 Archivist 0.1.0 · Family recipes                ● running · 127.0.0.1:8767 · pid 2797475 · 52.4 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
╸━━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 ╭────────────────╮ ╭─────────────────╮ ╭────────────────╮ ╭─────────────────╮ ╭─────────────────╮
 │ 1 items        │ │ 0 in the Inbox  │ │ 3 places       │ │ 5 links         │ │ 0 waiting       │
 ╰────────────────╯ ╰─────────────────╯ ╰────────────────╯ ╰─────────────────╯ ╰─────────────────╯

 Places                                   Latest items
  Place                Kind      Items     Title                         Place        Changed
  Potato               resource  1         Soup: leek and potato         Potato       2026-12-01
  Getting started      resource  0
  Inbox                inbox     0

                                          Inbox: empty, everything is filed
                                           Title                         Type         Changed

 ? Keys  esc Back  1-7 Tabs  x Stop  ^t Theme
```

### The panel: walking the Library of a Brain that holds 300 items

`6` on « Archive »: the places by kind, with their counts.

```text
 Archivist 0.1.0 · Archive                       ● running · 127.0.0.1:8766 · pid 2797409 · 52.0 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 Library
 300 items in 12 places and the Inbox · read only · Enter opens a place · / searches
  Kind            Place                           Items   In the area
  Inbox           Inbox                           0       not filed yet
  Projects (3)    Onboarding guide                26
                  Search quality                  21
                  Voyage au Portugal              18
  Areas (5)       Cuisine                         29
                  Deployments                     21
                  Finances                        27
                  Jardin                          28
                  Security                        23
  Resources (4)   Atelier vélo                    22
                  Lectures                        21
                  Observability                   36
                  Postgres                        28

 ⏎ Open  ? Keys  esc Back  1-7 Tabs  / Search  i Inbox  x Stop  ^t Theme
```

↓ then Enter on the first project: its items, one page of 25.

```text
 Archivist 0.1.0 · Archive                       ● running · 127.0.0.1:8766 · pid 2797409 · 52.0 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 Library › Projects › Onboarding guide · 26 items · page 1 of 2
 Enter opens an item · Escape goes back · ← → change the page
  Title                                   Type       Changed     Starts with
  What we learned about newcomer handboo  note       2026-12-01  And checklist repository reposit
  Why we changed glossary repository 002  note       2026-12-01  Wrong week team change newcomer
  Decision: repository access 00268       note       2026-12-01  It checklist access newcomer it
  Reminder about handbook repository 002  note       2026-12-01  When it questions laptop wrong f
  A note on checklist access 00255        note       2026-12-01  The to laptop handbook to when n
  Meeting notes: checklist checklist 002  note       2026-12-01  Took questions after took newcom
  Checklist for feedback feedback 00231   note       2026-12-01  To handbook feedback that access
  What we learned about access access 00  note       2026-12-01  Every checklist wants it newcome
  Postmortem: laptop feedback 00183       note       2026-12-01  Feedback because week wrong hand
  How to handle access week 00172         note       2026-12-01  And last when should be wants we
  Meeting notes: mentor week 00170        note       2026-12-01  Be measured find glossary that m
  A note on review week 00146             note       2026-12-01  Two newcomer review mentor becau
  How to handle week review 00137         note       2026-12-01  Team repeat took to that schedul
  How to handle glossary checklist 00119  note       2026-12-01  Last newcomer repeat laptop find
  Reminder about feedback mentor 00116    note       2026-12-01  Two before repository must days
  Why we changed handbook handbook 00085  note       2026-12-01  Wrong agreed the review it every
  Meeting notes: mentor review 00071      note       2026-12-01  Simple mentor checklist we and i
  Why we changed newcomer repository 000  note       2026-12-01  Access it review to newcomer the▃▃
  Meeting notes: review feedback 00053    note       2026-12-01  Glossary team review glossary be
  Why we changed checklist questions 000  note       2026-12-01  Review checklist nobody schedule
  Meeting notes: week mentor 00042        note       2026-12-01  Before that to feedback took mus
                                                                                              ▏
 → Next page  ⏎ Open  ? Keys  esc Back  1-7 Tabs  / Search  i Inbox  x Stop  ^t Theme
```

→: the next page.

```text
 Archivist 0.1.0 · Archive                       ● running · 127.0.0.1:8766 · pid 2797409 · 52.0 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 Library › Projects › Onboarding guide · 26 items · page 2 of 2
 Enter opens an item · Escape goes back · ← → change the page
  Title                                   Type       Changed     Starts with
  How to handle handbook glossary 00005   note       2026-12-01  Days glossary laptop and out sched

                                                                                                  ▏
 ← Previous page  ⏎ Open  ? Keys  esc Back  1-7 Tabs  / Search  i Inbox  x Stop  ^t Theme
```

Enter on an item: all of it. The path is on the first line of the tab.

```text
 Archivist 0.1.0 · Archive                       ● running · 127.0.0.1:8766 · pid 2797409 · 52.0 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 Library › Projects › Onboarding guide › How to handle handbook glossary 00005
 ↑ ↓ scroll the text · Tab goes to the linked items · Escape goes back to the list
  How to handle handbook glossary 00005
  Place               Projects › Onboarding guide
  Type                note
  Themes              handle                                                                    ▄▄
  Origin              agent  https://example.com/synthetic/5
  Proposed by         synthetic agent · 22:23:34
  Created             22:23:34 · changed 22:23:34
  Receipt             « How to handle handbook glossary 00005 » classé dans Projets › Onboarding
  guide.
  Summary             Résumé de test.
  ──────────────────── its text (3792 characters)
  Days glossary laptop and out schedule when week nobody repeat that to mentor wants wrong
  after. Last what it review first first agreed we. Should two feedback every last glossary
  checklist out last and agreed before and when should laptop after simple questions before
  mentor. Review schedule be we to what repository agreed first every agreed what must glossary
  glossary after that days glossary measured the.
  Linked and related items (Enter opens one)            How
  Decision: release release 00023                       it links to this item
  Why we changed newcomer repository 00067              related (0.95)
  Reminder about feedback mentor 00116                  related (0.95)
  A note on laptop repository 00012                     related (0.95)
  Why we changed glossary repository 00278              related (0.94)
  Postmortem: laptop feedback 00183                     related (0.92)
 ? Keys  esc Back  1-7 Tabs  / Search  i Inbox  x Stop  ^t Theme
```

Escape twice (the list, then the places), then `i`: the Inbox.

```text
 Archivist 0.1.0 · Archive                       ● running · 127.0.0.1:8766 · pid 2797409 · 52.0 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 Library › Inbox · 0 items · page 1 of 1
 The Inbox is empty: everything is filed · Enter opens an item · Escape goes back
  Title                                   Type       Changed     The archivist asks

                                                                                                  ▏
 ? Keys  esc Back  1-7 Tabs  / Search  i Inbox  x Stop  ^t Theme
```

`/`, « rollback », Enter: the items that hold the word.

```text
 Archivist 0.1.0 · Archive                       ● running · 127.0.0.1:8766 · pid 2797409 · 52.0 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 Library › Search « rollback » · 25 items found
 Search by meaning is on: items close in meaning come first, then those that hold the words
  Title                                   Found by   Changed     Where
  Open question on secret registry 00224  meaning    2026-12-01  Deployments · Rollback simple it
  How to handle glossary checklist 00119  meaning    2026-12-01  Onboarding guide · Last newcomer
  Question ouverte sur arrosage semis 00  meaning    2026-12-01  Jardin · Il arrosage ça compost
  How to handle release timeout 00025     meaning    2026-12-01  Deployments · Should two rollbac
  Decision: health image 00112            meaning    2026-12-01  Deployments · Every days that wh
  Liste pour compost sol 00063            meaning    2026-12-01  Jardin · Sol doit parce où derni
  Question ouverte sur citation biblioth  meaning    2026-12-01  Lectures · Où garder idée résumé
  Ce qu'on a appris sur arrosage paillis  meaning    2026-12-01  Jardin · Changement que récolte
  Notes de réunion : échéance échéance 0  meaning    2026-12-01  Finances · Échéance être loyer p
  Ce qu'on a appris sur printemps tomate  meaning    2026-12-01  Jardin · Fallu veut garder ombre
  How to handle retention pager 00236     meaning    2026-12-01  Observability · When because sho
  Décision : récolte rangs 00263          meaning    2026-12-01  Jardin · Semis où automne ça ser
  Rappel sur récolte serre 00086          meaning    2026-12-01  Jardin · Paillis paillis ombre s
  Ce qu'on a appris sur compost graines   meaning    2026-12-01  Jardin · Compost fallu et engrai
  Open question on volume rollback 00017  words      2026-12-01  Deployments · Quarter region wro
  What we learned about rollback probe 0  words      2026-12-01  Deployments · The because keep p
  Open question on probe capacity 00171   words      2026-12-01  Deployments · Restart region reg
  Meeting notes: rollback capacity 00189  words      2026-12-01  Deployments · …Probe [rollback] ▃▃
  Why we changed canary capacity 00019    words      2026-12-01  Deployments · Simple team went w
  Open question on container health 0024  words      2026-12-01  Deployments · Region change simp
  Checklist for budget timeout 00132      words      2026-12-01  Deployments · …Health must [roll
                                                                                              ▏
 ⏎ Open  ? Keys  esc Back  1-7 Tabs  / Search  i Inbox  x Stop  ^t Theme
```

Enter on the first one.

```text
 Archivist 0.1.0 · Archive                       ● running · 127.0.0.1:8766 · pid 2797409 · 52.5 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 Library › Search « rollback » › Open question on secret registry 00224
 ↑ ↓ scroll the text · Tab goes to the linked items · Escape goes back to the list
  Open question on secret registry 00224
  Place               Areas › Deployments
  Type                note
  Themes              probe
  Origin              typed
  Proposed by         nobody: it did not come through a proposal
  Created             22:23:34 · changed 22:23:34
  Receipt             “Open question on secret registry 00224” filed in Deployments.
  ──────────────────── its text (53 characters)
  Rollback simple it wrong to two region image.

  #probe

  Linked and related items (Enter opens one)            How
  Open question on timeout registry 00099               related (0.64)
  How to handle release timeout 00025                   related (0.63)
  Open question on probe capacity 00171                 related (0.60)
  Meeting notes: patch encryption 00044                 related (0.58)
  Why we changed canary capacity 00019                  related (0.58)
 ? Keys  esc Back  1-7 Tabs  / Search  i Inbox  x Stop  ^t Theme
```

### The panel: the data, a backup, a restore

`7`: where the data is and how much there is.

```text
 Archivist 0.1.0 · Archive                       ● running · 127.0.0.1:8766 · pid 2797409 · 52.8 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 Data folder   <tmp>/home
 Database      <tmp>/home/data/second_brain.sqlite3
               1.7 MB · schema version 20 · 854.2 GB free on this disk
 Holds         300 items (0 in the Inbox) · 12 places · 68 links · 0 original files (0 B)
 Backups in    <tmp>/home/backups
               on the same disk as the data

 No backup yet: press b to make one now
  Made               Kind             Notes   Size       Checked

 r restores: what this Brain holds is replaced by what the backup held. The engine checks the
 backup, then keeps a safety copy of the present content (kind « before-restore »), which can be
 restored in turn. « Notes » counts everything written in a backup, the first-run guide and
 archived items included.
 ? Keys  esc Back  1-7 Tabs  b Back up now  x Stop  ^t Theme
```

`b`: a backup is made, checked again, and listed as verified.

```text
 Archivist 0.1.0 · Archive                       ● running · 127.0.0.1:8766 · pid 2797409 · 54.3 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 Data folder   <tmp>/home
 Database      <tmp>/home/data/second_brain.sqlite3
               1.7 MB · schema version 20 · 854.2 GB free on this disk
 Holds         300 items (0 in the Inbox) · 12 places · 68 links · 0 original files (0 B)
 Backups in    <tmp>/home/backups
               on the same disk as the data

 1 backup, newest first
  Made               Kind             Notes   Size       Checked
  22:24:14           manual           300     1.7 MB     verified at 22:24:14: it reads back

                                                 ▌
                                                 ▌ Making a backup and checking it…
                                                 ▌

 r restores: what this Brain holds is replaced by▌
 backup, then keeps a safety copy of the present ▌ Backup made and verified: 1.7 MB, it reads
 restored in turn. « Notes » counts everything wr▌ back.
 archived items included.                        ▌
 ? Keys  esc Back  1-7 Tabs  c Check  b Back up now  r Restore  x Stop  ^t Theme
```

An item is then proposed by an agent (`archivist users add archive "Late agent" --trusted`, then the SDK client with `--keep-item --title "Written after the backup"`): the Brain holds 301 items.

`r` on the backup: one question, in one line, that says what is replaced.

```text
 Archivist 0.1.0 · Archive                       ● running · 127.0.0.1:8766 · pid 2797409 · 56.9 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 Data folder   <tmp>/home
 Database      <tmp>/home/data/second_brain.sqlite3
               1.7 MB · schema version 20 · 854.2 GB free on this disk
 Holds         301 items (0 in the Inbox) · 13 places · 69 links · 0 original files (0 B)
 Backups in    <tmp>/home/backups
               on the same disk as the data

 2 backups, newest first
╭──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ Restore backup 22:24:14? It replaces Archive's 301 items; a safety copy is kept.  y yes · n no   │
╰──────────────────────────────────────────────────────────────────────────────────────────────────╯

 r restores: what this Brain holds is replaced by what the backup held. The engine checks the
 backup, then keeps a safety copy of the present content (kind « before-restore »), which can be
 restored in turn. « Notes » counts everything written in a backup, the first-run guide and
 archived items included.
 y Yes, do it  n No  esc Cancel
```

`y`: the Brain holds what the backup held; the safety copy is in the list.

```text
 Archivist 0.1.0 · Archive                       ● running · 127.0.0.1:8766 · pid 2797409 · 57.0 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 Data folder   <tmp>/home
 Database      <tmp>/home/data/second_brain.sqlite3
               1.8 MB · schema version 20 · 854.2 GB free on this disk
 Holds         300 items (0 in the Inbox) · 12 places · 68 links · 0 original files (0 B)
 Backups in    <tmp>/home/backups
               on the same disk as the data

 3 backups, newest first
  Made               Kind             Notes   Size       Checked
  22:24:29           before-restore   301     1.7 MB     when written (c checks it again)
  22:24:19           auto             301     1.7 MB     when written (c checks it again)
  22:24:14           manual           300     1.7 MB     verified at 22:24:14: it reads back

                                                 ▌
                                                 ▌ Restoring…
                                                 ▌

                                                 ▌
 r restores: what this Brain holds is replaced by▌ Restored: Archive holds 300 items again. What
 backup, then keeps a safety copy of the present ▌ it held just before is kept as the backup
 restored in turn. « Notes » counts everything wr▌ 20261201T032429638Z-before-restore.
 archived items included.                        ▌
 ? Keys  esc Back  1-7 Tabs  c Check  b Back up now  r Restore  x Stop  ^t Theme
```

### The panel at 80 columns, and the theme

The terminal resized to 80 x 24: the bottom line cannot hold every key; its second entry is `? Keys`.

```text
 Archivist 0.1.0 · Brains                                local only · 127.0.0.1

 ╭────────────────╮ ╭─────────────────╮ ╭─────────────────╮ ╭─────────────────╮
 │ System         │ │ Ports           │ │ Archivist       │ │ Waiting for you │
 │ 2 of 2 Brains  │ │ 8766, 8767      │ │ can file        │ │ nothing waits   │
 │ up             │ │ one per Brain   │ │ stand-in model  │ │                 │
 ╰────────────────╯ ╰─────────────────╯ ╰─────────────────╯ ╰─────────────────╯

 Brain                 State        Address          Items   Inbox   Waiting
 Archive               ● running    127.0.0.1:8766   300     0       0
 Family recipes        ● running    127.0.0.1:8767   1       0       0

                                                              ▊
 ──────────────────────────────────────────────────────────────────────────────
  Archive · data in <tmp>/home (adopted where it was)
  Address for agents: http://127.0.0.1:8766/mcp   pid 2797409

 ⏎ Open  ? Keys  n New project  x Stop  r Remove from list  e Environment  q Qui
```

`?`: all the keys of the screen.

```text
 Archivist 0.1.0 · Brains                                local only · 127.0.0.1

 ╭────────────────╮ ╭─────────────────╮ ╭─────────────────╮ ╭─────────────────╮
 │ System         │ │ Ports           │ │ Archivist       │ │ Waiting for you │
 │╭──────────────────────────────────────────────────────────────────────────╮│
 ││                                                                          ││
 ╰│  Keys · Brains                                                           │╯
  │                                                                          │
 B│        ⏎  Open                                                           │
 A│        n  New project                                                    │
 F│        x  Stop                                                           │
  │        r  Remove from list                                               │
  │        e  Environment                                                    │
  │        q  Quit                                                           │
  │       ^t  Theme                                                          │
  │                                                                          │
  │                                                                          │
  ╰──────────────────────────────────────────────────────────────────────────╯
                                                              ▊
 ──────────────────────────────────────────────────────────────────────────────
  Archive · data in <tmp>/home (adopted where it was)
  Address for agents: http://127.0.0.1:8766/mcp   pid 2797409

 esc Close
```

The same inside a Brain, on the Archivist tab (stand-in model: no key to give).

```text
 Archivist 0.1.0 · Archive   ● running · 127.0.0.1:8766 · pid 2797409 · 57.1 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
━━━━━━━━━━╸━━━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 Archivist               can file what agents propose
 Model from              the stand-in model: no key is needed and no outside
 c╭──────────────────────────────────────────────────────────────────────────╮
 F│                                                                          │
 R│  Keys · Archive                                                          │
 W│                                                                          │
 T│      esc  Back                                                           │
 $│      1-7  Tabs                                                           │
  │        x  Stop                                                           │
 i│       ^t  Theme                                                          │
  │                                                                          │
  │                                                                          │
 L╰──────────────────────────────────────────────────────────────────────────╯
  When        From            Outcome    What                        Receipt
                                                            ▋
 ──────────────────────────────────────────────────────────────────────────────
  + « Decision: judgment snippet 00295 »
  Receipt: « Decision: judgment snippet 00295 » classé dans Projets › Search
  quality.
 esc Close
```

`Ctrl+T` switches to the light theme, `q` quits. What the panel kept:

```console
$ cat $ARCHIVIST_HOME/manager/panel.json
{
  "theme": "textual-light"
}
[exit 0]
$
```

Opened again with `uv run archivist`, the panel is in the light theme: the background colour the terminal received most is `48;5;251` (escape code), where the first opening had `48;5;234`. `Ctrl+T` again puts the dark one back; `q`.

### The same as plain commands

```console
$ uv run archivist places archive
KIND       PLACE               ITEMS  AREA  ID
Inbox      Inbox               0            inbox
Projects   Onboarding guide    26           9a91bd8b84d04ae3
Projects   Search quality      21           b43b6f2941f742ed
Projects   Voyage au Portugal  18           2f2f753428cb451f
Areas      Cuisine             29           ead4a1297fd245e6
Areas      Deployments         21           bee6e52be9364c9e
Areas      Finances            27           3ff1b05c480546cd
Areas      Jardin              28           7c38245bef4d44eb
Areas      Security            23           d5ae0d2a4e894a42
Resources  Atelier vélo        22           7945b6d3ccc54e9a
Resources  Lectures            21           ce2075b672374d2b
Resources  Observability       36           b71719d66dfb4faa
Resources  Postgres            28           671502726b6a4d9d
[exit 0]
$
```

```console
$ uv run archivist items list archive --place 'Onboarding guide' --page 2
Onboarding guide: 26 items, page 2 of 2
ID                TITLE                                  TYPE  CHANGED
215f62d20b254911  How to handle handbook glossary 00005  note  2026-12-01
[exit 0]
$
```

```console
$ uv run archivist items show archive 215f62d20b254911
How to handle handbook glossary 00005
Place: Projects › Onboarding guide · type: note
Themes: handle
Origin: agent (https://example.com/synthetic/5)
Proposed by: synthetic agent
Created: 2026-12-01T03:23:34 · changed: 2026-12-01T03:23:34
Receipt: « How to handle handbook glossary 00005 » classé dans Projets › Onboarding guide.
Linked from: Decision: release release 00023 (1c476bca868742f9)
Related: Why we changed newcomer repository 00067 (0e282b7985a44c8d); Reminder about feedback mentor 00116 (fc69628bc5ea4c51); A note on laptop repository 00012 (ede94fb534b94548); Why we changed glossary repository 00278 (a4268d21027e4748); Postmortem: laptop feedback 00183 (17f8127106434578)

Days glossary laptop and out schedule when week nobody repeat that to mentor wants wrong after. Last what it review first first agreed we. Should two feedback every last glossary checklist out last and agreed before and when should laptop after simple questions before mentor. Review schedule be we to what repository agreed first every agreed what must glossary glossary after that days glossary measured the.

Agreed review access should change review. Mentor review when we laptop glossary glossary to find checklist took to. Week review wrong to two every what feedback went mentor feedback repository repeat repository repository because. That repeat the review nobody wants glossary that checklist handbook we questions week measured handbook change out last.

Week days we it agreed measured week because nobody last questions two because first to. It and after nobody find access and measured glossary out mentor we handbook questions team newcomer first newcomer wrong access glossary and. Week before two first team out change laptop feedback feedback questions schedule measured. Repeat checklist measured it newcomer it feedback.

And before and wants repository quarter quarter access find change it feedback after. To last last when out laptop mentor wrong because handbook simple schedule before wants schedule. Week first keep wants laptop agreed must last repeat out last checklist week mentor be schedule wants before that mentor the. Laptop review because checklist review went went two to schedule took after.

Laptop access repository that should be handbook to questions team repository that. Repeat checklist nobody should it and handbook wants laptop measured schedule nobody it and mentor week be. Find and wants checklist what must two repository before handbook questions review to what. Find quarter wrong two glossary last two handbook nobody two repeat.

Repository agreed to change to access that every when it laptop to. Questions nobody questions days nobody glossary nobody be laptop to. Out two went be questions review two to agreed. Two and change after feedback newcomer we wrong schedule first keep days.

Days checklist review to wants laptop measured be because checklist days first after quarter. Nobody nobody quarter feedback checklist two checklist went schedule wrong to wants days questions went every access before first that newcomer. It schedule measured questions change handbook repeat measured schedule quarter schedule week first week it change because. Went what be laptop every because glossary took first wants team change questions find handbook review because questions.

Questions checklist team must be the nobody schedule we it. Repository what to because repeat quarter last be laptop newcomer week two that schedule the schedule it access. To that simple what that schedule it because last mentor handbook checklist took review keep schedule when. Review wants we glossary last first access handbook the before repository took when team glossary measured schedule repository that.

Two change handbook it wrong to measured checklist find it and nobody went simple. Simple agreed wants simple the after we and mentor. When handbook glossary two repository agreed newcomer agreed review feedback review schedule review took laptop feedback schedule that team and took we. Handbook handbook took it repeat because measured newcomer two access laptop.

To the and and be quarter quarter team schedule keep took first access it first took it team because that glossary keep. To and keep laptop went team keep days checklist feedback questions team. Simple wrong find measured quarter it before days glossary.

#first

(Onboarding guide)

Source: https://example.com/synthetic/5

(Proposed by synthetic agent: synthetic data)

#handle
[exit 0]
$
```

```console
$ uv run archivist items search archive rollback canary | head -8
25 items for « rollback canary » (search by meaning is on: items close in meaning come first, then those that hold the words)
ID                TITLE                                            PLACE             FOUND BY  WHERE
d21efc2ebc044718  How to handle glossary checklist 00119           Onboarding guide  meaning   Last newcomer repeat laptop find mentor. Glossary glossary feedback. #
56cdb4ca1c2c4fda  Comment gérer assurance facture 00180            Finances          meaning   A pour doit compte garder épargne doit jours il être compte épargne on
09e3477f01754d96  Meeting notes: checklist checklist 00235         Onboarding guide  meaning   Took questions after took newcomer that to checklist. Find wrong chang
8fc73d19808e49fa  Question ouverte sur impôt trimestre 00221       Finances          meaning   Et épargne pour chaque jours trimestre loyer on a mesuré prévision sim
cd43567232fb49a6  Décision : loyer remboursement 00252             Finances          meaning   Échéance après le chaque loyer ça mesuré ça chaque assurance de le pré
16a529487a83425c  Comment gérer dépense facture 00283              Finances          meaning   Taux convenu prévision ça assurance impôt ne avant assurance où on et
[exit 0]
$
```

```console
$ uv run archivist items list archive
Inbox: 0 items, page 1 of 1
Nothing here.
[exit 0]
$
```

```console
$ uv run archivist data archive
Data folder: <tmp>/home
Database: <tmp>/home/data/second_brain.sqlite3 (1.7 MB, schema version 20)
Holds: 300 items (0 in the Inbox), 12 places, 68 links, 0 original files (0 B)
Free on this disk: 854.2 GB
Backups: 3 in <tmp>/home/backups (the same disk as the data); the last one 2026-12-01T03:24:29Z
[exit 0]
$
```

```console
$ uv run archivist backups list archive
Backups in <tmp>/home/backups
ID                                  MADE                 KIND            NOTES  SIZE    CHECKED
20261201T032429638Z-before-restore  2026-12-01T03:24:29  before-restore  301    1.7 MB  when written
20261201T032419496Z-auto            2026-12-01T03:24:19  auto            301    1.7 MB  when written
20261201T032414794Z-manual          2026-12-01T03:24:14  manual          300    1.7 MB  when written
[exit 0]
$
```

```console
$ uv run archivist backups create archive
Backup 20261201T032515844Z-manual made in 0.04 s: 300 notes (the guide and archived items included), 1.7 MB
<tmp>/home/backups/brain-51976870cccd/snapshots/20261201T032515844Z-manual
Checked again in full: it reads back.
[exit 0]
$
```

```console
$ uv run archivist backups verify archive latest
20261201T032515844Z-manual: verified, it reads back in full.
[exit 0]
$
```

```console
$ uv run archivist backups restore archive latest < /dev/null
archivist: a restore replaces what the Brain holds: give --yes to do it without a terminal to ask in. Restore the backup of 2026-12-01T03:25:15Z? It replaces what Archive holds now (300 items); a safety copy is made first.
[exit 1]
$
```

```console
$ uv run archivist backups restore archive latest --yes
Restored the backup of 2026-12-01T03:25:15Z: the Brain holds 300 items again.
What it held just before is kept as the backup 20261201T032521751Z-before-restore.
[exit 0]
$
```

```console
$ uv run archivist key status archive
The archivist can file.
Model from: the stand-in model: no key is needed and no outside call is made
Files with: the stand-in (no model is called)
[exit 0]
$
```

```console
$ uv run archivist key test archive
archivist: no key to test in this Brain: it files with the stand-in model, which needs none
[exit 1]
$
```

```console
$ uv run archivist key status archive --json
{
  "can_file": true,
  "source": "stand-in",
  "words": "the stand-in model: no key is needed and no outside call is made",
  "key_saved": false,
  "stand_in": true,
  "stored_in": null,
  "model": "gpt-6-sol",
  "choices": [
    "gpt-4o-mini",
    "gpt-4o",
    "gpt-6-luna",
    "gpt-6-sol",
    "gpt-6-astra"
  ]
}
[exit 0]
$
```

```console
$ uv run archivist items search archive rollback --json | head -12
{
  "query": "rollback",
  "meaning": true,
  "note": "search by meaning is on: items close in meaning come first, then those that hold the words",
  "results": [
    {
      "id": "c41ac481c8944ba5",
      "title": "Open question on secret registry 00224",
      "place": "Deployments",
      "match": "meaning",
      "updated": "2026-12-01",
      "snippet": "Rollback simple it wrong to two region image. #probe"
[exit 0]
$
```

```console
$ uv run archivist key set archive a-key-on-the-command-line-0123456789
archivist: the key is never given as an argument (it would stay in the shell's history and in the list of processes): run `archivist key set PROJECT` and type it at the prompt, or send it on standard input
[exit 2]
$
```

```console
$ uv run archivist projects stop archive && uv run archivist projects stop family-recipes
Archive: stopped (pid 2797409). Port 8766 is free; its data stays in <tmp>/home
Family recipes: stopped (pid 2797475). Port 8767 is free; its data stays in <tmp>/home/brains/family-recipes
[exit 0]
$
```

```console
$ uv run archivist status
Archivist 0.1.0 · home <tmp>/home · local only (127.0.0.1)
Model: the stand-in model (ARCHIVIST_ASSISTANT_PROVIDER=fake): no key, no outside call
2 Brains, 0 up · the archivist can file · nothing waits for you

NAME            SLUG            STATE    ADDRESS         ITEMS  INBOX  WAITING  MEMORY  PID
Archive         archive         stopped  127.0.0.1:8766  -      -      -        -       -
Family recipes  family-recipes  stopped  127.0.0.1:8767  -      -      -        -       -
[exit 0]
$
```

## Home B: the model key, with a provider that is a stub on this computer

No real key was available to this run and none was looked for. `archivist` below is `uv run python tools/archivist_stub.py`: the same command and the same panel, whose engines are `tools/engine_stub_provider.py` (the real engine; its provider's address replaced by a stub listening on 127.0.0.1:18331, started with `python -m tools.stub_provider`; with a key, the stand-in model files). The two keys typed are made-up strings: one the stub accepts, one it rejects with 401 as a provider does. Both were searched for in every capture below; neither is in any.

```console
$ archivist projects create Keyed
Created Keyed (keyed): running on http://127.0.0.1:8766
Its Brain is in <tmp>/keys/brains/keyed
MCP address for agents: http://127.0.0.1:8766/mcp
[exit 0]
$
```

```console
$ archivist key status keyed
The archivist cannot file: no model.
Model from: no key: what agents propose is created and waits in the Inbox
Files with: gpt-6-sol
Give it one: archivist key set keyed
[exit 0]
$
```

A trusted user is created and its agent proposes one item (the SDK client, `--keep-item --title "Tide tables for March"`). With no model, the engine keeps it in the Inbox:

```text
ok    tools/list       13 tools: overview, search, get_item, list_places, list_items, neighbours, path, recent, inbox, item_types, table, my_proposals, propose_item
ok    overview         0 items, 0 in the Inbox, 2 places
ok    propose_item     applied: added to the Inbox (no OpenAI key: the archivist files it once one is set)
ok    get_item         « Tide tables for March » in Inbox, 262 characters
```

```console
$ archivist status
Archivist 0.1.0 · home <tmp>/keys · local only (127.0.0.1)
Model: no key in this shell: a Brain started now would keep its items in the Inbox; a running Brain keeps the key it was started with (give one Brain its own with archivist key set <project>, or export OPENAI_API_KEY first)
1 Brain, 1 up on port 8766 · no model: proposed items wait in the Inbox · nothing waits for you

NAME   SLUG   STATE    ADDRESS         ITEMS  INBOX  WAITING  MEMORY   PID
Keyed  keyed  running  127.0.0.1:8766  1      1      0        51.2 MB  2799294
[exit 0]
$
```

### The command: a wrong key, then the right one

The key is typed at a prompt that does not show it (the made-up key the stub rejects, then Enter):

```console
$ archivist key set keyed
Model key for Keyed (not shown as you type):
archivist: the key was refused, nothing was saved: OpenAI rejected this key (401). Check that it was copied entirely.
[exit 1]
$
```

```console
$ archivist key status keyed
The archivist cannot file: no model.
Model from: no key: what agents propose is created and waits in the Inbox
Files with: gpt-6-sol
Give it one: archivist key set keyed
[exit 0]
$
```

The made-up key the stub accepts:

```console
$ archivist key set keyed
Model key for Keyed (not shown as you type):
The provider accepted the key; it is saved in this Brain.
It will not be shown again, by this command or by the panel.
The archivist can file.
Model from: a key saved in this Brain; it is never shown again
Kept in: <tmp>/keys/brains/keyed/secrets (a file only you can read; the manager never opens it)
Files with: gpt-6-sol
[exit 0]
$
```

```console
$ archivist status
Archivist 0.1.0 · home <tmp>/keys · local only (127.0.0.1)
Model: no key in this shell: a Brain started now would keep its items in the Inbox; a running Brain keeps the key it was started with (give one Brain its own with archivist key set <project>, or export OPENAI_API_KEY first)
1 Brain, 1 up on port 8766 · the archivist can file · nothing waits for you

NAME   SLUG   STATE    ADDRESS         ITEMS  INBOX  WAITING  MEMORY   PID
Keyed  keyed  running  127.0.0.1:8766  1      0      0        53.9 MB  2799294
[exit 0]
$
```

```console
$ archivist key test keyed
The provider accepts the key. Key accepted, gpt-6-sol available.
[exit 0]
$
```

```console
$ archivist places keyed
KIND       PLACE            ITEMS  AREA  ID
Inbox      Inbox            0            inbox
Resources  Getting started  0            7cf42b49669c43d6
Resources  Tables           1            b5491f37994545d1
[exit 0]
$
```

```console
$ archivist key remove keyed
The key saved in this Brain is removed.
The archivist cannot file: no model.
Model from: no key: what agents propose is created and waits in the Inbox
Files with: gpt-6-sol
[exit 0]
$
```

### The panel: the same, from the Archivist tab

The key is removed again (above) and a second item is proposed: it waits in the Inbox. `archivist`, Enter on the Brain, `2`:

The Archivist tab of a Brain with no key.

```text
 Archivist 0.1.0 · Keyed                         ● running · 127.0.0.1:8766 · pid 2799294 · 54.4 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
━━━━━━━━━━╸━━━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 Archivist               cannot file: no model. Press k to give this Brain a model key.
 Model from              no key: what agents propose is created and waits in the Inbox
 Files with              gpt-6-sol  (m to change)
 Right now               idle · last: « Tide tables for March » classé dans Ressources › Tables.…
 Waiting                 0 proposals for your approval · 1 item in the Inbox
 Today (2026-12-01 UTC)  1 model call · 100 + 20 tokens · estimated cost $0.0000
                         an estimate from the engine's own price table, not an invoice

 Latest filings and their receipts
  When        From            Outcome    What                        Receipt
  22:26:09    Scribe          applied    + « Compost bins move nort  added to the Inbox (no OpenA
  22:25:48    Scribe          applied    + « Tide tables for March   « Tide tables for March » cl

 ──────────────────────────────────────────────────────────────────────────────────────────────────
  + « Compost bins move north »
  Receipt: added to the Inbox (no OpenAI key: the archivist files it once one is set)

 ? Keys  esc Back  1-7 Tabs  k Model key  m Model  x Stop  ^t Theme
```

`k`, then the rejected key typed: dots.

```text
 Archivist 0.1.0 · Keyed                         ● running · 127.0.0.1:8766 · pid 2799294 · 54.4 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
━━━━━━━━━━╸━━━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 Archivist               cannot file: no model. Press k to give this Brain a model key.
 Model from              no key: what agents propose is created and waits in the Inbox
 Files with ╭──────────────────────────────────────────────────────────────────────────╮
 Right now  │                                                                          │ Tables.…
 Waiting    │  A model key for Keyed                                                   │
 Today (2026│                                                                          │
            │  Type or paste the key (it shows as dots), then Enter.                   │
            │                                                                          │
            │  ▊▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▎  │
 Latest fili│  ▊  ••••••••••••••••••••••••••••••••••                                ▎  │
  When      │  ▊▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▎  │
  22:26:09  │                                                                          │(no OpenA
  22:25:48  │  The provider checks it before it is kept: a key it rejects is not       │arch » cl
            │  saved, and what was there stays. An accepted key goes to this Brain's   │
            │  engine, which keeps it in a private file of the Brain's folder. It is   │
            │  never shown again: not here, not in a log, not by a command.            │
            │                                                                          │
            ╰──────────────────────────────────────────────────────────────────────────╯

 ──────────────────────────────────────────────────────────────────────────────────────────────────
  + « Compost bins move north »
  Receipt: added to the Inbox (no OpenAI key: the archivist files it once one is set)

 ⏎ Check with the provider and save  esc Cancel
```

Enter: refused, with the provider's reason in one line. Nothing is saved.

```text
 Archivist 0.1.0 · Keyed                         ● running · 127.0.0.1:8766 · pid 2799294 · 54.5 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
━━━━━━━━━━╸━━━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  Refused, nothing saved: OpenAI rejected this key (401). Check that it was copied entirely.

 Archivist               cannot file: no model. Press k to give this Brain a model key.
 Model from              no key: what agents propose is created and waits in the Inbox
 Files with              gpt-6-sol  (m to change)
 Right now               idle · last: « Tide tables for March » classé dans Ressources › Tables.…
 Waiting                 0 proposals for your approval · 1 item in the Inbox
 Today (2026-12-01 UTC)  1 model call · 100 + 20 tokens · estimated cost $0.0000
                         an estimate from the engine's own price table, not an invoice

 Latest filings and their receipts
  When        From            Outcome    What                        Receipt
  22:26:09    Scribe          applied    + « Compost bins move nort  added to the Inbox (no OpenA
  22:25:48    Scribe          applied    + « Tide tables for March   « Tide tables for March » cl

 ──────────────────────────────────────────────────────────────────────────────────────────────────
  + « Compost bins move north »
  Receipt: added to the Inbox (no OpenAI key: the archivist files it once one is set)

 ? Keys  esc Back  1-7 Tabs  k Model key  m Model  x Stop  ^t Theme
```

`k`, the accepted key, Enter: tested, saved in this Brain; the Inbox count went down without a restart.

```text
 Archivist 0.1.0 · Keyed                         ● running · 127.0.0.1:8766 · pid 2799294 · 54.9 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
━━━━━━━━━━╸━━━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  The provider accepted the key. It is saved in this Brain and will not be shown again.

 Archivist               can file what agents propose
 Model from              a key saved in this Brain; it is never shown again
 Kept in                 <tmp>/keys/brains/keyed/secrets
                         a file only you can read; the manager never opens it
 Files with              gpt-6-sol  (m to change)
 Right now               idle · last: « Compost bins move north » classé dans Ressources › Compo…
 Waiting                 0 proposals for your approval · 0 items in the Inbox
 Today (2026-12-01 UTC)  2 model calls · 200 + 40 tokens · estimated cost $0.0000
                         an estimate from the engine's own price table, not an invoice

 Latest filings and their receipts
  When        From            Outcome    What                        Receipt
  22:26:09    Scribe          applied    + « Compost bins move nort  « Compost bins move north »
  22:25:48    Scribe          applied    + « Tide tables for March   « Tide tables for March » cl

 ──────────────────────────────────────────────────────────────────────────────────────────────────
  + « Compost bins move north »
  Receipt: « Compost bins move north » classé dans Ressources › Compost. Nouvelle place créée.

 ? Keys  esc Back  1-7 Tabs  k Model key  c Test key  d Remove key  m Model  x Stop  ^t Theme
```

`c`: the key is tested again with the provider.

```text
 Archivist 0.1.0 · Keyed                         ● running · 127.0.0.1:8766 · pid 2799294 · 54.9 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
━━━━━━━━━━╸━━━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  The provider accepts the key: Key accepted, gpt-6-sol available.

 Archivist               can file what agents propose
 Model from              a key saved in this Brain; it is never shown again
 Kept in                 <tmp>/keys/brains/keyed/secrets
                         a file only you can read; the manager never opens it
 Files with              gpt-6-sol  (m to change)
 Right now               idle · last: « Compost bins move north » classé dans Ressources › Compo…
 Waiting                 0 proposals for your approval · 0 items in the Inbox
 Today (2026-12-01 UTC)  2 model calls · 200 + 40 tokens · estimated cost $0.0000
                         an estimate from the engine's own price table, not an invoice

 Latest filings and their receipts
  When        From            Outcome    What                        Receipt
  22:26:09    Scribe          applied    + « Compost bins move nort  « Compost bins move north »
  22:25:48    Scribe          applied    + « Tide tables for March   « Tide tables for March » cl

 ──────────────────────────────────────────────────────────────────────────────────────────────────
  + « Compost bins move north »
  Receipt: « Compost bins move north » classé dans Ressources › Compost. Nouvelle place créée.

 ? Keys  esc Back  1-7 Tabs  k Model key  c Test key  d Remove key  m Model  x Stop  ^t Theme
```

`d`: removing the key asks once.

```text
 Archivist 0.1.0 · Keyed                         ● running · 127.0.0.1:8766 · pid 2799294 · 54.9 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
━━━━━━━━━━╸━━━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  The provider accepts the key: Key accepted, gpt-6-sol available.

 Archivist               can file what agents propose
 Model from              a key saved in this Brain; it is never shown again
 Kept in                 <tmp>/keys/brains/keyed/secrets
                         a file only you can read; the manager never opens it
 Files with              gpt-6-sol  (m to change)
 Right now               idle · last: « Compost bins move north » classé dans Ressources › Compo…
 Waiting                 0 proposals for your approval · 0 items in the Inbox
╭──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ Remove the key saved in Keyed? The archivist stops filing; proposals wait.  y yes · n no         │
╰──────────────────────────────────────────────────────────────────────────────────────────────────╯

 Latest filings and their receipts
  When        From            Outcome    What                        Receipt
  22:26:09    Scribe          applied    + « Compost bins move nort  « Compost bins move north »
  22:25:48    Scribe          applied    + « Tide tables for March   « Tide tables for March » cl

 ──────────────────────────────────────────────────────────────────────────────────────────────────
  + « Compost bins move north »
  Receipt: « Compost bins move north » classé dans Ressources › Compost. Nouvelle place créée.

 y Yes, do it  n No  esc Cancel
```

`y`.

```text
 Archivist 0.1.0 · Keyed                         ● running · 127.0.0.1:8766 · pid 2799294 · 54.9 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
━━━━━━━━━━╸━━━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  The key saved in this Brain is removed.

 Archivist               cannot file: no model. Press k to give this Brain a model key.
 Model from              no key: what agents propose is created and waits in the Inbox
 Files with              gpt-6-sol  (m to change)
 Right now               idle · last: « Compost bins move north » classé dans Ressources › Compo…
 Waiting                 0 proposals for your approval · 0 items in the Inbox
 Today (2026-12-01 UTC)  2 model calls · 200 + 40 tokens · estimated cost $0.0000
                         an estimate from the engine's own price table, not an invoice

 Latest filings and their receipts
  When        From            Outcome    What                        Receipt
  22:26:09    Scribe          applied    + « Compost bins move nort  « Compost bins move north »
  22:25:48    Scribe          applied    + « Tide tables for March   « Tide tables for March » cl

 ──────────────────────────────────────────────────────────────────────────────────────────────────
  + « Compost bins move north »
  Receipt: « Compost bins move north » classé dans Ressources › Compost. Nouvelle place créée.

 ? Keys  esc Back  1-7 Tabs  k Model key  m Model  x Stop  ^t Theme
```

```console
$ archivist key status keyed --json
{
  "can_file": false,
  "source": "none",
  "words": "no key: what agents propose is created and waits in the Inbox",
  "key_saved": false,
  "stand_in": false,
  "stored_in": null,
  "model": "gpt-6-sol",
  "choices": [
    "gpt-4o-mini",
    "gpt-4o",
    "gpt-6-luna",
    "gpt-6-sol",
    "gpt-6-astra"
  ]
}
[exit 0]
$
```

```console
$ ls -la $ARCHIVIST_HOME/manager $ARCHIVIST_HOME/brains/keyed
<tmp>/keys/brains/keyed:
total 40
drwx------ 9 py py 4096 Nov 30 22:25 .
drwx------ 3 py py 4096 Nov 30 22:25 ..
-rw------- 1 py py  152 Nov 30 22:25 app_state.json
drwxr-xr-x 3 py py 4096 Nov 30 22:25 backups
drwxr-xr-x 3 py py 4096 Nov 30 22:26 data
drwxr-xr-x 2 py py 4096 Nov 30 22:25 logs
drwx------ 2 py py 4096 Nov 30 22:25 mcp
drwxr-xr-x 2 py py 4096 Nov 30 22:25 originals
drwx------ 2 py py 4096 Nov 30 22:25 runtime
drwx------ 2 py py 4096 Nov 30 22:26 secrets

<tmp>/keys/manager:
total 20
drwx------ 4 py py 4096 Nov 30 22:25 .
drwx------ 4 py py 4096 Nov 30 22:25 ..
-rw-r--r-- 1 py py    0 Nov 30 22:25 .lock
drwx------ 2 py py 4096 Nov 30 22:25 logs
-rw------- 1 py py  454 Nov 30 22:25 projects.json
drwx------ 2 py py 4096 Nov 30 22:25 tokens
[exit 0]
$
```

```console
$ archivist projects stop keyed
Keyed: stopped (pid 2799294). Port 8766 is free; its data stays in <tmp>/keys/brains/keyed
[exit 0]
$
```

After the run, every file under the two homes was searched for the two keys typed: found in 0 file(s).

## What this run does not show

- **The real provider.** The key was checked by a stub on this computer, with made-up keys. A real key, accepted
  or refused by the real provider, through the panel or `archivist key set`, was not tried here.
- **A model that takes seconds.** The stand-in files at once; with a real model the Archivist tab shows
  « filing 1 of n » and the Brain is « busy » while it files (Loop 003's first run shows that state).
- **Other terminals.** tmux on Linux under WSL only, as in Loop 003. The clipboard keys and a screen reader were
  not tried.
- **Colour.** These captures are text. That the theme is remembered is shown by the file the panel wrote and by
  the background colour the terminal was asked for after reopening; the pictures show both themes.
- **A restore of a large Brain, or one with original files.** The Brain restored here holds 300 short items and no
  original file.

After the run every engine it had started was stopped with `archivist projects stop`, the stub was ended by its
pid, and the two homes were left in the temporary folder.
