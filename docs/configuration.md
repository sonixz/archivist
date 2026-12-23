# Configuration

Reference: the environment variables, the home folder and its files, and the model. There is no
configuration file: every setting comes from the environment. `.env.example` at the root
documents each variable; the engine does not read that file.

## Two ways to run

**With the panel and the plain commands**, the only variable that matters is `ARCHIVIST_HOME`:
the manager's home. The manager itself sets the address (always 127.0.0.1), the port, the data
folder, the owner token and the instance id of every engine it starts: what the shell holds
under those five names is ignored. The other variables (the model key, the stand-in provider,
backups, OCR) are inherited by the engines from the command that starts them.

**With `archivist serve`** (one engine by hand, see [engine-api.md](engine-api.md)) every
variable below applies as written, and a missing or invalid value stops the start with one line
per problem, naming the variable.

## Variables

| Variable | Default | |
|---|---|---|
| `ARCHIVIST_API_TOKEN` | required by `serve` | The owner's token, 16 characters or more. Not needed with the panel: the manager makes one per engine. |
| `ARCHIVIST_HOST` | `127.0.0.1` | A loopback address only (`127.0.0.1`, `::1`, `localhost`). Anything else is refused. |
| `ARCHIVIST_PORT` | `8765` | 1 to 65535. The manager gives each project its own (8765, then the next free one). |
| `ARCHIVIST_HOME` | `$XDG_DATA_HOME/archivist` or `~/.local/share/archivist` | The manager's home; with `serve`, the data folder of the one Brain. Point `serve` at a Second Brain GD data folder to open that Brain (stop the desktop app first; this was not tried on a real one). |
| `ARCHIVIST_INSTANCE_ID` | random | Shown by `GET /health`, to tell two engines apart. |
| `OPENAI_API_KEY` | none | The model key, when it is not saved in the Brain. A key saved in a Brain wins over it. |
| `ARCHIVIST_KEY_SOURCE` | `any` | `brain`: only the key saved in the Brain is used, and `OPENAI_API_KEY` is left alone (a shell can hold it for another tool). `any`: the saved key, else the variable. Any other value stops the start. |
| `ARCHIVIST_ASSISTANT_PROVIDER` | none | `fake`: the stand-in model of the tests. No key, no outside call. |
| `ARCHIVIST_FAKE_DELAY_MS` | none | With the stand-in only. Milliseconds it waits before each answer, as a real model call takes time. |
| `ARCHIVIST_FAKE_TITLES` | none | With the stand-in only. `rename`: it rewrites the title of what it files, as a real model does. |
| `ARCHIVIST_BACKUPS` | on | `off`: no automatic backup (by default one is made a minute after the start, then whenever the last one is older than a day). |
| `ARCHIVIST_SEED` | the short guide | What a new Brain starts with. `none`: its Inbox and no guide, for good. `demo`: the tests' demo content. Without it, a Brain that still holds the French guide of before 2026-12-23 exactly as it was written gets the guide of today in its place, once; with `none`, no guide is written. |
| `ARCHIVIST_OCR`, `ARCHIVIST_OCR_PAGES` | Tesseract when installed | `off`, `fake` or `recorded` (replays the JSON file named by `ARCHIVIST_OCR_PAGES`). |

Each `ARCHIVIST_<NAME>` is also read as `SBGD_<NAME>`, its name in Second Brain GD, when the new
one is not set.

## The home folder

```text
<home>/                          ~/.local/share/archivist unless ARCHIVIST_HOME says otherwise
├── manager/
│   ├── projects.json            the list of projects: name, folder, port
│   ├── panel.json               the panel's theme
│   ├── tokens/<project>.token   the owner token of a running engine; removed at its stop
│   └── logs/<project>.log       what the engine of a project printed
└── brains/
    └── <project>/               the data folder of one Brain
        ├── data/second_brain.sqlite3   the database
        ├── originals/           the files and pages items were made from, byte for byte
        ├── backups/             the backups, unless another destination was set
        ├── secrets/             the model key, when one was saved in this Brain
        ├── mcp/<id>.token       a copy of each user's token, for the stdio relay
        ├── runtime/server.json  the port and pid of the engine while it runs
        └── logs/
```

With `archivist serve`, the home is the data folder itself: `data/`, `originals/` and the rest
sit directly in it. The panel offers to adopt such a Brain as a project, where it is.

### Permissions

The manager creates the home, `manager/`, `manager/tokens/`, `manager/logs/`, `brains/` and each
Brain's folder readable by you only (mode 0700). Inside, the files that hold a secret are
readable by you only (mode 0600): the owner tokens, the users' tokens under `mcp/`, the model
key under `secrets/`, the engines' output. The database and the originals have ordinary
permissions inside a folder only you can enter.

That keeps other accounts of the machine out. It does not keep one Brain from another: every
engine runs as you and can read every folder. See [SECURITY.md](../SECURITY.md).

### Secrets, and what shows them

- **The owner token of an engine** is made by the manager at each start, given to the engine
  through its environment and removed when the engine is stopped. It is never shown, printed or
  logged, and you never need it.
- **A user's token** (`sbmcp_…`) is shown once, when the user is created. The database keeps
  only its hash. The copy under `mcp/` is removed when the user is revoked.
- **The model key** is never shown, printed, logged or stored by the manager. The engine keeps
  it under `secrets/`.

## The model

The archivist files items with a model of OpenAI's API, with your own key. Give it to one Brain
from the panel (its Archivist tab, `k`) or with `archivist key set <project>`: the engine asks
the provider whether the key is accepted for the model it files with, refuses a rejected key
with the provider's reason and keeps nothing of it, and keeps an accepted one in a private file
of that Brain's data folder. If the provider cannot be reached, or answers that the model or the
quota is the problem, the engine keeps the key and the panel says the check could not confirm
it.

Or export `OPENAI_API_KEY` before opening the panel or starting a Brain: each engine inherits
the environment of the command that starts it. The Archivist tab and `archivist key status` say
which of the two a Brain uses, never the value; so does the first line an engine prints at its start. To
keep a key of the shell from being used, set `ARCHIVIST_KEY_SOURCE=brain`: each Brain then uses only the
key saved in it.

**Without a key nothing is lost:** a proposed or captured item is created, stays in the Inbox
with a line that says so, and search by words finds it. Once a model is there, the engine files
what waited without being asked: when it starts, and when a key is saved (the panel shows the
Inbox count go down). It takes 25 items at most each time (one model call each), the oldest
first; the rest waits for the next start.

**To see the filing without a key or any outside call**, start with the stand-in:

```bash
ARCHIVIST_ASSISTANT_PROVIDER=fake uv run archivist
```

It is the deterministic stand-in the tests use. The archivist's prompt and its receipts are in
French for now.

**What was tried:** the tests enter, test and remove a key with made-up keys and a stub of the
provider on the same computer (`tools/stub_provider.py`). The commands were also run against the
real provider; the panel's key dialog was not.
