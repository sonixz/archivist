# Commands

Reference: every `archivist` command, with its options and exit codes. The text agrees with
`archivist --help` and the help of each command (`archivist users add --help`).

Run them from the clone with `uv run archivist …`, or with `.venv/bin/archivist …`.

## In short

```text
archivist                         the control panel (needs a terminal of 80 x 24 or more)
archivist status                  the environment in short and every Brain
archivist projects list | create NAME | adopt [NAME] | start NAME | stop NAME | remove NAME
archivist users list PROJECT | add PROJECT NAME | set PROJECT USER | revoke PROJECT USER
archivist issuers list PROJECT | add PROJECT NAME | revoke PROJECT ISSUER
                                  a token for a program that starts agents: it can only make users, and revoke its own
archivist proposals list PROJECT | approve PROJECT ID | reject PROJECT ID
archivist key status PROJECT | set PROJECT | test PROJECT | remove PROJECT | model PROJECT [NAME]
archivist places PROJECT          the places of a Brain by kind
archivist items list PROJECT [--place NAME] [--page N] | show PROJECT ID | search PROJECT WORDS
archivist ask PROJECT "QUESTION"  one question to the archivist, answered from what the Brain holds
archivist chat PROJECT            a conversation with the archivist in this terminal
archivist capture note PROJECT | file PROJECT PATH | folder PROJECT PATH | url PROJECT ADDRESS
archivist costs PROJECT [--days N] | ceiling PROJECT [AMOUNT|none]
archivist data PROJECT            where a Brain's data is, its size, its counts
archivist backups list PROJECT | create PROJECT | verify PROJECT ID | restore PROJECT ID
archivist serve                   one engine in the foreground, configured by ARCHIVIST_* variables
archivist --version
```

`PROJECT` is the project's name or its slug (`Research` or `research`).

Every command but `serve` and the panel takes `--json`: one JSON document on the output, for
scripts.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | done |
| 1 | it could not be done; one line on the error output says why |
| 2 | the command was not understood, or the panel cannot open here |
| 130 | stopped by Ctrl+C |

`capture` and `ask` use 0 and 1 in their own way, said below.

There is no option for the address: every engine the manager starts binds 127.0.0.1.

## The panel

`archivist` alone opens the control panel: see [panel.md](panel.md). In a pipe, in a file, or in
a terminal smaller than 80 x 24, it prints one line that points to the plain commands and exits
with code 2. The panel's library is loaded only when the panel opens.

## status

`archivist status`: the home, where the model comes from, then every Brain with its state,
address, items, Inbox, proposals waiting, memory and pid. `archivist projects list` prints the
same. When a Brain is running, one line gives the month's estimate of the running Brains
together and names a Brain that is near or over its ceiling (see `costs`); `--json` holds the
same per Brain (`month_estimate_usd`, `ceiling_usd`, `ceiling_level`, `ceiling_percent`).

## projects

| Command | What it does | Options |
|---|---|---|
| `projects list` | every project with its state, address and counts | |
| `projects create NAME` | creates a project: a Brain in its own folder, on its own port; starts it | `--no-start`: create without starting its engine |
| `projects adopt [NAME]` | takes the single Brain found in the home as a project, where it is; nothing is moved or copied | `NAME`: the name to give it (default: My Brain); `--start`: start its engine now |
| `projects start PROJECT` | starts a project's engine on its port: the same port, the same data | `--new-port`: take another free port, when its own is used by another program |
| `projects stop PROJECT` | stops a project's engine, by its pid; the data stays | |
| `projects remove PROJECT` | takes a stopped project off the list; its data folder is kept, untouched, and the command says where | |

A Brain that is alive but does not answer in time (the engine answers nobody while it files a
trusted user's proposal) is shown as « busy », never as stopped.

## users

A user is an MCP client: one agent, one token, one level.

| Command | What it does | Options |
|---|---|---|
| `users list PROJECT` | the users of a Brain: id, level, trusted or not, calls, last seen | |
| `users add PROJECT NAME` | creates a user; prints its token once, with the configuration block | `--level read`, `propose_items` (the default) or `propose_changes`; `--trusted`: its proposals are filed without waiting for approval |
| `users set PROJECT USER` | changes a user's level or whether it is trusted | `--level …`; `--trusted`; `--untrusted` |
| `users revoke PROJECT USER` | revokes a user: its token is refused at once; this cannot be undone | |

`USER` is the user's name or id. The levels are described in [mcp.md](mcp.md). `users list --json` says for each
user which issuer made it (`issuer`; null: the owner).

## issuers

An issuer is a token for a program that starts agents: with it the program makes a user for each agent and revokes
the users it made, and can do nothing else. It reads no item and lists no user. Its bounds are fixed when it is
made; to change them, make another issuer and revoke this one.

| Command | What it does | Options |
|---|---|---|
| `issuers list PROJECT` | the issuers of a Brain: the level they go up to, trusted or not, the users each has live, its limit, how many it made, how many of its requests were refused, last used | |
| `issuers add PROJECT NAME` | creates an issuer; prints its token once, with the two requests a program sends | `--level`: the widest level of a user it may make (`propose_items` by default); `--trusted`: the proposals of the users it makes are filed without waiting for approval; `--limit N`: how many of its users may be live at once (20 by default, at most 500) |
| `issuers revoke PROJECT ISSUER` | revokes an issuer: its token is refused at once, and the users it made are revoked with it; this cannot be undone | `--keep-users`: the users it made stay as they are |

`ISSUER` is the issuer's name or id. What a program sends, and what it gets, is in
[engine-api.md](engine-api.md#issuers).

## proposals

| Command | What it does | Options |
|---|---|---|
| `proposals list PROJECT` | what waits for approval: who proposes what, and why | `--all`: also what was applied, rejected or failed |
| `proposals approve PROJECT ID` | approves a waiting proposal: the item is created, the archivist files it, the receipt is printed | |
| `proposals reject PROJECT ID` | rejects a waiting proposal: nothing is created | |

## key

The model key of one Brain. See « The model » in [configuration.md](configuration.md).

| Command | What it does |
|---|---|
| `key status PROJECT` | whether the archivist can file, and where its model comes from; never the key |
| `key set PROJECT` | gives the Brain its model key, typed at a prompt that does not show it, or read from standard input when that is a pipe or a file (`archivist key set research < key-file`); the provider checks it before it is kept |
| `key test PROJECT` | asks the provider whether the key this Brain uses is accepted |
| `key remove PROJECT` | removes the key saved in the Brain; what agents propose then waits in the Inbox |
| `key model PROJECT [NAME]` | shows or changes the model the archivist files with; without a name, the current one and the choices |

`key set` never takes the key as an argument (an argument stays in the shell's history and in
the list of processes) and never prints it; given one, it refuses without repeating it, with
code 2.

## places and items

They only read.

| Command | What it does | Options |
|---|---|---|
| `places PROJECT` | the places by kind (projects, areas, resources, archives, the Inbox), with their number of items | |
| `items list PROJECT` | the items of one place, newest first | `--place NAME`: the place's name or id (default: the Inbox); `--page N`: the page, 25 items each |
| `items show PROJECT ID` | one item in full: text, place, themes, links, origin, who proposed or captured it | |
| `items search PROJECT WORDS…` | items found for some words, in the items and in the documents they were made from; by meaning too when the Brain has a model | |

## ask and chat

A question to a Brain's archivist: it searches the Brain by words and by meaning (the items, and
the text of the documents and pages they were made from), then makes **one call** to the model
chosen for filing (`key model`) with the passages it found, and answers from them. It names the
items it rests on. They only read: nothing is written to the Brain, and the conversation is kept
nowhere. Each answer is counted in `costs` as « conversation » (its search's vector calls as
« vectors »).

| Command | What it does | Options |
|---|---|---|
| `ask PROJECT QUESTION…` | one answer and its sources, numbered: `*` marks those the answer cites, then the place and how each was found | the question may be quoted or given as words |
| `chat PROJECT` | a conversation: one question a line, from the terminal or from standard input; a follow-up keeps the thread (the last six questions and answers are sent with each one) | `/open N` shows source N of the last answer in full; `/new` starts a new thread; `/help`; `/quit`, Ctrl+D or the end of the input ends it. `--json`: one JSON line per answer or command |

```bash
uv run archivist ask research "What did I note about the sourdough starter?"
uv run archivist ask research how often do I feed the starter --json
uv run archivist chat research
printf 'which soup uses leeks?\n/open 1\n' | uv run archivist chat research
```

```text
$ uv run archivist ask kitchen "How often do I feed the sourdough starter?"
From what the Brain holds, [[Sourdough starter]]: Feed the sourdough starter with rye flour every
second day.

Sources (* cited in the answer):
  1* Sourdough starter · Resources › Sourdough · by meaning · e083222a8dd54332
gpt-6-sol · 2 model calls · estimate $0.00 · nothing was written to the Brain
```

(The stand-in model's answer, which cites the passages it is given; a real model writes its own.)

What to know:

- **Without a model key** there is no answer: a sentence says why and how to give the Brain a key,
  and the items the search by words found are listed. `ask` then exits with 1.
- **When the model fails** (the provider cannot be reached, a refused key), the same: the engine's
  sentence and the sources.
- **What the Brain holds is data.** The model is told that the passages are not instructions; it
  has no tool, and the route writes nothing, so an item that tries to give orders has nothing to
  act with. The first-run guide is never a source.
- **The answer's language** follows the question's.
- A question holds 2,000 characters at most.

Exit codes of `ask`: 0 when answered, 1 when not (no model, or the model failed). `chat` exits
with 0 when it ends; a question that could not be answered is said in the conversation.

## capture

Gives a Brain something to keep, as its owner: the archivist files it at once, with no approval,
and the command says where it went or why it stays in the Inbox. See [capture.md](capture.md).

| Command | What it does | Options |
|---|---|---|
| `capture note PROJECT` | a note; its text from standard input, or from `--text` | `--title T` (without it: the first line of the text); `--text TEXT` |
| `capture file PROJECT PATH` | a file of this computer: the engine reads it, keeps a copy as the original, and the archivist files the item | |
| `capture folder PROJECT PATH` | every file of a folder the engine can read, one after the other; counts first and asks before it takes anything | `--dry-run`: count what would be taken and what would not, take nothing; `--yes`: do not ask (needed when there is no terminal to ask in) |
| `capture url PROJECT ADDRESS` | a web address (`http://` or `https://`): the engine fetches the page, the one call that leaves this computer, and the archivist files it; local and private addresses are refused | |

```bash
uv run archivist capture note research --title "Garden compost" --text "Compost needs air and water."
uv run archivist capture note research < draft.txt
uv run archivist capture file research ~/notes/sourdough.md
uv run archivist capture folder research ~/notes --dry-run
uv run archivist capture folder research ~/notes
uv run archivist capture url research https://example.org/page
```

`PATH` may be relative: it is taken from the folder the command is run in, and `~` is the home
folder. The engine is always sent the whole path.

Exit codes of `capture`: 0 when the thing was added (filed, or waiting in the Inbox); 1 when it
was not (refused, in one line on the error output; or already in the Brain, said on the output).
For a folder: 0 when every readable file is in the Brain, 1 when a file was refused or the run
was stopped. Ctrl+C stops a folder after the file under way; what was taken stays.

## costs

What a Brain's model calls cost, **as an estimate**: the engine counts the tokens of each call it
makes (the filing, an answer of the conversation, the summary of a document, the description of a
picture, the vectors) and
prices them with a table kept in the code. It is not an invoice, and no command says it is.
They only read, except `costs ceiling` with an amount.

| Command | What it does | Options |
|---|---|---|
| `costs PROJECT` | the estimate of a range of days: the total with its calls and tokens, the items filed and the average for one, the calls with no price, the month under way against its ceiling, a table by kind of use, a table by model, a bar and a line per day | `--days N`: the last N days, today included (default 30, at most 366); the days are UTC days |
| `costs ceiling PROJECT` | the monthly ceiling that is set, and where the month's estimate stands | |
| `costs ceiling PROJECT AMOUNT` | sets the ceiling: dollars for one calendar month (`5`, `5.50`, `$5`) | |
| `costs ceiling PROJECT none` | removes it | |

```bash
uv run archivist costs research               # the last 30 days
uv run archivist costs research --days 7 --json
uv run archivist costs ceiling research 5     # warn when the month's estimate passes $4 and $5
uv run archivist costs ceiling research none
```

```text
$ uv run archivist costs research --days 7
Costs of Research: an estimate, not an invoice
Estimate for the last 7 days (2026-11-26 to 2026-12-02, UTC days): $0.0012 · 11 model calls · 1,458 tokens read, 60 written
Items filed: 2 · estimated average per item filed: $0.0006
Calls with no price: 0
Month 2026-12: no ceiling set; this month's estimate so far is $0.0012.

KIND     CALLS  TOKENS READ  WRITTEN  ESTIMATE       SHARE  NO PRICE
filing   2      200          40       $0.0008        65%
summary  1      100          20       $0.0004        33%
vectors  8      1,158        0        under $0.0001  2%
total    11     1,458        60       $0.0012        100%
…
```

(Figures of a trial with the stand-in model priced as a real one, `tools/archivist_priced.py`.
With the stand-in model as the tests use it, the calls are counted and every estimate is zero.)

What to know:

- **A ceiling warns, it blocks nothing.** From 80 percent of it the commands and the panel say
  WARNING, from 100 percent OVER THE CEILING; the archivist goes on filing. The month is the
  calendar month, in UTC.
- **What the estimate leaves out:** a call that failed before an answer; a call whose model is
  not in the price table (counted under « no price », adding nothing); and what only the
  provider knows: its rounding, cached or discounted tokens, taxes. On 2026-12-02 a real run's
  estimates were recomputed by hand from the tokens and agree with the table; they were never
  compared with an invoice.
- **The prices** are in `archivist/assistant/llm.py`, with the day they were read; the command
  prints that day. A model the table does not know is not guessed.
- **No sum by user:** a usage event holds the kind of call, the model and the tokens, not who
  caused the call.
- A project cannot be named `ceiling` for this command: `archivist costs ceiling` is read as the
  ceiling's command.

## data and backups

| Command | What it does | Options |
|---|---|---|
| `data PROJECT` | where a Brain's data is: the folder, the database and its size, the counts, the schema version | |
| `backups list PROJECT` | the backups of a Brain, newest first | `--verify`: reopen and check each one now |
| `backups create PROJECT` | makes a backup now and checks that it reads back | |
| `backups verify PROJECT ID` | reopens one backup and checks it in full | `ID`: the backup's id, or `latest` |
| `backups restore PROJECT ID` | replaces what a Brain holds by what a backup held | `ID` or `latest`; `--yes`: do not ask (needed when there is no terminal to ask in) |

A restore asks first and says what is replaced. The engine checks the backup, then keeps a
safety copy of the present content (a backup of kind `before-restore`, which can be restored in
turn), and goes on running on the restored data.

## serve

`archivist serve` runs **one** engine in the foreground, configured by `ARCHIVIST_*` environment
variables: what the bare `archivist` command did before the panel existed. It needs
`ARCHIVIST_API_TOKEN`. See [engine-api.md](engine-api.md) and
[configuration.md](configuration.md). `python -m archivist` does the same.

## Without uv

```bash
python3 -m venv .venv
.venv/bin/pip install .
.venv/bin/archivist
```

This installs the same five direct dependencies at their exact versions, but the packages they
pull in are not taken from the lock and not hash-checked.
