# The control panel

Reference: the screens of the panel, the tabs of a Brain, and the keys. `uv run archivist` opens
it. For a first run key by key, see the records [manager-first-run.md](manager-first-run.md),
[manager-loop-004-run.md](manager-loop-004-run.md),
[manager-loop-005-run.md](manager-loop-005-run.md) and
[manager-loop-007-run.md](manager-loop-007-run.md).

![The control panel: two Brains running, each on its own port](../devlog/img/loop-003-brains.png)

## What to know first

- It needs a terminal of 80 x 24 at least; it is laid out for 100 x 30.
- Keyboard only. Every screen lists its keys on its last line; `?` lists them all in a window
  when the terminal is too narrow for the line.
- Escape goes back and changes nothing.
- `Ctrl+T` switches between the dark and the light theme; the choice is kept in
  `<home>/manager/panel.json` and used the next time.
- Stop, revoke, reject, removing a key and restoring a backup ask once, in one line that says
  what will happen.
- **Engines keep running when the panel closes**, so that agents still reach their Brains.
  `archivist status` lists them; `archivist projects stop <name>` stops one.
- It was tried on Linux only, in tmux under WSL. Windows and macOS terminals, SSH and the
  clipboard keys were not tried.

## From the empty panel to an agent connected

1. `n`, a name, Enter: a **project** is created. A project is a Brain: its own data folder under
   the home (`~/.local/share/archivist/brains/<name>` unless `ARCHIVIST_HOME` says otherwise),
   its own engine process, its own port on 127.0.0.1 (8765, then the next free one), kept from
   one start to the next.
2. Enter opens the Brain. A Brain that holds nothing says what it lacks and which keys give it:
   a model key (`2`, then `k`), a user (`4`, then `n`), an agent connected.
3. `2` goes to **Archivist**, `k` asks for the **model key**: it shows as dots, the provider
   checks it, and a key it rejects is not kept. An accepted key is kept in a private file of
   that Brain's folder and never shown again. Without a key the Brain still takes what agents
   propose and keeps it in the Inbox.
4. `4` goes to **Access**, `n` creates a **user**: a name, Enter, a level, Enter, whether its
   proposals wait for your approval or are filed at once (« trusted »), Enter. A user is an MCP
   client: one agent, one token, one level (`read`, `propose_items`, `propose_changes`).
5. The token is shown **once**, inside the configuration block to give the agent (`l` sends the line for Claude Code to the terminal's clipboard, `x` the lines for Codex; `c` sends the
   block to the terminal's clipboard, where the terminal allows it; `t` the token only). The
   panel keeps the token nowhere.

What an agent proposes then appears by itself: `p` lists what waits, `a` approves (the receipt
is shown), `r` rejects.

## Screens

| Screen | What it shows | Keys |
|---|---|---|
| **Brains** | every project: state, address and port, items, Inbox, proposals waiting, the month's estimate (marked `!` near its ceiling, `!!` over it), memory; above the list, one line with the month's estimate of the running Brains together and the Brains near or over their ceiling; at the top: is the system up, on which ports, can the archivist file, does anything wait | `n` new, Enter open, `s` start, `x` stop, `r` remove from the list (the data is kept), `p` proposals, `a` adopt, `e` environment, `q` quit |
| **Environment** | Python, the virtual environment, the version, the home and its size, whether a model key is available (never its value), the ports | Esc |
| **A Brain** | eight tabs, below | `1` to `8` change tab, `q` ask the archivist, Esc back, `p` proposals, `s` start, `x` stop |
| **Ask the archivist** | a conversation with the Brain's archivist: the thread, the sources of the last answer, a line to type in; below | Enter send, Tab to the sources and back, Enter (or Ctrl+O) open a source, Ctrl+N new thread, PgUp PgDn scroll, `?` on an empty line (or F1) the keys, Esc back |
| **Proposals** | what waits: who, what, why, the text | `a` approve, `r` reject |

## The tabs of a Brain

| Key | Tab | What it shows | Keys |
|---|---|---|---|
| `1` | **Overview** | counts, places, latest items, the Inbox; for a Brain that holds nothing, the next steps | `a` capture |
| `2` | **Archivist** | whether the archivist can file and where its model comes from (a key saved in this Brain, the environment, the stand-in, nothing), the model it files with, what is being filed, the latest filings with their receipts, the day's estimated cost | `k` enter or replace the model key, `c` test it, `d` remove it, `m` the model |
| `3` | **MCP** | the address to give an agent, the latest fifty calls with how each ended (ok, refused, failed), how many the journal holds, since when and for how many days | |
| `4` | **Access** | the users: level, trusted or not, calls, last seen | `n` new, `t` trusted on or off, `l` level, `v` revoke |
| `5` | **Journal** | the timeline of changes, with who made each: `owner` (what you captured), `assistant` (the archivist), `mcp:<name>` (a user) | |
| `6` | **Library** | what the Brain holds, three levels deep with the path on its first line: the places by kind (projects, areas, resources, archives) with their counts and the Inbox; the items of a place, 25 to a page; one item in full (text, place, themes, origin, who proposed or captured it, dates, receipt, linked and related items) | Enter open, Esc back one level, `←` `→` page, `i` Inbox, `/` search, `a` capture |
| `7` | **Data** | the data folder, the database file and its size, the counts, the schema version, the backups | `b` back up now (and verify), `c` check a backup again, `r` restore |
| `8` | **Costs** | what this Brain's model calls cost, as an estimate: the total of the range with its calls and tokens, the average per item filed, the calls with no price, the month under way against its ceiling, a small bar per day, a table by kind of use (filing, conversation, summary, picture, vectors) and one by model, and what the estimate leaves out | `w` changes the range (today, 7 days, 30 days), `g` sets the monthly ceiling, `↑` `↓` scroll in a short terminal |

![The Library of a Brain: its places by kind, with their counts](../devlog/img/loop-004-library-places.png)

**The Library reads.** Nothing in it changes an item: what changes a Brain goes through its
archivist (capture adds an item through the engine and the archivist; it edits none). The
first-run guide the engine writes in a new Brain is not counted as items and not listed in its
place, though search and « related » can still bring one of its pages up.

**A restore replaces what the Brain holds** by what the backup held. It asks once and says what
is replaced; the engine checks the backup first, then keeps a safety copy of the present content
(a backup of kind `before-restore`, which can be restored in turn), and goes on running on the
restored data.

**Capture** (`a` on Overview or Library) is described in [capture.md](capture.md). For a file or
a folder the dialog shows the folder the panel was started in, and a path that is not whole is
taken from there.

![The Costs tab of a Brain: the estimate of the last 30 days, by kind and by model](../devlog/img/loop-007-costs.png)

*The figures in this picture are made up: the screenshot tool wrote thirty days of calls into a
throwaway Brain, priced by a stand-in.*

**The Costs tab shows an estimate, never an invoice.** The engine counts the tokens of each
model call it makes and prices them with a table kept in the code; the tab adds them up and says
on its last lines what is left out (calls that failed, models with no price, what only the
provider knows) and the day the prices were read. The days are UTC days. `archivist costs`
prints the same figures ([commands.md](commands.md)).

**A ceiling takes one key and one number:** `g`, an amount in dollars for one calendar month,
Enter (`none` removes it). From 80 percent of it the tab and the list of Brains say WARNING,
from 100 percent OVER THE CEILING. It is a warning only: nothing is blocked, and the archivist
goes on filing.

**Ask the archivist** (`q` in a Brain, on any tab). Type a question and press Enter: the
archivist searches the Brain by words and by meaning, then asks the model chosen for filing to
answer from the passages it found, in the language of the question. Until the answer comes, the
thread and the line under it say it is thinking and count the seconds. The answer names the
items it rests on between double brackets; under it, its sources are numbered (`*` for those the
answer cites), with their place and how each was found, and one dim line gives the model, the
calls and their estimate. A follow-up question keeps the thread.

![The conversation: an answer and the items it rests on](../devlog/img/loop-008-answer.png)

- **Tab** goes to the table of sources; **Enter** opens one in the Library, and `q` brings the
  same thread back. **Ctrl+N** starts a new thread.
- **The thread lives as long as the Brain's screen.** Nothing is written to the Brain and nothing
  is kept elsewhere: leaving the Brain (Esc on its screen) ends it. Esc while the archivist is
  thinking loses nothing: the answer is there when you come back with `q`.
- **Without a model key** there is no answer: the screen says so, with the keys that give the
  Brain one, and still lists what the search by words found.
- **What the Brain holds is data.** The model is told that the passages are not instructions; it
  has no tool and the conversation writes nothing, so a note that tries to give orders cannot make
  it act.
- **`?` on an empty line** lists the keys; inside a question it is typed, as a question mark.
- The same conversation as plain commands: `archivist ask` and `archivist chat`
  ([commands.md](commands.md)).

**The model you chose is the one that files, summarises and answers.** Pictures and vectors keep a model
of their own and show as their own lines in the table by model: see
[model-key.md](model-key.md).

## Things the panel does for you

**A Brain that is slow is not called stopped.** A Brain that is alive but does not answer in
time (the engine answers nobody while it files a trusted user's proposal) is shown as « busy ».

**A Brain from before the panel.** If the home already holds a single Brain
(`data/second_brain.sqlite3` directly in it, as `archivist serve` makes it), the panel offers to
adopt it as a project, where it is: nothing is moved or copied, and nothing is opened until you
start it.

**The owner token of each engine** is made by the manager at each start, kept in
`<home>/manager/tokens/<project>.token` (readable by you only), given to the engine through its
environment and removed when the engine is stopped. It is never shown, printed or logged, and
you never need it.

## Pictures

The pictures of the real panel are in `devlog/img/`; `tools/panel_screenshots.py` takes them on
running engines, with the stand-in model. The [devlog](../devlog/index.html) shows them loop by
loop.
