# Loop 005 in a real terminal: capture a note, a file, a folder, a web address

What the intake routes of the engine do (tried by hand before anything was designed), then the commands and the
panel of Loop 005 used on 2026-12-01 from the working tree of that loop, on Linux (WSL2, uv, Python 3.12.3 in the
repository's `.venv`). Everything in « the run » happened in a real terminal emulator (tmux 3.4,
`TERM=xterm-256color`, 100 columns by 30 lines unless said otherwise), driven by key presses sent to that terminal,
not by the tests' pilot. Each `text` block is the terminal's screen at that moment (`tmux capture-pane`), runs of
blank lines shortened; each `console` block is a command typed at the shell's prompt with what it printed and its
exit code. A small script typed the commands and pressed the keys, and waited for the screen between them.

The model is the stand-in everywhere (`ARCHIVIST_ASSISTANT_PROVIDER=fake`): **no real model was called, no real
key was used or looked for, and no address outside this computer was fetched.** The stand-in files a note in a
place named after a long word of its title, and a file or a page in « Articles »; its receipts are the sentences
the engine writes when the model gives none, in French. What a real model decides, in which words, is the
piloting session's trial.

Three homes, all under one temporary folder made for this run (`/tmp/arch005-gIpw`, removed afterwards), on ports
the manager found free above 8765; nothing of `~/.local/share/archivist` was read or written:

- **Home A**: the real command, `uv run archivist`. A note, a file, a folder, refusals, a duplicate, then the panel
  at 100 x 30 and at 80 x 24.
- **Home B**: a web address. The engine refuses local addresses, so the page of a server on this computer is
  captured through `tools/archivist_local_pages.py` (the same command, engines that accept that one address more).
- **Home C**: a Brain with no model, then a key (the provider stub and the made-up key of Loop 004).

Before each capture was written it was searched for the engines' owner tokens (read from their private files by
the script, never printed) and for the made-up key: none was found in any of the 27 screens and 41 commands; a
capture holding one would have stopped the run. In the captures, the repository's folder is `<repository>`.

## What each intake route does today

Tried by hand on a throwaway Brain, with the stand-in model and with no model, through the manager's HTTP client
(the owner token never printed). This is what the design rests on.

| Route | What it does and returns | Does the archivist file it? | In the background? | What it refuses | A duplicate? | The journal |
|---|---|---|---|---|---|---|
| `POST /brain/notes` | makes a note in the Inbox; 201 with the note | **no**: it stays in the Inbox, and nothing files it later either | no: answered in 0.02 s | an empty title, a title over 300 characters, a text over 200,000 (422, with a list and no sentence) | **not detected**: the same note twice is two items | **nothing**: no entry, no author |
| `POST /sources/file` | reads the file at a path of this machine, keeps a copy under `originals/`, indexes its whole text, makes an item whose text is a **summary** by the model (without a model: the first 600 characters) and « Source: path »; 201 with the document's row, `note_id`, `original` | **no**: the item is left in the Inbox | no: the request lasts as long as the reading and the summary (a `job` id can be polled at `/sources/progress/{job}`; it matters for scanned pages only) | no file at the path, or a folder; a type outside its 17 suffixes; more than 15 MB; less than 20 characters of text; a scanned PDF with no OCR and no model (422, one sentence each) | **yes**, by the hash of the text read: 201 with `duplicate: true` and the first item, whatever the file's name | **nothing** in the journal (one line in the engine's events) |
| `POST /sources/url` | fetches the address (20 s, 15 MB), keeps the page as the original, then as for a file; the title is the page's `<title>`, or the host for plain text | **no** | no | anything but `http(s)`; a host that resolves to a loopback, private, link-local, reserved or multicast address, **or does not resolve** (« this address points to a local or private network »); an HTTP error or no answer (« cannot download the page: … »); less than 20 characters of text | **yes**, the same text | **nothing** |
| `POST /assistant/classify/{id}` | the archivist files one item: `applied` with the place, the themes and a receipt, or not applied with its question | **this is the archivist** | no: one model call inside the request | 409 with no model; 404 for an unknown item; 502 when the model fails | | `filed`, with no author: shown as « assistant » |
| `POST /brain/import/scan` | counts a folder **of Markdown notes** (an Obsidian or Logseq vault): notes, links, the places its folders would become, the other documents it only lists, an estimate of the cost of reading them for search | | no | a folder that does not exist | says what is new, changed, the same on a second scan | nothing |
| `POST /brain/import/run` | imports those notes as a « layer », in one transaction: places are made **from the folder names**, not by the archivist; `.txt`, `.pdf` and other documents are not taken | **no** (filed by folder) | no | a folder with no Markdown note | a second run changes nothing | nothing |
| `POST /brain/import/stop` | the import under way ends at its next file, and **nothing of it stays** | | | | | |

What follows from it:

- **None of the three intake routes goes through the archivist.** The manager calls the intake route, then
  `POST /assistant/classify/{id}`: two requests, the second one being exactly what files an agent's proposal.
- **The journal named nobody** for an owner's note, file or page. The engine now takes `capture: true` on the three
  routes and writes « created », by « owner » (see « What changed in the engine »).
- **A folder is not `/brain/import`**: that route files by folder name around the archivist, takes only Markdown,
  and its stop leaves nothing. The manager walks the folder itself (it is on the same machine), counts by the
  suffixes the engine says it reads (`GET /sources`), and gives the files one by one to `/sources/file`. The
  count, the progress and the stop are the manager's; what was taken before a stop stays.
- **With no model, a capture was never filed later**: the engine filed what agents had proposed when a key was
  saved, not what the owner had typed. It now takes the owner's captures too.
- **The engine refuses local addresses**, and that was left as it is: the tests and Home B use an engine started
  from `tools/`, outside the package, that accepts one local address more.

## What changed in the engine

Three small things, each with a test (`tests/python/test_manager_capture.py`):

1. `POST /brain/notes`, `/sources/file` and `/sources/url` take an optional `capture: true`. With it, and when an
   item was really made (not for a duplicate), the engine writes one journal entry, « created », whose author is
   `owner`, with the reason « captured by the owner (note | file | web address) ». Without it the routes do what
   they did: nothing is journaled.
2. What waits for the archivist when a key is saved or the engine starts now includes the owner's captures: an
   item still in the Inbox, with that journal entry (not undone), which the archivist has never looked at. An item
   it left in the Inbox with a question is not taken again.
3. Nothing else. No migration, no new route, and the fetch of an address refuses what it refused.

One addition on the manager's side that is not capture: `archivist items search` and the Library's search also ask
the engine for the passages of the documents it has read (`GET /sources/search`, an existing route), because an
item made from a file or a page holds a summary and was otherwise not found by the words of its own document. Such
a result says « document ».

# The run

## Home A: the real command, the stand-in model

Every model call of the stand-in is slowed to a second and a half (`ARCHIVIST_FAKE_DELAY_MS=1500`), so that the terminal shows what a person sees while a real model answers.

```console
$ env -i HOME=/tmp/arch005-gIpw/user PATH=<folder of uv>:/usr/bin:/bin UV_CACHE_DIR=<uv's cache> LANG=C.UTF-8 TERM=xterm-256color UV_PROJECT_ENVIRONMENT=<repository>/.venv ARCHIVIST_HOME=/tmp/arch005-gIpw/home-a ARCHIVIST_ASSISTANT_PROVIDER=fake ARCHIVIST_FAKE_DELAY_MS=1500 ARCHIVIST_BACKUPS=off bash --noprofile --norc
$ cd <repository>
```

### The commands

```console
$ uv run archivist projects create "Research"
Created Research (research): running on http://127.0.0.1:8766
Its Brain is in /tmp/arch005-gIpw/home-a/brains/research
MCP address for agents: http://127.0.0.1:8766/mcp
[exit 0]
$
```

A note, its text given on the command line. The archivist files it at once: no approval, and the journal names the owner.

```console
$ uv run archivist capture note research --title "Garden compost" --text "Compost needs air and water. Turn the heap every two weeks in summer."
Filed: « Garden compost » in Resources › Garden (a new place) · themes: garden
Receipt: « Garden compost » classé dans Ressources › Garden. Nouvelle place créée.
Journal: created by owner; filed by the archivist
Item: 0c2368a6f4f14d35   (archivist items show research 0c2368a6f4f14d35)
[exit 0]
$
```

A note from standard input, not Latin, with no title: its first line is the title.

```console
$ uv run archivist capture note research < /tmp/arch005-gIpw/files/draft.txt
Filed: « お茶の淹れ方 » in Resources › お茶の淹れ方 (a new place) · themes: お茶の淹れ方
Receipt: « お茶の淹れ方 » classé dans Ressources › お茶の淹れ方. Nouvelle place créée.
Journal: created by owner; filed by the archivist
Item: f8ae5f26fed04e9e   (archivist items show research f8ae5f26fed04e9e)
[exit 0]
$
```

The first note, as the Brain holds it.

```console
$ uv run archivist items show research 0c2368a6f4f14d35
Garden compost
Place: Resources › Garden · type: note
Themes: garden
Origin: typed
Captured by: the owner
Created: 2026-12-01T18:00:36 · changed: 2026-12-01T18:00:38
Receipt: « Garden compost » classé dans Ressources › Garden. Nouvelle place créée.
Links to: Comment le Brain classe (2ecd6bf11e904d8c)

Compost needs air and water. Turn the heap every two weeks in summer.

#garden
[exit 0]
$
```

A note the archivist cannot place (the stand-in asks a question for a title with « ??? »): it stays in the Inbox, with the question.

```console
$ uv run archivist capture note research --title "A loose end ???" --text "Nobody said what this is for."
In the Inbox: « A loose end ??? ». Not filed: the archivist asks: C'est pour quel projet?
Receipt: Reçu « A loose end ??? ». Je le laisse dans l'Inbox: C'est pour quel projet?
Journal: created by owner
Item: 734c4c71cf0d47a1   (archivist items show research 734c4c71cf0d47a1)
[exit 0]
$
```

A Markdown file by its path. The original is kept in the Brain's folder.

```console
$ uv run archivist capture file research /tmp/arch005-gIpw/files/notes/sourdough.md
Filed: « sourdough » in Resources › Articles (a new place) · themes: sourdough
Receipt: « sourdough » classé dans Ressources › Articles. Nouvelle place créée.
Original kept: /tmp/arch005-gIpw/home-a/brains/research/originals/2f/2f40aa5544302ec0ee089a270ca5f7fef393d23c924a313bb6e6d27fb369f2b5.md
Journal: created by owner; filed by the archivist
Item: 5dba06aca48e42ec   (archivist items show research 5dba06aca48e42ec)
[exit 0]
$
```

The original is the file, byte for byte.

```console
$ cmp /tmp/arch005-gIpw/files/notes/sourdough.md /tmp/arch005-gIpw/home-a/brains/research/originals/2f/2f40aa5544302ec0ee089a270ca5f7fef393d23c924a313bb6e6d27fb369f2b5.md && echo identical
identical
[exit 0]
$
```

The same file again: said to be there already, nothing added, exit code 1.

```console
$ uv run archivist capture file research /tmp/arch005-gIpw/files/notes/sourdough.md
Already in this Brain: « sourdough », in Resources › Articles. The engine has read the same text before; nothing was added.
Original kept: /tmp/arch005-gIpw/home-a/brains/research/originals/2f/2f40aa5544302ec0ee089a270ca5f7fef393d23c924a313bb6e6d27fb369f2b5.md
Journal: created by owner; filed by the archivist
Item: 5dba06aca48e42ec   (archivist items show research 5dba06aca48e42ec)
[exit 1]
$
```

Refusals: one line each, exit code 1, nothing added.

```console
$ uv run archivist capture file research /tmp/arch005-gIpw/files/notes/nowhere.md
archivist: /tmp/arch005-gIpw/files/notes/nowhere.md was not taken: no file at this path: check it
[exit 1]
$
```

```console
$ uv run archivist capture file research /tmp/arch005-gIpw/files/committee/plan.dwg
archivist: plan.dwg was not taken: unsupported file type .dwg; supported: .csv, .docx, .gif, .htm, .html, .jpeg, .jpg, .json, .log, .markdown, .md, .org, .pdf, .png, .rst, .txt, .webp
[exit 1]
$
```

```console
$ uv run archivist capture file research /tmp/arch005-gIpw/files/committee/03-blank.txt
archivist: 03-blank.txt was not taken: no readable text in it (an empty file, or pages that are pictures)
[exit 1]
$
```

```console
$ uv run archivist capture url research example.org/page
archivist: a web address starts with http:// or https:// (for example https://example.org/page): nothing was fetched
[exit 1]
$
```

A local address, with the real engine: refused, and nothing is fetched (the test server was not asked; see Home B).

```console
$ uv run archivist capture url research http://127.0.0.1:8811/pruning
archivist: http://127.0.0.1:8811/pruning was not taken: the engine fetches public addresses only: this one is local or private, or its name does not resolve
[exit 1]
$
```

A folder: the count first. `--dry-run` stops there.

```console
$ uv run archivist capture folder research /tmp/arch005-gIpw/files/committee --dry-run
4 files would be taken from /tmp/arch005-gIpw/files/committee; 1 would not.
  not taken: plan.dwg: a type the engine does not read (.dwg)
Each file is two model calls with this Brain's model (a summary, then the filing); the engine gives no estimate of their cost.
Nothing was taken (--dry-run).
[exit 0]
$
```

Without a terminal to ask in and without `--yes`, nothing is taken.

```console
$ uv run archivist capture folder research /tmp/arch005-gIpw/files/committee < /dev/null
archivist: 4 files would be taken from /tmp/arch005-gIpw/files/committee; 1 would not: give --yes to take them without a terminal to ask in (or --dry-run to see the count)
[exit 1]
$
```

In the terminal it asks; `y` takes the files, one line each. One file was refused: exit code 1.

```console
$ uv run archivist capture folder research /tmp/arch005-gIpw/files/committee
4 files would be taken from /tmp/arch005-gIpw/files/committee; 1 would not.
  not taken: plan.dwg: a type the engine does not read (.dwg)
Each file is two model calls with this Brain's model (a summary, then the filing); the engine gives no estimate of their cost.
Take 4 files into research? [y/N] y
[1/4] 01-bins.md: Filed: « 01-bins » in Resources › Articles · themes: 01-bins
[2/4] 02-seeds.txt: Filed: « 02-seeds » in Resources › Articles · themes: 02-seeds
[3/4] 03-blank.txt: not taken: no readable text in it (an empty file, or pages that are pictures)
[4/4] minutes/04-march.md: Filed: « 04-march » in Resources › Articles · themes: 04-march
3 of 4 files taken (3 filed, 0 in the Inbox) · 2 refused.
  not taken: plan.dwg: a type the engine does not read (.dwg)
  not taken: 03-blank.txt: no readable text in it (an empty file, or pages that are pictures)
[exit 1]
$
```

The same folder again: everything readable is already there.

```console
$ uv run archivist capture folder research /tmp/arch005-gIpw/files/committee --yes
[1/4] 01-bins.md: Already in this Brain: « 01-bins », in Resources › Articles. The engine has read the same text before; nothing was added.
[2/4] 02-seeds.txt: Already in this Brain: « 02-seeds », in Resources › Articles. The engine has read the same text before; nothing was added.
[3/4] 03-blank.txt: not taken: no readable text in it (an empty file, or pages that are pictures)
[4/4] minutes/04-march.md: Already in this Brain: « 04-march », in Resources › Articles. The engine has read the same text before; nothing was added.
0 of 4 files taken (0 filed, 0 in the Inbox) · 3 already there · 2 refused.
  not taken: plan.dwg: a type the engine does not read (.dwg)
  not taken: 03-blank.txt: no readable text in it (an empty file, or pages that are pictures)
[exit 1]
$
```

With `--json`: one document.

```console
$ uv run archivist capture note research --json --title "Hedges" --text "Not while the birds nest: cut after the end of August."
{
  "brain": "research",
  "kind": "note",
  "given": "Hedges",
  "item": "f1ad520d33524ab6",
  "title": "Hedges",
  "outcome": "filed",
  "duplicate": false,
  "filed": true,
  "place": "Resources › Hedges",
  "place_id": "9ecc4fe2aad64681",
  "new_place": true,
  "themes": [
    "hedges"
  ],
  "question": "",
  "reason": "",
  "receipt": "« Hedges » classé dans Ressources › Hedges. Nouvelle place créée.",
  "original": null,
  "journal": [
    {
      "author": "owner",
      "what": "created",
      "at": "2026-12-01T18:01:07.298Z"
    },
    {
      "author": "assistant",
      "what": "filed",
      "at": "2026-12-01T18:01:08.815Z"
    }
  ],
  "words": "Filed: « Hedges » in Resources › Hedges (a new place) · themes: hedges"
}
[exit 0]
$
```

```console
$ uv run archivist places research
KIND       PLACE            ITEMS  AREA  ID
Inbox      Inbox            1            inbox
Resources  Articles         4            38c7b0768a2c4f87
Resources  Garden           1            c6b659a4ff444d0d
Resources  Getting started  0            24b7b8845a6645ad
Resources  Hedges           1            9ecc4fe2aad64681
Resources  お茶の淹れ方           1            72e97e63f2a948a1
[exit 0]
$
```

The words of the file itself (its item holds a summary) are found, and the line says where: « document ».

```console
$ uv run archivist items search research fridge overnight
1 item for « fridge overnight » (search by meaning is on: items close in meaning come first, then those that hold the words)
ID                TITLE      PLACE                 FOUND BY  WHERE
5dba06aca48e42ec  sourdough  Resources › Articles  document  # Overnight sourdough 500 g flour, 375 g water, 10 g salt, 100 g start
[exit 0]
$
```

### The panel, 100 x 30

`uv run archivist`: the Brain, running, with what the commands gave it.

```text
 Archivist 0.1.0 · Brains                                                    local only · 127.0.0.1

 ╭─────────────────────╮ ╭──────────────────────╮ ╭──────────────────────╮ ╭──────────────────────╮
 │ System              │ │ Ports                │ │ Archivist            │ │ Waiting for you      │
 │ 1 of 1 Brain up     │ │ 8766                 │ │ can file             │ │ nothing waits        │
 │ 127.0.0.1 only      │ │ one per Brain        │ │ stand-in model       │ │                      │
 ╰─────────────────────╯ ╰──────────────────────╯ ╰──────────────────────╯ ╰──────────────────────╯

 Brain                 State        Address          Items   Inbox   Waiting   Memory     Up
 Research              ● running    127.0.0.1:8766   8       1       0         50.8 MB    38 s


 ──────────────────────────────────────────────────────────────────────────────────────────────────
  Research · data in /tmp/arch005-gIpw/home-a/brains/research
  Address for agents: http://127.0.0.1:8766/mcp   pid 3336768

 ⏎ Open  ? Keys  n New project  x Stop  r Remove from list  e Environment  q Quit  ^t Theme
```

Enter: the Overview. The bottom line offers `a Capture`.

```text
 Archivist 0.1.0 · Research                      ● running · 127.0.0.1:8766 · pid 3336768 · 50.8 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
╸━━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 ╭────────────────╮ ╭─────────────────╮ ╭────────────────╮ ╭─────────────────╮ ╭─────────────────╮
 │ 8 items        │ │ 1 in the Inbox  │ │ 6 places       │ │ 10 links        │ │ 0 waiting       │
 ╰────────────────╯ ╰─────────────────╯ ╰────────────────╯ ╰─────────────────╯ ╰─────────────────╯

 Places                                   Latest items
  Place                Kind      Items     Title                         Place        Changed
  Articles             resource  4         Hedges                        Hedges       2026-12-01
  Garden               resource  1         04-march                      Articles     2026-12-01
  Hedges               resource  1         02-seeds                      Articles     2026-12-01
  Inbox                inbox     1         01-bins                       Articles     2026-12-01
  お茶の淹れ方         resource  1         sourdough                     Articles     2026-12-01
  Getting started      resource  0         A loose end ???               Inbox        2026-12-01
                                           お茶の淹れ方                  お茶の淹れ   2026-12-01
                                           Garden compost                Garden       2026-12-01

                                          Inbox: 1 item not filed yet
                                           Title                         Type         Changed
                                           A loose end ???               note         2026-12-01


 ? Keys  esc Back  1-7 Tabs  a Capture  x Stop  ^t Theme
```

`a`: the capture dialog. One choice.

```text
 Archivist 0.1.0 · Research                      ● running · 127.0.0.1:8766 · pid 3336768 · 51.3 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
╸━━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 ╭────────────────╮ ╭─────────────────╮ ╭────────────────╮ ╭─────────────────╮ ╭─────────────────╮
 │ 8 items  ╭──────────────────────────────────────────────────────────────────────────╮ng       │
 ╰──────────│                                                                          │─────────╯
            │  Give something to Research                                              │
 Places     │                                                                          │
  Place     │  What is it? The archivist files it at once: your own capture needs no   │anged
  Articles  │  approval.                                                               │26-12-01
  Garden    │  ▊▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▎  │26-12-01
  Hedges    │  ▊ note    a note typed here                                          ▎  │26-12-01
  Inbox     │  ▊ file    a file of this computer, by its path                       ▎  │26-12-01
  お茶の淹れ│  ▊ folder  a folder: every file it holds that the engine can read     ▎  │26-12-01
  Getting st│  ▊ url     a web address: the engine fetches the page                 ▎  │26-12-01
            │  ▊▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▎  │26-12-01
            │                                                                          │26-12-01
            │                                                                          │
            │                                                                          │
            │  ↑ ↓ choose · Enter confirm · Esc close                                  │anged
            │                                                                          │26-12-01
            ╰──────────────────────────────────────────────────────────────────────────╯


 esc Back, or close
```

Enter chooses « note »; the title, Enter, two typed lines, then three pasted lines (accents, Japanese, Arabic) with tmux's bracketed paste, as a terminal's clipboard gives them.

```text
 Archivist 0.1.0 · Research                      ● running · 127.0.0.1:8766 · pid 3336768 · 51.4 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
╸━━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
            ╭──────────────────────────────────────────────────────────────────────────╮
 ╭──────────│                                                                          │─────────╮
 │ 8 items  │  Give something to Research                                              │ng       │
 ╰──────────│                                                                          │─────────╯
            │  A note: its title (it may stay empty: the first line is used), Enter,   │
 Places     │  then its text.                                                          │
  Place     │                                                                          │anged
  Articles  │  ▊▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▎  │26-12-01
  Garden    │  ▊  Winter walks                                                      ▎  │26-12-01
  Hedges    │  ▊▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▎  │26-12-01
  Inbox     │  ▊▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▎  │26-12-01
  お茶の淹れ│  ▊ terminal's clipboard:                                              ▎  │26-12-01
  Getting st│  ▊ Ünïcödé — « guillemets » €                                      ▆▆ ▎  │26-12-01
            │  ▊ 庭の堆肥には空気と水が必要です。                                   ▎  │26-12-01
            │  ▊ ملاحظة عن الحديقة                                                  ▎  │26-12-01
            │  ▊▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▎  │
            │                                                                          │
            │                                                                          │anged
            │                                                                          │26-12-01
            │  Enter next field · Ctrl+S give it to the archivist · Esc back           │
            │                                                                          │
            ╰──────────────────────────────────────────────────────────────────────────╯


 esc Back, or close  ^s Give the note to the archivist
```

`Ctrl+S`: the window says what the Brain is doing and counts the seconds.

```text
 Archivist 0.1.0 · Research                      ● running · 127.0.0.1:8766 · pid 3336768 · 51.5 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
╸━━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 ╭────────────────╮ ╭─────────────────╮ ╭────────────────╮ ╭─────────────────╮ ╭─────────────────╮
 │ 9 items        │ │ 2 in the Inbox  │ │ 6 places       │ │ 10 links        │ │ 0 waiting       │
 ╰────────────────╯ ╰─────────────────╯ ╰────────────────╯ ╰─────────────────╯ ╰─────────────────╯

 Places                                   Latest items
  Place     ╭──────────────────────────────────────────────────────────────────────────╮anged
  Articles  │                                                                          │26-12-0
  Inbox     │  Capture · Research                                                      │26-12-0
  Garden    │                                                                          │26-12-0
  Hedges    │  A note: Winter walks                                                    │26-12-0
  お茶の淹れ│  The Brain receives the note, then the archivist files it… 0 s           │26-12-0
  Getting st│  Busy, not frozen: this window answers; the Brain is at work.            │26-12-0▄▄
            │                                                                          │26-12-0
            │  Esc close this window (the capture goes on in the Brain)                │     ▏
            │                                                                          │
            ╰──────────────────────────────────────────────────────────────────────────╯
                                           Title                         Type         Changed
                                           Winter walks                  note         2026-12-01
                                           A loose end ???               note         2026-12-01


 ? Keys  esc Close
```

A second and a half later: where the archivist filed it, in its words, and who the journal names.

```text
 Archivist 0.1.0 · Research                      ● running · 127.0.0.1:8766 · pid 3336768 · 51.5 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
╸━━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 ╭────────────────╮ ╭─────────────────╮ ╭────────────────╮ ╭─────────────────╮ ╭─────────────────╮
 │ 9 items        │ │ 1 in the Inbox  │ │ 7 places       │ │ 11 links        │ │ 0 waiting       │
 ╰──────────╭──────────────────────────────────────────────────────────────────────────╮─────────╯
            │                                                                          │
 Places     │  Capture · Research                                                      │
  Place     │                                                                          │anged
  Articles  │  A note: Winter walks                                                    │26-12-0
  Garden    │  Filed in Resources › Winter (a new place)                               │26-12-0
  Hedges    │  Item               « Winter walks »                                     │26-12-0
  Inbox     │  Themes             winter                                               │26-12-0
  Winter    │  The archivist says « Winter walks » classé dans Ressources › Winter.    │26-12-0
  お茶の淹れ│  Nouvelle place créée.                                                   │26-12-0▄▄
  Getting st│  Journal            created by you (owner) · filed by the archivist      │26-12-0
            │                                                                          │     ▏
            │                                                                          │
            │  Enter open it in the Library · Esc close                                │
            │                                                                          │anged
            ╰──────────────────────────────────────────────────────────────────────────╯26-12-01


 ⏎ Open it in the Library  ? Keys  esc Close
```

`?`: the keys of this window.

```text
 Archivist 0.1.0 · Research                      ● running · 127.0.0.1:8766 · pid 3336768 · 51.5 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
╸━━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 ╭────────────────╮ ╭─────────────────╮ ╭────────────────╮ ╭─────────────────╮ ╭─────────────────╮
 │ 9 items        │ │ 1 in the Inbox  │ │ 7 places       │ │ 11 links        │ │ 0 waiting       │
 ╰──────────╭──────────────────────────────────────────────────────────────────────────╮─────────╯
            │                                                                          │
 Places     │  Capture · Research                                                      │
  Place     │                                                                          │anged
  Articles  ╭──────────────────────────────────────────────────────────────────────────╮26-12-0
  Garden    │                                                                          │26-12-0
  Hedges    │  Keys · Capture · Research                                               │26-12-0
  Inbox     │                                                                          │26-12-0
  Winter    │        ⏎  Open it in the Library                                         │26-12-0
  お茶の淹れ│      esc  Close                                                          │26-12-0▄▄
  Getting st│                                                                          │26-12-0
            │                                                                          │     ▏
            ╰──────────────────────────────────────────────────────────────────────────╯
            │  Enter open it in the Library · Esc close                                │
            │                                                                          │anged
            ╰──────────────────────────────────────────────────────────────────────────╯26-12-01


 esc Close
```

Enter: the item in the Library, with the text as typed and pasted.

```text
 Archivist 0.1.0 · Research                      ● running · 127.0.0.1:8766 · pid 3336768 · 51.5 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 Library › Resources › Winter › Winter walks
 ↑ ↓ scroll the text · Tab goes to the linked items · Escape goes back to the list
  Winter walks
  Place               Resources › Winter
  Type                note
  Themes              winter
  Origin              typed
  Captured by         you, the owner · 13:01:17
  Created             13:01:17 · changed 13:01:19
  Receipt             « Winter walks » classé dans Ressources › Winter. Nouvelle place créée.
  ──────────────────── its text (200 characters)
  Forty minutes before breakfast, whatever the weather.
  Typed in the dialog; what follows was pasted from the terminal's clipboard:
  Ünïcödé — « guillemets » €
  庭の堆肥には空気と水が必要です。
  ملاحظة عن الحديقة

  #winter


  Linked and related items (Enter opens one)            How
  Tout faire à la voix                                  this item links to it
  Retrouver et explorer                                 related (0.49)
  Hedges                                                related (0.41)
  Garden compost                                        related (0.41)
 ? Keys  esc Back  1-7 Tabs  a Capture  / Search  i Inbox  x Stop  ^t Theme
```

`a` again, from the Library: a folder, its path typed.

```text
 Archivist 0.1.0 · Research                      ● running · 127.0.0.1:8766 · pid 3336768 · 51.5 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 Library
 9 items in ╭──────────────────────────────────────────────────────────────────────────╮
  Kind      │                                                                          │
  Inbox     │  Give something to Research                                              │
  Resources │                                                                          │
            │  A folder of this computer: its path, then Enter. It is counted first:   │
            │  nothing is taken before you say yes.                                    │
            │                                                                          │
            │  ▊▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▎  │
            │  ▊  /tmp/arch005-gIpw/files/walks                                     ▎  │
            │  ▊▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▎  │
            │                                                                          │
            │                                                                          │
            │                                                                          │
            │  Files it reads: .csv .docx .gif .htm .html .jpeg .jpg .json .log        │
            │  .markdown .md .org .pdf .png .rst .txt .webp. Hidden files are left     │
            │  out.                                                                    │
            │  Enter confirm · Esc back to the choice                                  │
            │                                                                          │
            ╰──────────────────────────────────────────────────────────────────────────╯


 esc Back, or close
```

Enter: the count and the question. Nothing is taken yet.

```text
 Archivist 0.1.0 · Research                      ● running · 127.0.0.1:8766 · pid 3336768 · 51.5 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 Library
 9 items in 6 places and the Inbox · read only · Enter opens a place · / searches
  Kind            Place                           Items   In the area
  Inbox           Inbox                           1       not filed yet
  Resources ╭──────────────────────────────────────────────────────────────────────────╮
            │                                                                          │
            │  Capture · Research                                                      │
            │                                                                          │
            │  A folder: /tmp/arch005-gIpw/files/walks                                 │
            │  6 files would be taken from /tmp/arch005-gIpw/files/walks.              │
            │  Each file is two model calls with this Brain's model (a summary, then   │
            │  the filing); the engine gives no estimate of their cost.                │
            │  Take 6 files into Research?                                             │
            │                                                                          │
            │  y yes, take them · n or Esc take nothing                                │
            │                                                                          │
            ╰──────────────────────────────────────────────────────────────────────────╯


 ? Keys  y Yes, take them  n No  esc Close
```

`y`: the files are taken one after the other; the last one taken is named.

```text
 Archivist 0.1.0 · Research                      ● running · 127.0.0.1:8766 · pid 3336768 · 51.5 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 Library
 10 items in 6 places and the Inbox · read only · Enter opens a place · / searches
  Kind            Place                           Items   In the area
  Inbox     ╭──────────────────────────────────────────────────────────────────────────╮
  Resources │                                                                          │
            │  Capture · Research                                                      │
            │                                                                          │
            │  A folder: /tmp/arch005-gIpw/files/walks                                 │
            │  Taking the folder, one file after the other… 3 s                        │
            │  1 of 6 · walk-1.txt: filed in Resources › Articles                      │
            │                                                                          │
            │   File                      What happened                                │
            │   walk-1.txt                filed in Resources › Articles                │
            │                                                                      ▏   │
            │                                                                          │
            │  x stop after the file under way (what was taken stays)                  │
            │                                                                          │
            ╰──────────────────────────────────────────────────────────────────────────╯


 ? Keys  x Stop  esc Close
```

`x`: it stops after the file under way.

```text
 Archivist 0.1.0 · Research                      ● running · 127.0.0.1:8766 · pid 3336768 · 51.5 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 Library
 10 items in 6 places and the Inbox · read only · Enter opens a place · / searches
  Kind      ╭──────────────────────────────────────────────────────────────────────────╮
  Inbox     │                                                                          │
  Resources │  Capture · Research                                                      │
            │                                                                          │
            │  A folder: /tmp/arch005-gIpw/files/walks                                 │
            │  Taking the folder, one file after the other… 3 s                        │
            │  1 of 6 · walk-1.txt: filed in Resources › Articles                      │
            │  Stopping after the file under way: what was taken stays.                │
            │                                                                          │
            │   File                      What happened                                │
            │   walk-1.txt                filed in Resources › Articles                │
            │                                                                      ▏   │
            │                                                                          │
            │  x stop after the file under way (what was taken stays)                  │
            │                                                                          │
            ╰──────────────────────────────────────────────────────────────────────────╯


 ? Keys  esc Close
```

Stopped: what was taken stays, the rest was not tried.

```text
 Archivist 0.1.0 · Research                      ● running · 127.0.0.1:8766 · pid 3336768 · 51.5 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 Library
 11 items in 6 places and the Inbox · read only · Enter opens a place · / searches
  Kind      ╭──────────────────────────────────────────────────────────────────────────╮
  Inbox     │                                                                          │
  Resources │  Capture · Research                                                      │
            │                                                                          │
            │  A folder: /tmp/arch005-gIpw/files/walks                                 │
            │  2 of 6 files taken (2 filed, 0 in the Inbox) · stopped: 4 files not     │
            │  tried, what was taken stays.                                            │
            │                                                                          │
            │                                                                          │
            │   File                      What happened                                │
            │   walk-1.txt                filed in Resources › Articles                │
            │   walk-2.txt                filed in Resources › Articles                │
            │                                                                      ▏   │
            │                                                                          │
            │  ↑ ↓ choose a file · Enter open its item in the Library · Esc close      │
            │                                                                          │
            ╰──────────────────────────────────────────────────────────────────────────╯


 ⏎ Open it in the Library  ? Keys  esc Close
```

↓ then Enter: the item of the second file, in the Library.

```text
 Archivist 0.1.0 · Research                      ● running · 127.0.0.1:8766 · pid 3336768 · 51.5 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 Library › Resources › Articles › walk-2
 ↑ ↓ scroll the text · Tab goes to the linked items · Escape goes back to the list
  walk-2
  Place               Resources › Articles
  Type                note
  Themes              walk-2
  Origin              file  /tmp/arch005-gIpw/files/walks/walk-2.txt
  Captured by         you, the owner · 13:01:28
  Created             13:01:28 · changed 13:01:30
  Original kept in
  /tmp/arch005-gIpw/home-a/brains/research/originals/d3/d32fc0286b8ecd48c1a57f269a94b10183af2a57
  3fbce419fb72a8538b372dac.txt
  Receipt             « walk-2 » classé dans Ressources › Articles.
  ──────────────────── its text (99 characters)
  Résumé de test.
                                                                                                ▁▁
  - Point A

  Source: /tmp/arch005-gIpw/files/walks/walk-2.txt
  Linked and related items (Enter opens one)            How
  04-march                                              this item links to it
  sourdough                                             related (0.78)
  walk-1                                                related (0.78)
  01-bins                                               related (0.73)
  02-seeds                                              related (0.73)
 ? Keys  esc Back  1-7 Tabs  a Capture  / Search  i Inbox  x Stop  ^t Theme
```

The file choice lists what the engine reads.

```text
 Archivist 0.1.0 · Research                      ● running · 127.0.0.1:8766 · pid 3336768 · 51.5 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 Library
 11 items in╭──────────────────────────────────────────────────────────────────────────╮
  Kind      │                                                                          │
  Inbox     │  Give something to Research                                              │
  Resources │                                                                          │
            │  A file of this computer: its path, then Enter. The engine reads it and  │
            │  keeps a copy as the original.                                           │
            │                                                                          │
            │  ▊▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▎  │
            │  ▊  for example: ~/notes/sourdough.md                                 ▎  │
            │  ▊▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▎  │
            │                                                                          │
            │                                                                          │
            │                                                                          │
            │  The engine reads: .csv .docx .gif .htm .html .jpeg .jpg .json .log      │
            │  .markdown .md .org .pdf .png .rst .txt .webp · 15 MB at most.           │
            │  Enter confirm · Esc back to the choice                                  │
            │                                                                          │
            ╰──────────────────────────────────────────────────────────────────────────╯


 esc Back, or close
```

A path with no file: one line, nothing added.

```text
 Archivist 0.1.0 · Research                      ● running · 127.0.0.1:8766 · pid 3336768 · 51.5 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 Library
 11 items in 6 places and the Inbox · read only · Enter opens a place · / searches
  Kind            Place                           Items   In the area
  Inbox           Inbox                           1       not filed yet
  Resources ╭──────────────────────────────────────────────────────────────────────────╮
            │                                                                          │
            │  Capture · Research                                                      │
            │                                                                          │
            │  A file: /tmp/arch005-gIpw/files/notes/nowhere.md                        │
            │  Not taken.                                                              │
            │  /tmp/arch005-gIpw/files/notes/nowhere.md was not taken: no file at      │
            │  this path: check it.                                                    │
            │  Nothing was added.                                                      │
            │                                                                          │
            │  Esc close                                                               │
            │                                                                          │
            ╰──────────────────────────────────────────────────────────────────────────╯


 ? Keys  esc Close
```

`5`: the Journal names the owner for each capture, and the archivist for each filing.

```text
 Archivist 0.1.0 · Research                      ● running · 127.0.0.1:8766 · pid 3336768 · 51.5 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 21 changes shown, newest first · authors: assistant, owner
 « owner » is you (what you captured), « assistant » the archivist, « mcp:<name> » a user.
  When               Author              What                    Item or reason
  13:01:30           assistant           filed                   walk-2
  13:01:28           owner               created                 walk-2
  13:01:27           assistant           filed                   walk-1
  13:01:25           owner               created                 walk-1
  13:01:19           assistant           filed                   Winter walks
  13:01:17           owner               created                 Winter walks
  13:01:08           assistant           filed                   Hedges
  13:01:07           owner               created                 Hedges
  13:01:05           assistant           filed                   04-march
  13:01:03           owner               created                 04-march
  13:01:02           assistant           filed                   02-seeds
  13:01:00           owner               created                 02-seeds
  13:00:59           assistant           filed                   01-bins
  13:00:57           owner               created                 01-bins
  13:00:47           assistant           filed                   sourdough
  13:00:46           owner               created                 sourdough
  13:00:42           owner               created                 A loose end ???
  13:00:40           assistant           filed                   お茶の淹れ方
  13:00:38           owner               created                 お茶の淹れ方
  13:00:38           assistant           filed                   Garden compost
  13:00:36           owner               created                 Garden compost

 ? Keys  esc Back  1-7 Tabs  x Stop  ^t Theme
```

Back at the shell: the engine is still running, as before this loop.

```console
$ uv run archivist status
Archivist 0.1.0 · home /tmp/arch005-gIpw/home-a · local only (127.0.0.1)
Model: the stand-in model (ARCHIVIST_ASSISTANT_PROVIDER=fake): no key, no outside call
1 Brain, 1 up on port 8766 · the archivist can file · nothing waits for you

NAME      SLUG      STATE    ADDRESS         ITEMS  INBOX  WAITING  MEMORY   PID
Research  research  running  127.0.0.1:8766  11     1      0        51.5 MB  3336768
[exit 0]
$
```

### The panel, 80 x 24

```console
$ env -i HOME=/tmp/arch005-gIpw/user PATH=<folder of uv>:/usr/bin:/bin UV_CACHE_DIR=<uv's cache> LANG=C.UTF-8 TERM=xterm-256color UV_PROJECT_ENVIRONMENT=<repository>/.venv ARCHIVIST_HOME=/tmp/arch005-gIpw/home-a ARCHIVIST_ASSISTANT_PROVIDER=fake ARCHIVIST_BACKUPS=off bash --noprofile --norc
$ cd <repository>
```

The choice at 80 columns.

```text
 Archivist 0.1.0 · Research  ● running · 127.0.0.1:8766 · pid 3336768 · 51.5 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
╸━╭──────────────────────────────────────────────────────────────────────────╮━━
  │                                                                          │
 ╭│  Give something to Research                                              │
 ││                                                                          │
 ╰│  What is it? The archivist files it at once: your own capture needs no   │
  │  approval.                                                               │
 P│  ▊▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▎  │
  │  ▊ note    a note typed here                                          ▎  │
  │  ▊ file    a file of this computer, by its path                       ▎  │
  │  ▊ folder  a folder: every file it holds that the engine can read     ▎  │
  │  ▊ url     a web address: the engine fetches the page                 ▎  │
  │  ▊▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▎  │
  │                                                                          │
  │                                                                          │
  │                                                                          │
  │  ↑ ↓ choose · Enter confirm · Esc close                                  │
  │                                                                          │
  ╰──────────────────────────────────────────────────────────────────────────╯


                                                                ▍
 esc Back, or close
```

The note: both fields, the hint and the keys on one screen.

```text
 A╭──────────────────────────────────────────────────────────────────────────╮B
 O│                                                                          │
╸━│  Give something to Research                                              │━━
  │                                                                          │
 ╭│  A note: its title (it may stay empty: the first line is used), Enter,   │
 ││  then its text.                                                          │
 ╰│                                                                          │
  │  ▊▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▎  │
 P│  ▊  Tide tables                                                       ▎  │
  │  ▊▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▎  │
  │  ▊▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▎  │
  │  ▊ High water at 07:12 and 19:40 on the third of March.               ▎  │
  │  ▊                                                                    ▎  │
  │  ▊                                                                    ▎  │
  │  ▊                                                                    ▎  │
  │  ▊▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▎  │
  │                                                                          │
  │                                                                          │
  │                                                                          │
  │  Enter next field · Ctrl+S give it to the archivist · Esc back           │
  │                                                                          │
  ╰──────────────────────────────────────────────────────────────────────────╯
                                                                ▍
 esc Back, or close  ^s Give the note to the archivist
```

The result at 80 columns.

```text
 Archivist 0.1.0 · Research  ● running · 127.0.0.1:8766 · pid 3336768 · 51.6 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
╸━━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  ╭──────────────────────────────────────────────────────────────────────────╮
 ╭│                                                                          │
 ││  Capture · Research                                                      │
 ╰│                                                                          │
  │  A note: Tide tables                                                     │
 P│  Filed in Resources › Tables (a new place)                               │
  │  Item               « Tide tables »                                      │
  │  Themes             tables                                               │
  │  The archivist says « Tide tables » classé dans Ressources › Tables.     │
  │  Nouvelle place créée.                                                   │
  │  Journal            created by you (owner) · filed by the archivist      │
  │                                                                          │
  │                                                                          │
  │  Enter open it in the Library · Esc close                                │
  │                                                                          │
  ╰──────────────────────────────────────────────────────────────────────────╯
                                           A loose end ???               note


                                                                ▍
 ⏎ Open it in the Library  ? Keys  esc Close
```

A file that is already there, at 80 columns: the long path wraps.

```text
 Archivist 0.1.0 · Research  ● running · 127.0.0.1:8766 · pid 3336768 · 51.6 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
╸━━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 ╭╭──────────────────────────────────────────────────────────────────────────╮
 ││                                                                          │
 ╰│  Capture · Research                                                      │
  │                                                                          │
 P│  A file: /tmp/arch005-gIpw/files/notes/sourdough.md                      │
  │  Already in this Brain: nothing was added.                               │
  │  Item               « sourdough »                                        │
  │  It is in           Resources › Articles                                 │
  │  Why                the engine has read the same text before             │
  │  Journal            created by you (owner) · filed by the archivist      │
  │                                                                          │
  │                                                                          │
  │  Enter open it in the Library · Esc close                                │
  │                                                                          │
  ╰──────────────────────────────────────────────────────────────────────────╯


                                                                ▍
 ⏎ Open it in the Library  ? Keys  esc Close
```

```console
$ uv run archivist projects stop research
Research: stopped (pid 3336768). Port 8766 is free; its data stays in /tmp/arch005-gIpw/home-a/brains/research
[exit 0]
$
```

## Home B: a web address, served on this computer

The engine refuses local addresses (Home A shows it). To capture a page without fetching anything outside, this home runs the same command through `tools/archivist_local_pages.py`: its engines are `tools/engine_local_pages.py`, the real engine that accepts one local address more, the test server's (`python -m tools.local_pages 8811`, started beside the terminal), and refuses every other.

```console
$ env -i HOME=/tmp/arch005-gIpw/user PATH=<folder of uv>:/usr/bin:/bin UV_CACHE_DIR=<uv's cache> LANG=C.UTF-8 TERM=xterm-256color UV_PROJECT_ENVIRONMENT=<repository>/.venv ARCHIVIST_HOME=/tmp/arch005-gIpw/home-b ARCHIVIST_ASSISTANT_PROVIDER=fake ARCHIVIST_BACKUPS=off LOCAL_PAGES_URL=http://127.0.0.1:8811 bash --noprofile --norc
$ cd <repository>
```

```console
$ uv run python tools/archivist_local_pages.py projects create "Orchard"
Created Orchard (orchard): running on http://127.0.0.1:8766
Its Brain is in /tmp/arch005-gIpw/home-b/brains/orchard
MCP address for agents: http://127.0.0.1:8766/mcp
[exit 0]
$
```

The page becomes an item with its title; the page is kept as the original.

```console
$ uv run python tools/archivist_local_pages.py capture url orchard http://127.0.0.1:8811/pruning
Filed: « Winter pruning of apple trees » in Resources › Articles (a new place) · themes: winter
Receipt: « Winter pruning of apple trees » classé dans Ressources › Articles. Nouvelle place créée.
Original kept: /tmp/arch005-gIpw/home-b/brains/orchard/originals/79/7961b509627ed2040630d058424b81f5ab66e33f3d754d22393976a7c3e8a617.html
Journal: created by owner; filed by the archivist
Item: 6c46730f6f0c42e4   (archivist items show orchard 6c46730f6f0c42e4)
[exit 0]
$
```

The original holds the page's text.

```console
$ grep -c 'Cut the crossing branches first' /tmp/arch005-gIpw/home-b/brains/orchard/originals/79/7961b509627ed2040630d058424b81f5ab66e33f3d754d22393976a7c3e8a617.html
1
[exit 0]
$
```

The item's own text is a summary; the words of the page itself are found by the search, which says « document ».

```console
$ uv run python tools/archivist_local_pages.py items search orchard crossing branches
1 item for « crossing branches » (search by meaning is on: items close in meaning come first, then those that hold the words)
ID                TITLE                          PLACE                 FOUND BY  WHERE
6c46730f6f0c42e4  Winter pruning of apple trees  Resources › Articles  document  Winter pruning of apple trees Prune apple trees in late winter, before
[exit 0]
$
```

The same address again.

```console
$ uv run python tools/archivist_local_pages.py capture url orchard http://127.0.0.1:8811/pruning
Already in this Brain: « Winter pruning of apple trees », in Resources › Articles. The engine has read the same text before; nothing was added.
Original kept: /tmp/arch005-gIpw/home-b/brains/orchard/originals/79/7961b509627ed2040630d058424b81f5ab66e33f3d754d22393976a7c3e8a617.html
Journal: created by owner; filed by the archivist
Item: 6c46730f6f0c42e4   (archivist items show orchard 6c46730f6f0c42e4)
[exit 1]
$
```

A page that is not Latin.

```console
$ uv run python tools/archivist_local_pages.py capture url orchard http://127.0.0.1:8811/tea
Filed: « お茶の淹れ方 » in Resources › Articles · themes: お茶の淹れ方
Receipt: « お茶の淹れ方 » classé dans Ressources › Articles.
Original kept: /tmp/arch005-gIpw/home-b/brains/orchard/originals/01/01ca1112e05ec82caafcd6c9a7087dc86a9ab4615c6f3e448a9ae019143f1a14.html
Journal: created by owner; filed by the archivist
Item: 228410f66afe4a36   (archivist items show orchard 228410f66afe4a36)
[exit 0]
$
```

A page of plain text has no title: the engine names it after the host.

```console
$ uv run python tools/archivist_local_pages.py capture url orchard http://127.0.0.1:8811/plain
Filed: « 127.0.0.1 » in Resources › Articles · themes: 127001
Receipt: « 127.0.0.1 » classé dans Ressources › Articles.
Original kept: /tmp/arch005-gIpw/home-b/brains/orchard/originals/c5/c5153cfbabe4ce010bf6a5b2de9ff7436e148e818fc6fa811333149e2a69d35a.txt
Journal: created by owner; filed by the archivist
Item: 32699fa15cad4431   (archivist items show orchard 32699fa15cad4431)
[exit 0]
$
```

An address that answers 404, and an address where nothing listens: one line, no item.

```console
$ uv run python tools/archivist_local_pages.py capture url orchard http://127.0.0.1:8811/no-such-page
archivist: http://127.0.0.1:8811/no-such-page was not taken: the address did not answer (HTTP Error 404: Not Found)
[exit 1]
$
```

Every other local address is still refused by this engine too.

```console
$ uv run python tools/archivist_local_pages.py capture url orchard http://127.0.0.1:1/x
archivist: http://127.0.0.1:1/x was not taken: the engine fetches public addresses only: this one is local or private, or its name does not resolve
[exit 1]
$
```

In the panel: `a`, the fourth choice, the address typed.

```text
 Archivist 0.1.0 · Orchard                       ● running · 127.0.0.1:8766 · pid 3338351 · 53.4 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
╸━━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 ╭────────────────╮ ╭─────────────────╮ ╭────────────────╮ ╭─────────────────╮ ╭─────────────────╮
 │ 3 items        │ │ 0 in the Inbox  │ │ 3 places       │ │ 7 links         │ │ 0 waiting       │
 ╰──────────╭──────────────────────────────────────────────────────────────────────────╮─────────╯
            │                                                                          │
 Places     │  Give something to Orchard                                               │
  Place     │                                                                          │anged
  Articles  │  A web address, then Enter. The engine fetches the page: the one call    │26-12-01
  Getting st│  that leaves this computer. Local and private addresses are refused.     │26-12-01
  Inbox     │                                                                          │26-12-01
            │  ▊▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▎  │
            │  ▊  http://127.0.0.1:8811/grafting                                    ▎  │
            │  ▊▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▎  │
            │                                                                          │
            │                                                                          │
            │                                                                          │
            │  Enter confirm · Esc back to the choice                                  │
            │                                                                          │anged
            ╰──────────────────────────────────────────────────────────────────────────╯


 esc Back, or close
```

The result.

```text
 Archivist 0.1.0 · Orchard                       ● running · 127.0.0.1:8766 · pid 3338351 · 53.4 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
╸━━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 ╭────────────────╮ ╭─────────────────╮ ╭────────────────╮ ╭─────────────────╮ ╭─────────────────╮
 │ 4 items  ╭──────────────────────────────────────────────────────────────────────────╮ng       │
 ╰──────────│                                                                          │─────────╯
            │  Capture · Orchard                                                       │
 Places     │                                                                          │
  Place     │  A web address: http://127.0.0.1:8811/grafting                           │anged
  Articles  │  Filed in Resources › Articles                                           │26-12-01
  Inbox     │  Item               « Grafting apple trees in spring »                   │26-12-01
  Getting st│  Themes             grafting                                             │26-12-01
            │  The archivist says « Grafting apple trees in spring » classé dans       │26-12-01
            │  Ressources › Articles.                                                  │
            │  Original kept in                                                        │
            │  /tmp/arch005-gIpw/home-b/brains/orchard/originals/9a/9a942fe68baac5d4f  │
            │  0d966f256a51d4b879b18cd8f6ed8a41f8ddb4bd95a12aa.html                    │
            │  Journal            created by you (owner) · filed by the archivist      │
            │                                                                          │
            │                                                                          │anged
            │  Enter open it in the Library · Esc close                                │26-12-01
            │                                                                          │
            ╰──────────────────────────────────────────────────────────────────────────╯


 ⏎ Open it in the Library  ? Keys  esc Close
```

Enter: the item in the Library, with the address it came from.

```text
 Archivist 0.1.0 · Orchard                       ● running · 127.0.0.1:8766 · pid 3338351 · 53.4 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╸━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 Library › Resources › Articles › Grafting apple trees in spring
 ↑ ↓ scroll the text · Tab goes to the linked items · Escape goes back to the list
  Grafting apple trees in spring
  Place               Resources › Articles
  Type                article
  Themes              grafting
  Origin              url  http://127.0.0.1:8811/grafting
  Captured by         you, the owner · 13:02:07
  Created             13:02:07 · changed 13:02:07
  Original kept in
  /tmp/arch005-gIpw/home-b/brains/orchard/originals/9a/9a942fe68baac5d4f0d966f256a51d4b879b18cd8
  f6ed8a41f8ddb4bd95a12aa.html
  Receipt             « Grafting apple trees in spring » classé dans Ressources › Articles.
  ──────────────────── its text (91 characters)
  Résumé de test.

  - Point A
                                                                                                ▄▄
  Source: http://127.0.0.1:8811/grafting

  Linked and related items (Enter opens one)            How
  Winter pruning of apple trees                         this item links to it
  127.0.0.1                                             related (0.66)
  お茶の淹れ方                                          related (0.61)
  Comment le Brain classe                               related (0.60)
 ? Keys  esc Back  1-7 Tabs  a Capture  / Search  i Inbox  x Stop  ^t Theme
```

The test server is now stopped: an address that does not answer.

```console
$ uv run python tools/archivist_local_pages.py capture url orchard http://127.0.0.1:8811/grafting?again
archivist: http://127.0.0.1:8811/grafting?again was not taken: the address did not answer (<urlopen error [Errno 111] Connection refused>)
[exit 1]
$
```

```console
$ uv run python tools/archivist_local_pages.py projects stop orchard
Orchard: stopped (pid 3338351). Port 8766 is free; its data stays in /tmp/arch005-gIpw/home-b/brains/orchard
[exit 0]
$
```

## Home C: no model, then a key

A Brain with no model at all: the provider is the stub of Loop 004 on this computer (`python -m tools.stub_provider 8812 <a made-up key>`) and its engines are `tools/engine_stub_provider.py`, which file with the stand-in once a key the stub accepts is saved. **No real key was used or looked for.**

```console
$ env -i HOME=/tmp/arch005-gIpw/user PATH=<folder of uv>:/usr/bin:/bin UV_CACHE_DIR=<uv's cache> LANG=C.UTF-8 TERM=xterm-256color UV_PROJECT_ENVIRONMENT=<repository>/.venv ARCHIVIST_HOME=/tmp/arch005-gIpw/home-c ARCHIVIST_BACKUPS=off STUB_PROVIDER_URL=http://127.0.0.1:8812 bash --noprofile --norc
$ cd <repository>
```

```console
$ uv run python tools/archivist_stub.py projects create "Bare"
Created Bare (bare): running on http://127.0.0.1:8766
Its Brain is in /tmp/arch005-gIpw/home-c/brains/bare
MCP address for agents: http://127.0.0.1:8766/mcp
[exit 0]
$
```

With no model the note is kept in the Inbox, and the line says why. Exit code 0: it was added.

```console
$ uv run python tools/archivist_stub.py capture note bare --title "Garden compost" --text "Compost needs air and water."
In the Inbox: « Garden compost ». Not filed: this Brain has no model: it waits in the Inbox and is filed as soon as a key is saved
Journal: created by owner
Item: da3952110ba249e6   (archivist items show bare da3952110ba249e6)
[exit 0]
$
```

```console
$ uv run python tools/archivist_stub.py capture file bare /tmp/arch005-gIpw/files/notes/sourdough.md
In the Inbox: « sourdough ». Not filed: this Brain has no model: it waits in the Inbox and is filed as soon as a key is saved
Original kept: /tmp/arch005-gIpw/home-c/brains/bare/originals/2f/2f40aa5544302ec0ee089a270ca5f7fef393d23c924a313bb6e6d27fb369f2b5.md
Journal: created by owner
Item: 5f53fec16ca34266   (archivist items show bare 5f53fec16ca34266)
[exit 0]
$
```

The count says it too.

```console
$ uv run python tools/archivist_stub.py capture folder bare /tmp/arch005-gIpw/files/committee --dry-run
4 files would be taken from /tmp/arch005-gIpw/files/committee; 1 would not.
  not taken: plan.dwg: a type the engine does not read (.dwg)
This Brain has no model: the files wait in the Inbox and are filed as soon as a key is saved.
Nothing was taken (--dry-run).
[exit 0]
$
```

In the panel, the dialog says it before anything is given.

```text
 Archivist 0.1.0 · Bare                          ● running · 127.0.0.1:8766 · pid 3338830 · 50.4 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
╸━━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 ╭────────────────╮ ╭─────────────────╮ ╭────────────────╮ ╭─────────────────╮ ╭─────────────────╮
 │ 2 items  ╭──────────────────────────────────────────────────────────────────────────╮ng       │
 ╰──────────│                                                                          │─────────╯
            │  Give something to Bare                                                  │
 Places     │                                                                          │
  Place     │  What is it? This Brain has no model: what you give waits in the Inbox   │anged
  Inbox     │  and is filed when a key is saved (tab 2, then k).                       │26-12-01
  Getting st│  ▊▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▎  │26-12-01
            │  ▊ note    a note typed here                                          ▎  │
            │  ▊ file    a file of this computer, by its path                       ▎  │
            │  ▊ folder  a folder: every file it holds that the engine can read     ▎  │
            │  ▊ url     a web address: the engine fetches the page                 ▎  │
            │  ▊▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▎  │
            │                                                                          │
            │                                                                          │
            │                                                                          │
            │  ↑ ↓ choose · Enter confirm · Esc close                                  │anged
            │                                                                          │26-12-01
            ╰──────────────────────────────────────────────────────────────────────────╯26-12-01


 esc Back, or close
```

The result: kept in the Inbox, why, and what to do.

```text
 Archivist 0.1.0 · Bare                          ● running · 127.0.0.1:8766 · pid 3338830 · 50.4 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
╸━━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 ╭────────────────╮ ╭─────────────────╮ ╭────────────────╮ ╭─────────────────╮ ╭─────────────────╮
 │ 3 items        │ │ 3 in the Inbox  │ │ 2 places       │ │ 4 links         │ │ 0 waiting       │
 ╰──────────╭──────────────────────────────────────────────────────────────────────────╮─────────╯
            │                                                                          │
 Places     │  Capture · Bare                                                          │
  Place     │                                                                          │anged
  Inbox     │  A note: Seeds for spring                                                │26-12-01
  Getting st│  Kept in the Inbox, not filed yet                                        │26-12-01
            │  Item               « Seeds for spring »                                 │26-12-01
            │  Why                this Brain has no model: it waits in the Inbox and   │
            │  is filed as soon as a key is saved                                      │
            │  To file it         give this Brain a model key: tab 2, then k           │
            │  Journal            created by you (owner)                               │
            │                                                                          │
            │                                                                          │
            │  Enter open it in the Library · Esc close                                │
            │                                                                          │anged
            ╰──────────────────────────────────────────────────────────────────────────╯26-12-01
                                           sourdough                     reference    2026-12-01
                                           Garden compost                note         2026-12-01


 ⏎ Open it in the Library  ? Keys  esc Close
```

The Overview: three items wait in the Inbox.

```text
 Archivist 0.1.0 · Bare                          ● running · 127.0.0.1:8766 · pid 3338830 · 50.6 MB
 Overview  Archivist  MCP  Access  Journal  Library  Data
╸━━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

 ╭────────────────╮ ╭─────────────────╮ ╭────────────────╮ ╭─────────────────╮ ╭─────────────────╮
 │ 3 items        │ │ 3 in the Inbox  │ │ 2 places       │ │ 4 links         │ │ 0 waiting       │
 ╰────────────────╯ ╰─────────────────╯ ╰────────────────╯ ╰─────────────────╯ ╰─────────────────╯

 Places                                   Latest items
  Place                Kind      Items     Title                         Place        Changed
  Inbox                inbox     3         Seeds for spring              Inbox        2026-12-01
  Getting started      resource  0         sourdough                     Inbox        2026-12-01
                                           Garden compost                Inbox        2026-12-01


                                          Inbox: 3 items not filed yet
                                           Title                         Type         Changed
                                           Seeds for spring              note         2026-12-01
                                           sourdough                     reference    2026-12-01
                                           Garden compost                note         2026-12-01


 ? Keys  esc Back  1-7 Tabs  a Capture  x Stop  ^t Theme
```

A key is saved (a made-up key, accepted by the stub). The engine is not restarted.

```console
$ uv run python tools/archivist_stub.py key set bare < /tmp/arch005-gIpw/user/made-up-key
The provider accepted the key; it is saved in this Brain.
It will not be shown again, by this command or by the panel.
The archivist can file.
Model from: a key saved in this Brain; it is never shown again
Kept in: /tmp/arch005-gIpw/home-c/brains/bare/secrets (a file only you can read; the manager never opens it)
Files with: gpt-6-sol
[exit 0]
$
```

A few seconds later the three captures are filed: the Inbox is empty, the engine's pid is the same.

```console
$ uv run python tools/archivist_stub.py status
Archivist 0.1.0 · home /tmp/arch005-gIpw/home-c · local only (127.0.0.1)
Model: no key in this shell: a Brain started now would keep its items in the Inbox; a running Brain keeps the key it was started with (give one Brain its own with archivist key set <project>, or export OPENAI_API_KEY first)
1 Brain, 1 up on port 8766 · the archivist can file · nothing waits for you

NAME  SLUG  STATE    ADDRESS         ITEMS  INBOX  WAITING  MEMORY   PID
Bare  bare  running  127.0.0.1:8766  3      0      0        53.5 MB  3338830
[exit 0]
$
```

```console
$ uv run python tools/archivist_stub.py places bare
KIND       PLACE            ITEMS  AREA  ID
Inbox      Inbox            0            inbox
Resources  Articles         1            bdfb31403d434d04
Resources  Garden           1            92a9568a978a41d2
Resources  Getting started  0            59e585153be7424c
Resources  Seeds            1            ba979d38c2704b36
[exit 0]
$
```

```console
$ uv run python tools/archivist_stub.py projects stop bare
Bare: stopped (pid 3338830). Port 8766 is free; its data stays in /tmp/arch005-gIpw/home-c/brains/bare
[exit 0]
$
```

## What this run showed, beyond what was expected

- **A long note that repeats the same words is slow to file.** A note of 150,000 characters made of one sentence
  repeated 3,000 times took 109 seconds to file with the stand-in model, all of it in the engine's search for
  related items (its full-text query over the note's own words: 3.5 s at 22,000 characters, 14 s at 45,000). A note
  of 180,000 characters whose lines differ took under a second. The window counts the seconds and stays usable;
  the fault is the engine's, it also touches what agents propose, and it was not fixed here.
- **The engine checks the first address only.** Tried by hand: an address that answers with a redirect to another
  local port is followed, and the second address is never checked. A public page can therefore send the engine
  to a local or private address. Not changed in this loop; it belongs to the hardening list.
- **A name that does not resolve** is answered by the engine with « points to a local or private network ». The
  manager's line says both: « local or private, or its name does not resolve ».
- **A page of plain text** has no title: the engine names the item after the host (`127.0.0.1` above).
- **The item of a file or a page holds a summary**, not the text: with the stand-in that is « Résumé de test »,
  with no model the first 600 characters. The original is kept byte for byte and the search finds the document's
  own words.
- **A typed line as wide as the terminal** made tmux join the command's answer to it in one capture of the first
  run (a refusal seemed to print nothing); the script now separates them. The command itself was right.

## What was not tried

- A real model and a real key, and an address outside this computer: the piloting session's trial.
- A PDF, a Word document or a picture given through the manager (the engine's readers have their own tests; the
  manager hands them the same path), a scanned PDF, a file of more than a few kilobytes, a folder of hundreds of
  files.
- `Ctrl+C` on a folder in a real terminal (the tests send the same signal to the command), a real desktop
  clipboard (the paste above is tmux's own buffer, bracketed), any terminal but tmux under WSL, a screen reader.
- Windows and macOS.
